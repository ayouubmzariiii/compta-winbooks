"""Review screen and background worker.

python -m compta.app [data folder]                                on this computer only: http://127.0.0.1:8765
python -m compta.app [data folder] --url https://miwa.ink   server mode: login required, reachable by others at that address

Files dropped in <data>/inbox/<client id>/ are picked up automatically.
"""
import argparse
import io
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import Depends, FastAPI, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response

from . import agent, auth, llm, pipeline, sync, update
from .engine import C, PURCHASE
from .read import MAX_BYTES, ReadError, pages, parse_ubl
from .store import DATA, Store

args = argparse.ArgumentParser()
args.add_argument("data", nargs="?", type=Path, default=DATA)
args.add_argument("--url", default=os.environ.get("COMPTA_URL") or "", help="address people use; turns the login on")
args.add_argument("--port", type=int, default=int(os.environ.get("COMPTA_PORT") or 8765))
args = args.parse_args(None if __name__ == "__main__" else [])
PORT = args.port
URL = agent.safe_url(args.url) if args.url else ""  # refuses plain http on the internet
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"} | ({urlsplit(URL).netloc} if URL else set())
MAX_FOLDER = 450_000_000
COOKIE, SETUP = "compta", {"code": secrets.token_hex(4)}
OPEN = {"/", "/logo.svg", "/api/session", "/api/login", "/api/setup", "/api/ask", "/api/ask/wait", "/api/enter"}
# once linked, the work is done on the website only: two places giving numbers would end in double entries
LOCKED = ("/api/docs/", "/api/upload/", "/api/export/", "/api/cancel/", "/api/companies", "/api/company/", "/api/winbooks/", "/api/refresh/", "/api/import")
ADMIN = ("/api/settings", "/api/users", "/api/companies", "/api/company/", "/api/connector", "/api/winbooks/")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
store = Store(args.data)
llm.use(store.data)


@app.middleware("http")
async def guard(request: Request, call_next):
    """Alone on this computer: no login, and other websites cannot drive the screen. Server mode: a session for everything, the connector has its own code."""
    path = request.url.path
    if request.headers.get("host") not in HOSTS:
        return JSONResponse({"error": "adresse non autorisée"}, 403)
    if request.method != "GET" and request.headers.get("x-compta") != "1":
        return JSONResponse({"error": "requête refusée"}, 403)
    if path == "/api/agent" or path.startswith("/api/agent/"):
        if not URL or not auth.agent_ok(store, request.headers.get("authorization")):
            return JSONResponse({"error": "code refusé"}, 401)
    elif URL:
        user = request.state.user = auth.who(store, request.cookies.get(COOKIE))
        if path not in OPEN:
            if not user:
                return JSONResponse({"error": "Connectez-vous."}, 401)
            if path.startswith(ADMIN) and not user["admin"]:
                return JSONResponse({"error": "Réservé au responsable."}, 403)
    elif request.method != "GET" and path.startswith(LOCKED) and agent.config(store.data):
        return JSONResponse({"error": "Ce PC est relié au site : le travail se fait sur le site."}, 409)
    r = await call_next(request)
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    if path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    if URL.startswith("https:"):
        r.headers["Strict-Transport-Security"] = "max-age=31536000"
    return r


async def signed(request: Request) -> dict:
    """The body sent by the screen. In server mode the name written in the history is the one of the session, whatever the body says."""
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise pipeline.Refused("Requête illisible")
    return {**body, "who": request.state.user["name"]} if URL and getattr(request.state, "user", None) else body


@app.exception_handler(llm.LLMError)
@app.exception_handler(pipeline.Refused)
async def refused(_, e):
    return JSONResponse({"error": str(e)}, 409)


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("index.html"), media_type="text/html; charset=utf-8")


@app.get("/logo.svg")
def logo():
    return FileResponse(Path(__file__).with_name("logo.svg"), media_type="image/svg+xml")


# ---------------------------------------------------------------- login (server mode)

@app.get("/api/session")
def session(request: Request):
    return {"server": bool(URL), "user": getattr(request.state, "user", None), "setup": bool(URL) and not auth.users(store)}


def opened(request: Request, name, password):
    return signed_in(auth.login(store, name, password, request.client.host if request.client else ""))


def signed_in(token: str, **more):
    r = JSONResponse(more)
    r.set_cookie(COOKIE, token, max_age=auth.DAYS * 86400, httponly=True, samesite="strict", secure=URL.startswith("https:"))
    return r


@app.post("/api/login")
def login(request: Request, body: dict = Depends(signed)):
    return opened(request, body.get("name"), body.get("password"))


