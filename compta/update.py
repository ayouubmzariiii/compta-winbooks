"""New versions of the Windows program, from the releases on GitHub. Nothing is installed before the person presses the button."""
import hashlib
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

from . import VERSION
from .pipeline import Refused

REPO, FILE = "ayouubmzariiii/compta-winbooks", "ComptaWinbooks-Installer.exe"
state: dict = {"version": VERSION, "latest": None, "checked": None, "busy": None, "error": None}
_found: dict = {}
_lock = threading.Lock()


def possible() -> bool:
    """Only the installed Windows program can replace itself: not the source, not a server."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def number(v: str) -> tuple:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", v or "")
    return tuple(map(int, m.groups())) if m else ()


def check(transport=None) -> dict:
    """Asks GitHub for the last release. Nothing about this computer or its companies is sent."""
    try:
        with httpx.Client(timeout=20, transport=transport, headers={"accept": "application/vnd.github+json"}) as c:
            r = c.get(f"https://api.github.com/repos/{REPO}/releases/latest").raise_for_status().json()
        tag = r["tag_name"]
        a = next(a for a in r["assets"] if a["name"] == FILE)
        new = {"url": a["browser_download_url"], "sha": a["digest"].removeprefix("sha256:"), "size": a["size"]}
        if new["url"] != f"https://github.com/{REPO}/releases/download/{tag}/{FILE}" or not re.fullmatch(r"[0-9a-f]{64}", new["sha"]):
            raise ValueError("unexpected file")
    except (httpx.HTTPError, StopIteration, KeyError, ValueError, TypeError, AttributeError) as e:
        raise Refused(f"Recherche de mise à jour impossible ({type(e).__name__}). Réessayer plus tard.") from e
    _found.clear()
    if number(tag) and number(tag) > number(VERSION):
        _found.update(new)
    state.update(latest=tag.lstrip("v") if _found else None, checked=time.time(), error=None)
    return state


def download(folder: Path, transport=None) -> Path:
    """The installer, complete and identical to the one GitHub announces, or an error."""
    folder.mkdir(parents=True, exist_ok=True)
    out, tmp, h, got, f = folder / FILE, folder / (FILE + ".tmp"), hashlib.sha256(), 0, dict(_found)
    try:
        with httpx.Client(timeout=60, follow_redirects=True, transport=transport) as c, c.stream("GET", f["url"]) as r, tmp.open("wb") as o:
            r.raise_for_status()
            for part in r.iter_bytes(1 << 20):
                o.write(part)
                h.update(part)
                got += len(part)
                state["busy"] = f"Téléchargement : {min(99, got * 100 // max(1, f['size']))} %"
        if h.hexdigest() != f["sha"]:
            raise Refused("Le fichier téléchargé n'est pas celui qui est annoncé. Rien n'a été installé.")
        tmp.replace(out)
        return out
    except (httpx.HTTPError, OSError) as e:
        raise Refused(f"Téléchargement impossible ({type(e).__name__}). Rien n'a été installé.") from e
    finally:
        tmp.unlink(missing_ok=True)


def launch(setup: Path):
    """The installer stops this program, replaces it and starts it again (see installer.iss)."""
    subprocess.Popen([str(setup), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/relaunch=1"], env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, close_fds=True)


def install(data: Path):
    if not possible():
        raise Refused("La mise à jour se fait seulement dans le programme installé sur Windows.")
    with _lock:
        if state["busy"]:
            return
        if not _found:
            raise Refused("Aucune mise à jour à installer.")
        state.update(busy="Téléchargement : 0 %", error=None)

    def work():
        try:
            launch(download(data / "update"))
            state["busy"] = "Installation. Le programme se ferme, puis se rouvre tout seul."
            time.sleep(180)  # normally stopped by the installer long before
            raise Refused("L'installation n'a pas abouti. Réessayer, ou télécharger le programme sur GitHub.")
        except Exception as e:
            state.update(busy=None, error=str(e) if isinstance(e, Refused) else f"Mise à jour impossible : {e}"[:300])
    threading.Thread(target=work, daemon=True).start()


def watch():
    while True:
        try:
            check()
        except Refused:
            pass  # no internet: next time, or when the person asks
        time.sleep(6 * 3600)
