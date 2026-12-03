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

from . import VERSION, pipeline, sync
from .pipeline import Refused

status: dict = {}
told = lambda text: None  # noqa: E731   the Windows program puts a message next to the clock here


def safe_url(url: str) -> str:
    """https, or plain http inside the office network only: the code and the accounts travel on it."""
    u = urlsplit(url.strip().rstrip("/"))
    if u.scheme not in ("http", "https") or not u.hostname or u.path or u.query or u.username:
        raise Refused("Adresse du serveur incorrecte. Exemple : https://miwa.ink")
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


def with_choices(d: dict, store) -> dict:
    """A company already set up in this program keeps the accountant's choices on the website."""
    mine = next((c for c in store.clients().values() if sync.norm_vat(c["vat"]) == d["client"]["vat"]), None) if store else None
    if mine:
        raw = json.loads((store.data / "clients" / f"{mine['id']}.json").read_text(encoding="utf-8"))
        d["client"].update({k: raw[k] for k in ("activity", "car_vat_pct", "closed_until", "vat_codes_checked", "ai_consent") if raw.get(k) is not None})
        d["client"]["accounts"] = {**(d["client"].get("accounts") or {}), **{k: v for k, v in (raw.get("accounts") or {}).items() if v}}
    return d


def move(c: httpx.Client, store, known: dict):
    """Invoices not exported yet go to the website, a few at a time. Here they stay under 'Rejetées', so nothing is lost and nothing is booked twice."""
    for cl in store.clients().values():
        if cid := known.get(sync.norm_vat(cl["vat"])):
            for d in store.rows("SELECT id,file,stored FROM docs WHERE client=? AND status IN('review','approved','error') ORDER BY id LIMIT 5", cl["id"]):
                p = store.data / d["stored"]
                if p.exists():
                    name = d["file"] if d["file"].lower().endswith(p.suffix) else d["file"] + p.suffix
                    c.post(f"/api/agent/file/{cid}", files={"file": (name, p.read_bytes())}).raise_for_status()
                pipeline.reject(store, d["id"], "Envoi au site", "Envoyée au site en ligne")


def once(c: httpx.Client, folders=(), store=None):
    def post(path, body):
        r = c.post(path, json=body)
        if r.status_code == 401:
            raise Refused("Le code du connecteur n'est pas accepté. En créer un nouveau sur le serveur, dans Réglages.")
        r.raise_for_status()
        return r.json()
    todo = post("/api/agent", {"companies": sync.companies(folders), "version": VERSION, "access": True})
    for job in todo["read"]:
        try:
            mark, snap = sync.copied(Path(job["folder"]), lambda t, job=job: sync.read(t, job["client"]))
            post("/api/agent/read", {"client": job["client"]["id"], "folder": job["folder"], "stamp": mark, "snap": snap})
        except (Refused, StopIteration, *sync.BROKEN) as e:
            post("/api/agent/read", {"client": job["client"]["id"], "error": f"Lecture de Winbooks impossible : {e}"})
    for folder in todo["draft"]:
        try:
            post("/api/agent/draft", with_choices(sync.draft(Path(folder)), store))
        except (Refused, StopIteration, *sync.BROKEN) as e:
            post("/api/agent/draft", {"folder": folder, "error": str(e)})
    if store and todo.get("known"):
        move(c, store, todo["known"])
    status.update({k: todo[k] for k in ("people", "companies", "org") if k in todo})
    where, fresh = sync.export_folder(folders), []

    def fetch(name):
        data = c.get("/api/agent/zip/" + name).raise_for_status().content
        fresh.append(name)
        return data
    placed = sync.deliver(todo["put"], todo["drop"], fetch, where)
    if "exports" in todo:  # a server that shows them here
        status.update(folder=where and str(where), exports=[{**e, "placed": e["name"] in placed} for e in todo["exports"]])
        if sorted(placed) != sorted(todo["placed"]):
            post("/api/agent/placed", {"names": placed})
    if fresh:
        told("Un export est prêt à importer dans Winbooks." if len(fresh) == 1 else f"{len(fresh)} exports sont prêts à importer dans Winbooks.")


def client(cfg: dict) -> httpx.Client:
    return httpx.Client(base_url=cfg["url"], headers={"authorization": "Bearer " + cfg["code"], "x-compta": "1"}, timeout=60)


def create(url: str, name: str) -> str:
    """A new organization on the website. The answer is the code of this computer, its only owner."""
    with httpx.Client(base_url=url, headers={"x-compta": "1"}, timeout=30) as c:
        r = c.post("/api/orgs", json={"name": name})
        try:
            j = r.json()
        except ValueError:
            j = {}
        if r.is_error or not j.get("code"):
            raise Refused(str(j.get("error") or "Compta Winbooks ne répond pas à cette adresse."))
        return j["code"]


def sign_in(url: str, name: str, password: str, replace=False, transport=None) -> str:
    """The code of the connector, made with the account of a person in charge on the server: nothing to copy. The password is not kept."""
    with httpx.Client(base_url=url, headers={"x-compta": "1"}, timeout=30, transport=transport) as c:
        def ask(method, path, body=None):
            r = c.request(method, path, json=body)
            try:
                j = r.json()
            except ValueError:
                j = None
            if not isinstance(j, dict):
                raise Refused("Compta Winbooks ne répond pas à cette adresse.")
            if r.is_error:
                raise Refused(str(j.get("error") or f"Erreur {r.status_code}"))
            return j
        if ask("GET", "/api/session").get("setup"):
            raise Refused("Ce site n'a pas encore de compte. Ouvrez-le dans le navigateur et créez le premier compte, puis revenez ici.")
        ask("POST", "/api/login", {"name": name, "password": password})
        try:
            if not (ask("GET", "/api/session").get("user") or {}).get("admin"):
                raise Refused("Ce compte ne peut pas relier un PC. Utilisez le compte d'un responsable du site.")
            old = ask("GET", "/api/settings").get("agent") or {}
            if old.get("code") and old.get("at") and time.time() - old["at"] < 120 and not replace:
                raise Linked("Un PC est déjà relié à ce site. Si c'est un autre PC, il ne le sera plus.")
            return ask("POST", "/api/connector", {})["code"]
        finally:
            c.post("/api/logout", json={})


class Linked(Refused):
    """The server already hears from a connector: the person decides whether this one replaces it."""


def run(store):
    while True:
        cfg = config(store.data)
        if cfg:
            try:
                with client(cfg) as c:
                    once(c, cfg.get("folders") or [], store)
                status.update(ok=time.time(), error=None)
            except httpx.HTTPError as e:
                status.update(error=f"Serveur injoignable ({type(e).__name__}). Nouvel essai automatique.")
            except Exception as e:  # never stop: this thread keeps the server up to date
                status.update(error=str(e)[:300])
        else:
            status.clear()
        time.sleep(4)