@app.post("/api/setup")
def setup(request: Request, body: dict = Depends(signed)):
    """The very first account, with the code shown in the window or the log of the server."""
    if not URL or auth.users(store):
        raise pipeline.Refused("Déjà fait.")
    if not secrets.compare_digest(str(body.get("code") or "").strip().encode(), SETUP["code"].encode()):
        SETUP["wrong"] = SETUP.get("wrong", 0) + 1
        if SETUP["wrong"] >= 10:  # someone is guessing
            SETUP.update(code=secrets.token_hex(4), wrong=0)
            print("Nouveau code :", SETUP["code"], flush=True)
        raise pipeline.Refused("Code incorrect. Il est affiché sur le serveur au démarrage du programme.")
    auth.add_user(store, body.get("name"), body.get("password"), admin=True)
    return opened(request, body.get("name"), body.get("password"))


def online():
    if not URL:
        raise pipeline.Refused("Seulement sur le site.")


@app.post("/api/ask")
def ask(request: Request, body: dict = Depends(signed)):
    """An employee asks for access; the Winbooks computer decides."""
    online()
    if not linked_pc():
        raise pipeline.Refused("Le PC de Winbooks n'est pas connecté en ce moment : il doit être allumé pour autoriser votre accès.")
    if not remote.get("access"):
        raise pipeline.Refused("Le programme du PC de Winbooks doit d'abord être mis à jour pour autoriser des accès.")
    return auth.ask(store, body.get("name"), body.get("password"), request.client.host if request.client else "")


@app.post("/api/ask/wait")
def ask_wait(body: dict = Depends(signed)):
    online()
    state, token = auth.answer(store, body.get("secret"))
    return signed_in(token, state=state) if token else {"state": state}


@app.post("/api/enter")
def enter(body: dict = Depends(signed)):
    online()
    return signed_in(auth.enter(store, body.get("ticket")))


@app.post("/api/logout")
def logout(request: Request):
    auth.logout(store, request.cookies.get(COOKIE))
    r = JSONResponse({})
    r.delete_cookie(COOKIE)
    return r


@app.post("/api/users")
def users(body: dict = Depends(signed)):
    if not URL:
        raise pipeline.Refused("Les comptes servent seulement sur un serveur.")
    if body.get("remove"):
        auth.remove_user(store, body["remove"])
    else:
        auth.add_user(store, body.get("name"), body.get("password"), admin=bool(body.get("admin")))
    return settings()


# ---------------------------------------------------------------- settings and companies

@app.get("/api/settings")
def settings():
    cfg = None if URL else agent.config(store.data)
    return {"ai_key": llm.has_key(), "users": auth.users(store) if URL else None, "connector": {"url": cfg["url"], **agent.status} if cfg else None,
            "agent": {"at": remote["at"], "code": bool(store.rows("SELECT 1 FROM settings WHERE key='agent'"))} if URL else None}


@app.post("/api/settings")
def set_key(body: dict = Depends(signed)):
    llm.set_key(str(body.get("ai_key") or "").strip())
    return settings()


@app.post("/api/connector")
def connector(body: dict = Depends(signed)):
    if URL:  # this is the server: a code for the program on the Winbooks computer
        return {"code": auth.new_code(store), "url": URL}
    p = store.data / "agent.json"
    if body.get("remove"):
        p.unlink(missing_ok=True)
        return settings()
    cfg = {"url": agent.safe_url(str(body.get("url") or "")), "code": str(body.get("code") or "").strip(), "folders": [str(body["folder"]).strip().strip('"')] if body.get("folder") else []}
    try:
        if not cfg["code"]:
            if not (body.get("name") and body.get("password")):
                raise pipeline.Refused("Écrivez votre nom ou e-mail et votre mot de passe du site.")
            try:
                cfg["code"] = agent.sign_in(cfg["url"], str(body["name"]), str(body["password"]), bool(body.get("replace")))
            except agent.Linked as e:
                return {"replace": str(e)}
        with agent.client(cfg) as c:
            if sync.zips(store, False)["put"]:
                raise pipeline.Refused("Un export fait sur ce PC n'est pas encore dans Winbooks. Importez-le ou annulez-le d'abord : sinon le site donnerait les mêmes numéros.")
            agent.once(c, cfg["folders"], store)
    except agent.httpx.HTTPError as e:
        raise pipeline.Refused(f"Serveur injoignable à cette adresse ({type(e).__name__}).")
    p.write_text(json.dumps({**cfg, "name": str(body.get("name") or "")}), encoding="utf-8")
    agent.status.update(ok=time.time(), error=None)
    return settings()


