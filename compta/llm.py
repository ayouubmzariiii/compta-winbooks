"""OpenRouter client that can only ever spend EUR 0."""
import base64
import hashlib
import json
import os
import re
import threading
import time
from decimal import Decimal
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
API = "https://openrouter.ai/api/v1"
DATA = ROOT / "data"
CACHE = DATA / "llm_cache"
_lock = threading.Lock()
_last = [0.0]
_verified: set[str] = set()
_cooling: dict[str, float] = {}  # model -> time before which it is not asked again (free pools are often saturated)


class LLMError(RuntimeError):
    pass


def use(data: Path):
    """Where the key and the answers already received are kept."""
    global DATA, CACHE
    DATA, CACHE = data, data / "llm_cache"


def has_key() -> bool:
    try:
        return bool(api_key())
    except LLMError:
        return False


def set_key(key: str):
    if not re.fullmatch(r"sk-or-[A-Za-z0-9_-]{20,200}", key):
        raise LLMError("Cette clé n'a pas la forme d'une clé OpenRouter (sk-or-...).")
    f = DATA / ".env"
    f.write_text(f"OPENROUTER_API_KEY={key}\n", encoding="utf-8")


def api_key() -> str:
    for f in (DATA / ".env", ROOT / ".env"):  # the key typed on screen first
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.startswith("OPENROUTER_API_KEY=") and line.split("=", 1)[1].strip():
                    return line.split("=", 1)[1].strip()
    if k := os.environ.get("OPENROUTER_API_KEY"):
        return k
    raise LLMError("clé OpenRouter absente (Réglages)")


def assert_free(model: str) -> None:
    """Refuse anything not free by name AND by live price on every price component."""
    if not model.endswith(":free"):
        raise LLMError(f"REFUSED: {model} is not a ':free' model")
    if model in _verified:
        return
    try:
        r = httpx.get(f"{API}/models", timeout=30)
        r.raise_for_status()
        pricing = {m["id"]: m["pricing"] for m in r.json()["data"]}.get(model)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:  # no network: the local reader takes over
        raise LLMError(f"prix gratuit non vérifiable ({type(e).__name__})")
    if pricing is None:
        raise LLMError(f"REFUSED: {model} no longer exists on OpenRouter")
    if any(Decimal(str(v)) != 0 for v in pricing.values() if isinstance(v, (str, int, float))):
        raise LLMError(f"REFUSED: {model} is no longer free: {pricing}")
    _verified.add(model)


def _throttle(gap=3.2):  # free models: 20 requests/minute
    with _lock:
        wait = _last[0] + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()


def ask_json(model: str, prompt: str, images=(), tries: int = 4, use_cache=True) -> dict:
    """One JSON answer from a free model. Raises LLMError rather than returning something doubtful."""
    h = hashlib.sha256((model + "\0" + prompt).encode())
    for im in images:
        h.update(hashlib.sha256(im).digest())
    f = CACHE / (h.hexdigest() + ".json")
    if use_cache and f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    if _cooling.get(model, 0) > time.monotonic():
        raise LLMError(f"{model}: saturated, skipped for now")
    assert_free(model)
    content = [{"type": "text", "text": prompt}] + [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(i).decode()}}
        for i in images]
    body = {"model": model, "temperature": 0, "max_tokens": 16000,
            "messages": [{"role": "user", "content": content}],
            "provider": {"max_price": {"prompt": 0, "completion": 0}}, "usage": {"include": True}}
    err = ""
    for n in range(tries):
        _throttle()
        try:
            r = httpx.post(f"{API}/chat/completions", headers={"Authorization": "Bearer " + api_key()},
                           json=body, timeout=240)
            j = r.json()
        except (httpx.HTTPError, ValueError) as e:
            err = type(e).__name__
            time.sleep(4 * 2 ** n)
            continue
        if r.status_code in (401, 402, 403):
            raise LLMError(f"HTTP {r.status_code}: {str(j.get('error'))[:200]}")
        if not j.get("choices"):
            err = f"HTTP {r.status_code}: {str(j.get('error'))[:200]}"
            if "per-day" in err:
                raise LLMError("daily free quota used up: " + err)
            if r.status_code == 429 and n:
                _cooling[model] = time.monotonic() + 120
                raise LLMError(f"{model}: saturated")
            time.sleep(4 * 2 ** n)
            continue
        if Decimal(str((j.get("usage") or {}).get("cost") or 0)) != 0:
            raise LLMError(f"STOP: {model} reported a non-zero cost")
        c = j["choices"][0]
        m = re.search(r"\{.*\}", c["message"].get("content") or "", re.S)
        try:
            out = json.loads(m[0]) if m and c.get("finish_reason") != "length" else None
        except ValueError:
            out = None
        if isinstance(out, dict):
            CACHE.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            return out
        err = "no valid JSON in answer"
    raise LLMError(f"{model}: {err}")
