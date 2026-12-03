"""The connector: runs inside the program on the computer where Winbooks is, when the program people use is on a server.

It calls the server, never the other way round: no port to open in the office. It sends the result of sync.read() (accounts, cards, numbers and totals of
the invoices booked), and brings the exports back to C:\\winbooks\\Export. Configuration: <data>/agent.json {url, code, folders}.
"""
import ipaddress
import json
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from . import sync
from .pipeline import Refused

status: dict = {}


def safe_url(url: str) -> str:
    """https, or plain http inside the office network only: the code and the accounts travel on it."""
    u = urlsplit(url.strip().rstrip("/"))
    if u.scheme not in ("http", "https") or not u.hostname or u.path or u.query or u.username:
        raise Refused("Adresse du serveur incorrecte. Exemple : https://compta.exemple.be")
    if u.scheme == "http":
        try:
            private = ipaddress.ip_address(u.hostname).is_private
        except ValueError:
            private = u.hostname == "localhost" or "." not in u.hostname
        if not private:
            raise Refused("Sur internet, l'adresse doit commencer par https://. Sans cela, les mots de passe seraient lisibles.")
    return f"{u.scheme}://{u.netloc}"


def config(data: Path) -> dict | None:
    p = data / "agent.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def once(c: httpx.Client, folders=()):
    def post(path, body):
        r = c.post(path, json=body)
        if r.status_code == 401:
            raise Refused("Le code du connecteur n'est pas accepté. En créer un nouveau sur le serveur, dans Réglages.")
        r.raise_for_status()
        return r.json()
    todo = post("/api/agent", {"companies": sync.companies(folders)})
    for job in todo["read"]:
        try:
            mark, snap = sync.copied(Path(job["folder"]), lambda t, job=job: sync.read(t, job["client"]))
            post("/api/agent/read", {"client": job["client"]["id"], "folder": job["folder"], "stamp": mark, "snap": snap})
        except (Refused, StopIteration, *sync.BROKEN) as e:
            post("/api/agent/read", {"client": job["client"]["id"], "error": f"Lecture de Winbooks impossible : {e}"})
    for folder in todo["draft"]:
        try:
            post("/api/agent/draft", sync.draft(Path(folder)))
        except (Refused, StopIteration, *sync.BROKEN) as e:
            post("/api/agent/draft", {"folder": folder, "error": str(e)})
    sync.deliver(todo["put"], todo["drop"], lambda name: c.get("/api/agent/zip/" + name).raise_for_status().content)


def client(cfg: dict) -> httpx.Client:
    return httpx.Client(base_url=cfg["url"], headers={"authorization": "Bearer " + cfg["code"], "x-compta": "1"}, timeout=60)


def run(data: Path):
    while True:
        cfg = config(data)
        if cfg:
            try:
                with client(cfg) as c:
                    once(c, cfg.get("folders") or [])
                status.update(ok=time.time(), error=None)
            except httpx.HTTPError as e:
                status.update(error=f"Serveur injoignable ({type(e).__name__}). Nouvel essai automatique.")
            except Exception as e:  # never stop: this thread keeps the server up to date
                status.update(error=str(e)[:300])
        else:
            status.clear()
        time.sleep(4)