remote = {"at": None, "list": []}  # what the connector sees on the Winbooks computer, and "placed": the exports it put in Winbooks' folder
copying: dict[str, dict] = {}  # companies of the linked computer that come to the site by themselves: folder -> {stamp, error}


def linked_pc() -> bool:
    return bool(remote["at"]) and time.time() - remote["at"] < 60


def coming(found: list[dict], known: set) -> list[str]:
    """The next company to read. A copy of a company has the same VAT number: then a person must choose the right folder."""
    vats = [c["vat"] for c in found]
    for f in [f for f in copying if f not in {c["folder"] for c in found if c["vat"] not in known}]:
        copying.pop(f, None)
    for c in found:
        if not c["vat"] or c["vat"] in known:
            continue
        s = copying.setdefault(c["folder"], {"name": c["name"], "stamp": None, "error": None, "twice": False})
        s["twice"] = vats.count(c["vat"]) > 1
        if s["error"] and s["stamp"] != c["stamp"]:
            s["error"] = None  # it changed in Winbooks: try again
        s["stamp"] = c["stamp"]
    return [f for f, s in copying.items() if not s["error"] and not s["twice"]][:1]


drafts: dict[str, str | None] = {}  # folder asked from it -> None while waiting, then the client id or "!reason"


@app.get("/api/companies")
def companies():
    known = {sync.norm_vat(c["vat"]) for c in store.clients().values()}
    return [{"folder": c["folder"], "name": c["name"], "vat": c["vat"], "remote": r} for r, found in ((False, sync.companies()), (True, remote["list"])) for c in found if c["vat"] not in known]


@app.post("/api/companies")
def add_company(body: dict = Depends(signed)):
    folder = str(body.get("folder") or "").strip().strip('"').strip()
    if not body.get("remote"):
        if not Path(folder).is_absolute():
            raise pipeline.Refused("Indiquer le chemin complet du dossier, par exemple C:\\winbooks\\Data\\Dupont.")
        try:
            return {"id": sync.add_company(store, sync.draft(Path(folder)))}
        except (StopIteration, SystemExit, OSError, KeyError) as e:
            raise pipeline.Refused(f"Lecture de Winbooks impossible : {e}")
    drafts[folder] = None
    for _ in range(150):
        if drafts.get(folder):
            break
        time.sleep(0.3)
    out = drafts.pop(folder, None)
    if not out or out.startswith("!"):
        raise pipeline.Refused(out[1:] if out else "L'ordinateur où se trouve Winbooks ne répond pas.")
    return {"id": out}


@app.post("/api/import")
def import_winbooks(request: Request, files: list[UploadFile]):
    """The folder of one Winbooks company, chosen in the browser."""
    name = re.split(r"[\\/]", files[0].filename or "")[0] if re.search(r"[\\/]", files[0].filename or "") else ""
    with tempfile.TemporaryDirectory() as t:
        size = 0
        for f in files:
            base = re.split(r"[\\/]", f.filename or "")[-1]
            size += f.size or 0
            if size > MAX_FOLDER:
                raise pipeline.Refused("Dossier trop volumineux.")
            if not re.fullmatch(r"\w[\w .-]{0,60}\.dbf", base, re.I):
                raise pipeline.Refused(f"Fichier inattendu : {base[:60]}")
            with (Path(t) / base).open("wb") as out:
                shutil.copyfileobj(f.file, out)
        return {"id": sync.sent(store, Path(t), name or "societe", not URL or bool(request.state.user["admin"]))}


ANSWERS = ("activity", "car_vat_pct", "closed_until", "vat_codes_checked")


@app.get("/api/company/{client}")
def company(client: str):
    c = store.clients().get(client)
    if not c:
        raise pipeline.Refused("Dossier inconnu")
    note = store.data / "clients" / f"{client}_a_verifier.txt"
    return {"name": c["name"], "report": note.read_text(encoding="utf-8") if note.exists() else "", **{k: c.get(k) for k in ANSWERS}, "ai_signed_by": (c.get("ai_consent") or {}).get("signed_by"),
            "accounts": [{"key": k, "label": v[0], "account": (c.get("accounts") or {}).get(k, "")} for k, v in C.items()], "chart": c.get("names") or {}}


@app.post("/api/company/{client}")
def set_company(client: str, body: dict = Depends(signed)):
    """The few answers only a person can give. The rest of the file is for the accountant."""
    p = store.data / "clients" / f"{client}.json"
    if client not in store.clients() or not p.exists():
        raise pipeline.Refused("Dossier inconnu")
    car, closed = str(body.get("car_vat_pct") or "").strip(), str(body.get("closed_until") or "").strip() or None
    if car and not (car.isdigit() and int(car) <= 50):
        raise pipeline.Refused("TVA déductible sur les voitures : un nombre entier de 0 à 50.")
    if closed:
        try:
            date.fromisoformat(closed)
        except ValueError:
            raise pipeline.Refused("Date incorrecte.")
    live, c = store.clients()[client], json.loads(p.read_text(encoding="utf-8"))
    chart, chosen = set(live.get("chart") or []), {k: str(v).strip() for k, v in (body.get("accounts") or {}).items() if k in C and str(v).strip() != (live.get("accounts") or {}).get(k, "")}
    for k, v in chosen.items():
        if v and (chart and v not in chart or not re.fullmatch(r"\d{3,8}", v)):
            raise pipeline.Refused(f"{C[k][0]} : le compte {v} n'existe pas dans Winbooks, ou il est bloqué.")
    c["accounts"] = {**(c.get("accounts") or {}), **chosen}
    if (by := str(body.get("ai_signed_by") or "").strip()[:80]) != ((c.get("ai_consent") or {}).get("signed_by") or ""):
        c["ai_consent"] = {"date": date.today().isoformat(), "signed_by": by, "provider": "google-gemma-free"} if by else None
    c.update(activity=str(body.get("activity") or "").strip()[:200], car_vat_pct=int(car) if car else None, closed_until=closed, vat_codes_checked=bool(body.get("vat_codes_checked")))
    p.with_suffix(".tmp").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    p.with_suffix(".tmp").replace(p)
    store.log(body.get("who") or "système", "réglages de la société", None, client=client, **{k: c[k] for k in ANSWERS}, accounts=chosen, ai=by)
    for d in store.rows("SELECT id FROM docs WHERE client=? AND status='review'", client):
        pipeline.reevaluate(store, d["id"])
    return {}


# ---------------------------------------------------------------- the connector calls these

@app.post("/api/agent")
def agent_poll(body: dict = Depends(signed)):
    found = {c["folder"]: c for c in body.get("companies") or []}
    remote.update(at=time.time(), list=list(found.values()), version=body.get("version"), access=body.get("access") is True)
    read, clients = [], store.clients()
    for w in store.rows("SELECT * FROM winbooks WHERE remote=1"):
        c, cl = found.get(w["folder"]), clients.get(w["client"])
        if not cl:
            continue
        if not c or c["vat"] != sync.norm_vat(cl["vat"]):
            sync.failed(store, cl["id"], f"Le dossier {w['folder']} n'est plus sur l'ordinateur où se trouve Winbooks.")
        elif c["stamp"] != w["stamp"] or w["error"]:
            if not c["busy"] or cl["id"] in sync.wanted:
                read.append({"folder": w["folder"], "client": {k: cl.get(k) for k in ("id", "name", "vat", "journals", "accounts")}})
        else:
            with store.tx() as db:
                db.execute("UPDATE winbooks SET seen=? WHERE client=?", (time.time(), cl["id"]))
    z, known = sync.zips(store, True), {sync.norm_vat(c["vat"]): c["id"] for c in clients.values()}
    return {"read": read, "draft": list(dict.fromkeys([f for f, v in drafts.items() if v is None] + (coming(list(found.values()), known.keys()) if remote["access"] else []))),  # an older program would leave the choices made there behind
            "known": known, "asks": auth.asked(store), "people": auth.users(store), "companies": company_states(known), "put": list(z["put"]), "drop": z["drop"], "exports": sync.overview(store), "placed": remote.get("placed") or []}


def company_states(known) -> list[dict]:
    return [{"name": c["name"], "state": "ready" if c.get("vat_codes_checked") else "check"} for c in store.clients().values()] + [
        {"name": s["name"], "state": "error" if s["error"] else "twice" if s["twice"] else "copying", "folder": f, "error": s["error"]} for f, s in copying.items()]


@app.post("/api/agent/people")
def agent_people(body: dict = Depends(signed)):
    """Decided on the Winbooks computer. It never touches a person in charge."""
    if body.get("remove"):
        if any(u["admin"] and u["name"] == body["remove"] for u in auth.users(store)):
            raise pipeline.Refused("Un responsable se retire sur le site, dans Réglages.")
        auth.remove_user(store, str(body["remove"]))
        store.log("PC de Winbooks", "accès retiré", None, name=str(body["remove"]))
    else:
        auth.decide(store, body.get("key"), body.get("allow") is True, "PC de Winbooks")
    return {"asks": auth.asked(store), "people": auth.users(store)}


@app.post("/api/agent/ticket")
def agent_ticket(body: dict = Depends(signed)):
    return {"ticket": auth.ticket(store, body.get("name"))}


@app.post("/api/agent/file/{client}")
async def agent_file(client: str, file: UploadFile):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise pipeline.Refused("fichier trop volumineux")
    pipeline.add(store, client, file.filename or "", data, "PC de Winbooks")
    return {}


@app.post("/api/agent/placed")
def agent_placed(body: dict = Depends(signed)):
    remote["placed"] = [str(n) for n in body.get("names") or []]
    return {}


@app.post("/api/agent/cancel")
def agent_cancel(body: dict = Depends(signed)):
    """Asked in the program on the Winbooks computer."""
    if not (sync.state(store, str(body.get("client"))) or {}).get("remote"):
        raise pipeline.Refused("Dossier inconnu")
    sync.cancel(store, str(body["client"]), str(body.get("batch")), body.get("who"))
    return {}


def brought(name: str, remote_kind: int) -> bool:
    """Waits a moment until the connector says that this export is in Winbooks' folder."""
    if not remote.get("version"):  # an older program: it brings the file, but does not say so
        return remote_kind == 1
    for _ in range(40):
        if name in (remote.get("placed") or []):
            return True
        if not remote["at"] or time.time() - remote["at"] > 30:
            return False  # that computer is off: the person downloads the file
        time.sleep(0.3)
    return False


@app.post("/api/agent/read")
def agent_read(body: dict = Depends(signed)):
    w = sync.state(store, str(body.get("client")))
    if not w or not w["remote"]:
        raise pipeline.Refused("Dossier inconnu")
    if body.get("error"):
        sync.failed(store, w["client"], str(body["error"])[:400])
    else:
        sync.take(store, w["client"], w["folder"], str(body["stamp"]), body["snap"], remote=True)
    return {}


@app.post("/api/agent/draft")
def agent_draft(body: dict = Depends(signed)):
    folder = str(body.get("folder"))
    if folder in drafts:
        try:
            drafts[folder] = "!" + str(body["error"])[:400] if body.get("error") else sync.add_company(store, body, remote=True)
        except pipeline.Refused as e:
            drafts[folder] = f"!{e}"
    elif folder in copying:
        try:
            if body.get("error"):
                raise pipeline.Refused(str(body["error"])[:400])
            sync.add_company(store, body, remote=True)
            copying.pop(folder, None)
        except pipeline.Refused as e:
            copying[folder]["error"] = str(e)
    return {}


@app.get("/api/agent/zip/{name}")
def agent_zip(name: str):
    p = sync.zips(store, True)["put"].get(name)
    return FileResponse(p) if p else Response(status_code=404)


@app.get("/api/meta")
def meta():
    cl = store.clients()
    counts = store.rows("SELECT client,status,colour,count(*) n FROM docs GROUP BY 1,2,3")
    return {"clients": [{"id": c["id"], "name": c["name"], "vat": c["vat"], "data_class": c.get("data_class", "real"), "ai": bool(pipeline.readers_for(c))} for c in cl.values()],
            "counts": counts, "concepts": {k: {"label": v[0], "purchase": k in PURCHASE} for k, v in C.items()}, "situations": pipeline.SITUATIONS, "winbooks": {c: linked(c) for c in cl}, "stuck": stuck(), "data": str(store.data.resolve()), "ai_key": llm.has_key(),
            "server": None if URL else (agent.config(store.data) or {}).get("url"), "update": None if URL else update.state["latest"],
            "pc": {"on": linked_pc(), "old": not remote.get("access"), "companies": company_states(())} if URL else None,
            "received": 0 if URL else sum(e["state"] == "waiting" for e in agent.status.get("exports") or [])}


def linked(client: str) -> dict:
    s = sync.state(store, client)
    ex = sync.exports(store, client) if s and s["data"] else []
    return {"folder": s and s["folder"], "remote": bool(s and s["remote"]), "by_hand": bool(s and s["remote"] == sync.BY_HAND), "seen": s and s["seen"], "at": s and s["at"], "error": s and s["error"], "waiting": [e for e in ex if not e["arrived"]], "last": ex[0]["batch"] if ex else None}


@app.post("/api/refresh/{client}")
def refresh(client: str):
    sync.refresh(store, client)
    return linked(client)


@app.get("/api/link/{client}")
def winbooks(client: str):
    c = store.clients().get(client)
    if not c:
        raise pipeline.Refused("Dossier inconnu")
    n = lambda t: store.rows(f"SELECT count(*) n FROM {t} AND client=?", client)[0]["n"]  # noqa: E731
    return {**linked(client), "guess": next((x["folder"] for x in sync.companies() if x["vat"] == sync.norm_vat(c["vat"])), None), "accounts": len(c.get("chart") or []), "suppliers": n("partners WHERE in_winbooks=1 AND kind='purchase'"),
            "customers": n("partners WHERE in_winbooks=1 AND kind='sale'"), "documents": n("booked WHERE 1"),
            "numbers": {j: c["last_numbers"][max(k for k in c["last_numbers"] if k.startswith(j + "/"))] for j in {k.rsplit("/", 1)[0] for k in c.get("last_numbers") or {}}}}


@app.post("/api/winbooks/{client}")
def winbooks_link(client: str, body: dict = Depends(signed)):
    """Where this company is in Winbooks: a folder here, or one that the connector sees."""
    c, folder = store.clients().get(client), str(body.get("folder") or "").strip().strip('"').strip()
    if c and (far := next((x for x in remote["list"] if x["vat"] == sync.norm_vat(c["vat"])), None)) and folder in ("", far["folder"]):
        with store.tx() as db:
            db.execute("INSERT INTO winbooks(client,folder,remote) VALUES(?,?,1) ON CONFLICT(client) DO UPDATE SET folder=excluded.folder, remote=1, stamp=NULL", (client, far["folder"]))
        sync.refresh(store, client)
    elif URL and not folder:
        raise pipeline.Refused("Cette société n'a pas été trouvée sur le PC relié. Vérifier que Compta Winbooks y est ouvert et que la société est dans C:\\winbooks\\Data.")
    elif not Path(folder).is_absolute():
        raise pipeline.Refused("Indiquer le chemin complet du dossier, par exemple C:\\winbooks\\Data\\Dupont.")
    else:
        sync.refresh(store, client, folder)
    return winbooks(client)


@app.post("/api/cancel/{client}")
def cancel(client: str, body: dict = Depends(signed)):
    sync.cancel(store, client, str(body.get("batch")), body.get("who"))
    return {}


@app.get("/api/docs")
def docs(client: str, status: str):
    return store.rows("SELECT id,file,status,number,docdate,total,colour,score,docnumber,batch, json_extract(read,'$.fields.supplier.name') supplier,"
                      " json_extract(read,'$.fields.customer.name') customer, json_extract(result,'$.direction') direction, json_extract(read,'$.format') format, " + sync.ARRIVED + " arrived"
                      " FROM docs WHERE client=? AND instr(?, status) ORDER BY CASE colour WHEN 'red' THEN 0 WHEN 'orange' THEN 1 ELSE 2 END, docdate, id LIMIT 500", client, status)


def one(doc_id):
    r = store.rows("SELECT * FROM docs WHERE id=?", doc_id)
    if not r:
        raise pipeline.Refused("Document inconnu")
    return r[0]


@app.get("/api/docs/{doc_id}")
def detail(doc_id: int):
    d = one(doc_id)
    if d["status"] == "review":  # show the document as it stands now, not as it was when it arrived
        pipeline.reevaluate(store, doc_id)
        d = one(doc_id)
    read = json.loads(d["read"]) if d["read"] else None
    return {"seal": pipeline.seal(json.loads(d["result"])) if d["result"] else None, "id": d["id"], "file": d["file"], "status": d["status"], "docnumber": d["docnumber"], "human": json.loads(d["human"]),
            "result": json.loads(d["result"]) if d["result"] else None, "fields": pipeline.fields_of(d) if read else None,
            "readers": read and read["readers"], "format": read and read["format"], "pages": len(images(d)),
            "audit": store.rows("SELECT at,who,action,detail FROM audit WHERE doc=? ORDER BY id", doc_id)}


_cache: dict[str, list[bytes]] = {}


def images(d) -> list[bytes]:
    if d["sha"] not in _cache:
        p = store.data / d["stored"]
        try:
            data, suffix = p.read_bytes(), p.suffix
            if suffix == ".xml":
                data, suffix = parse_ubl(data)[2], ".pdf"
            _cache[d["sha"]] = pages(data, suffix)[0] if data else []
        except (ReadError, OSError):
            _cache[d["sha"]] = []
        while len(_cache) > 20:
            _cache.pop(next(iter(_cache)))
    return _cache[d["sha"]]


@app.get("/api/docs/{doc_id}/page/{n}")
def page(doc_id: int, n: int):
    im = images(one(doc_id))
    return Response(im[n], media_type="image/png") if 0 <= n < len(im) else Response(status_code=404)


@app.post("/api/upload/{client}")
async def upload(client: str, files: list[UploadFile]):
    out, refused = [], []
    for f in files:  # one bad file does not stop the others
        data = await f.read(MAX_BYTES + 1)
        try:
            if len(data) > MAX_BYTES:
                raise pipeline.Refused("fichier trop volumineux")
            out.append(pipeline.add(store, client, f.filename or "", data)[1])
        except pipeline.Refused as e:
            refused.append(f"{f.filename} : {e}")
    return {"added": sum(out), "already": len(out) - sum(out), "refused": refused}


@app.post("/api/docs/{doc_id}/{action}")
def act(doc_id: int, action: str, body: dict = Depends(signed)):
    who = body.get("who")
    if action == "edit":
        return pipeline.edit(store, doc_id, who, body.get("fields"), body.get("concepts"), body.get("situation"), body.get("confirmed"))
    if action == "approve":
        return pipeline.approve(store, doc_id, who, str(body.get("seal")))
    if action == "reject":
        pipeline.reject(store, doc_id, who, body.get("reason"))
    elif action == "reopen":
        pipeline.reopen(store, doc_id, who)
    else:
        raise pipeline.Refused("Action inconnue")
    return {}


@app.post("/api/export/{client}")
def export(client: str, body: dict = Depends(signed)):
    sync.refresh(store, client)  # last numbers, accounts and cards as they are in Winbooks now
    folder = pipeline.export(store, client, body.get("who")).resolve()
    zip_ = next(folder.glob("*.zip"), None)
    far = (sync.state(store, client) or {}).get("remote")
    placed = bool(zip_) and (brought(zip_.name, far) if far else zip_.name in place_exports())
    return {"folder": str(folder), "batch": folder.name, "zip": zip_ and zip_.name, "placed": placed}


@app.get("/api/zip/{client}/{batch}")
def zip_file(client: str, batch: str):
    if not store.rows("SELECT 1 FROM docs WHERE client=? AND batch=? LIMIT 1", client, batch):
        raise pipeline.Refused("Export inconnu")
    folder = store.data / "exports" / client / batch
    if p := next(folder.glob("*.zip"), None):
        return FileResponse(p, filename=p.name)
    out = io.BytesIO()  # no file for Winbooks' import menu: the text files for WBLinkInterface
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.glob("*.*")):
            z.write(f, f.name)
    return Response(out.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{client}_{batch}.zip"'})


def place_exports() -> list[str]:
    """Winbooks on this computer: its import menu finds the waiting exports by itself."""
    z = sync.zips(store, False)
    try:
        return sync.deliver(list(z["put"]), z["drop"], lambda n: z["put"][n].read_bytes())
    except OSError:
        return []  # next time; the screen also offers the file itself


# ---------------------------------------------------------------- only in the program on one's own computer

def here():
    if URL:
        raise pipeline.Refused("Seulement dans le programme installé sur l'ordinateur.")


@app.get("/api/received")
def received():
    """The exports made on the website, as the connector last saw them."""
    here()
    cfg = agent.config(store.data)
    return {"url": cfg and cfg["url"], "ok": agent.status.get("ok"), "error": agent.status.get("error"), "folder": agent.status.get("folder"), "exports": agent.status.get("exports") or [], "can_open": hasattr(os, "startfile"),
            **{k: agent.status.get(k) for k in ("asks", "people", "companies")}}


def ask_site(path: str, body: dict) -> dict:
    here()
    if not (cfg := agent.config(store.data)):
        raise pipeline.Refused("Ce PC n'est pas relié au site.")
    try:
        with agent.client(cfg) as c:
            r = c.post(path, json=body)
            if r.is_error:
                raise pipeline.Refused(str(r.json().get("error") or r.status_code))
            return r.json()
    except (agent.httpx.HTTPError, ValueError) as e:
        raise pipeline.Refused(f"Le site ne répond pas ({type(e).__name__}).") from e


@app.post("/api/received/people")
def received_people(body: dict = Depends(signed)):
    agent.status.update(ask_site("/api/agent/people", {k: body.get(k) for k in ("key", "allow", "remove")}))
    return {}


@app.post("/api/received/site")
def received_site():
    """The website, already signed in. The ticket is after the #: it is never sent in an address or written in a log."""
    here()
    cfg = agent.config(store.data) or {}
    webbrowser.open(f"{cfg.get('url')}/#entrer={ask_site('/api/agent/ticket', {'name': cfg.get('name')})['ticket']}")
    return {}


@app.post("/api/received/open")
def received_open():
    here()
    if not (folder := agent.status.get("folder")) or not hasattr(os, "startfile"):
        raise pipeline.Refused("Le dossier Export de Winbooks n'a pas été trouvé sur ce PC.")
    os.startfile(folder)
    return {}


@app.post("/api/received/cancel")
def received_cancel(body: dict = Depends(signed)):
    return ask_site("/api/agent/cancel", {k: body.get(k) for k in ("client", "batch", "who")})


@app.get("/api/update")
def update_state():
    here()
    return {**update.state, "possible": update.possible()}


@app.post("/api/update/check")
def update_check():
    here()
    update.check()
    return update_state()


@app.post("/api/update")
def update_install():
    here()
    update.install(store.data)
    return update_state()


@app.get("/api/grids/{client}")
def grids(client: str, start: str, end: str):
    return {"grids": pipeline.grids_total(store, client, start, end), "waiting": store.rows("SELECT count(*) n FROM docs WHERE client=? AND status='review'", client)[0]["n"]}


def stuck() -> list[str]:
    """Files dropped in an inbox that will never be read: shown on screen, never ignored in silence."""
    return [f"{p.parent.name}/{p.name}" for p in (store.data / "inbox").glob("*/*") if p.is_file() and not p.name.startswith((".", "~")) and p.name.lower() not in ("thumbs.db", "desktop.ini")
            and (p.suffix.lower() not in pipeline.SUFFIXES or p.stat().st_size > MAX_BYTES or p.stat().st_size == 0 and time.time() - p.stat().st_mtime > 60)]


def watch_inbox(sizes={}):
    for c in store.clients():
        folder = store.data / "inbox" / c
        folder.mkdir(parents=True, exist_ok=True)
        for p in folder.iterdir():
            if not p.is_file() or p.suffix.lower() not in pipeline.SUFFIXES:
                continue
            size = p.stat().st_size
            if sizes.get(p) != size:  # still being copied: wait for a stable size
                sizes[p] = size
                continue
            if 0 < size <= MAX_BYTES:
                try:
                    p.rename(p)  # Windows refuses while another program has the file open: next time
                    pipeline.add(store, c, p.name, p.read_bytes())
                    done = folder / "traites"
                    done.mkdir(exist_ok=True)
                    p.replace(done / f"{int(time.time())}-{p.name}")
                except OSError:
                    continue  # one locked file never blocks the others
            sizes.pop(p, None)


def worker():
    def run(i):
        try:
            pipeline.process(store, i)
        except Exception as e:  # an unexpected failure must reach the human, not stay in the queue for ever
            traceback.print_exc()
            with store.tx() as db:
                db.execute("UPDATE docs SET status='error', colour='red', score=0, result=? WHERE id=?", (json.dumps(
                    {"checks": [{"id": "CRASH", "colour": "red", "points": 100, "confirmable": False, "confirmed": False, "msg": f"Erreur interne : {type(e).__name__} {e}"[:300]}],
                     "score": 0, "colour": "red", "can_approve": False}), i))
                store.log("système", "erreur", i, error=repr(e)[:300])
    with ThreadPoolExecutor(3) as pool:
        while True:
            try:
                for c in store.clients().values():
                    store.seed_partners(c)
                watch_inbox()
            except Exception:
                traceback.print_exc()
            todo = [r["id"] for r in store.rows("SELECT id FROM docs WHERE status='queued' ORDER BY id LIMIT 30")]
            list(pool.map(run, todo))
            time.sleep(0.2 if todo else 2)


def follow_winbooks():
    while True:
        for r in store.rows("SELECT client FROM winbooks WHERE remote=0"):
            try:
                sync.refresh(store, r["client"], quiet=True)
            except pipeline.Refused:
                pass  # kept in the table, shown on screen
            except Exception:
                traceback.print_exc()
        place_exports()
        time.sleep(5)


def server() -> uvicorn.Server:
    """Starts the background work and returns the web server, ready to run."""
    pipeline.recover(store)
    for f, a in ((worker, ()), (follow_winbooks, ()), *(() if URL else ((agent.run, (store,)),)), *(((update.watch, ()),) if not URL and update.possible() else ())):
        threading.Thread(target=f, args=a, daemon=True).start()
    print(f"Ouvrir {URL or f'http://127.0.0.1:{PORT}'}   Dossiers : {store.data / 'clients'}", flush=True)
    if URL and not auth.users(store) and os.environ.get("COMPTA_ADMIN") and os.environ.get("COMPTA_PASSWORD"):
        auth.add_user(store, os.environ["COMPTA_ADMIN"], os.environ["COMPTA_PASSWORD"], admin=True, first=True)
    if URL and not auth.users(store):
        print(f"Premier démarrage. Code pour créer le compte du responsable : {SETUP['code']}", flush=True)
    host = os.environ.get("COMPTA_BIND") or ("0.0.0.0" if URL else "127.0.0.1")
    return uvicorn.Server(uvicorn.Config(app, host=host, port=PORT, log_level="warning", server_header=False))


if __name__ == "__main__":
    if os.environ.get("COMPTA_OPEN"):  # set by demarrer.bat
        threading.Timer(1, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
    server().run()
