"""Review screen and background worker. Start: python -m compta.app [data folder]   then open http://127.0.0.1:8765

Listens on this computer only. Files dropped in data/inbox/<client id>/ are picked up automatically.
"""
import json
import os
import sys
import threading
import time
import traceback
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response

from . import pipeline
from .engine import C, PURCHASE
from .read import MAX_BYTES, ReadError, pages, parse_ubl
from .store import DATA, Store

PORT = 8765
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
store = Store(Path(sys.argv[1]) if __name__ == "__main__" and len(sys.argv) > 1 else DATA)


@app.middleware("http")
async def local_only(request: Request, call_next):
    """No login: the screen is reachable from this computer only, and other websites cannot drive it."""
    if request.headers.get("host") not in HOSTS:
        return JSONResponse({"error": "accès local uniquement"}, 403)
    if request.method != "GET" and request.headers.get("x-compta") != "1":
        return JSONResponse({"error": "requête refusée"}, 403)
    r = await call_next(request)
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    r.headers["X-Content-Type-Options"] = "nosniff"
    return r


@app.exception_handler(pipeline.Refused)
async def refused(_, e):
    return JSONResponse({"error": str(e)}, 409)


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("index.html"), media_type="text/html; charset=utf-8")


@app.get("/api/meta")
def meta():
    cl = store.clients()
    counts = store.rows("SELECT client,status,colour,count(*) n FROM docs GROUP BY 1,2,3")
    return {"clients": [{"id": c["id"], "name": c["name"], "vat": c["vat"], "data_class": c.get("data_class", "real"), "ai": bool(pipeline.readers_for(c))} for c in cl.values()],
            "counts": counts, "concepts": {k: {"label": v[0], "purchase": k in PURCHASE} for k, v in C.items()}, "situations": pipeline.SITUATIONS, "stuck": stuck(), "data": str(store.data.resolve())}


@app.get("/api/docs")
def docs(client: str, status: str):
    return store.rows("SELECT id,file,status,number,docdate,total,colour,score,docnumber,batch, json_extract(read,'$.fields.supplier.name') supplier,"
                      " json_extract(read,'$.fields.customer.name') customer, json_extract(result,'$.direction') direction, json_extract(read,'$.format') format"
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
def act(doc_id: int, action: str, body: dict):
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
def export(client: str, body: dict):
    folder = pipeline.export(store, client, body.get("who")).resolve()
    return {"folder": str(folder), "zip": next((str(p) for p in folder.glob("*.zip")), None)}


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


if __name__ == "__main__":
    pipeline.recover(store)
    threading.Thread(target=worker, daemon=True).start()
    print(f"Ouvrir http://127.0.0.1:{PORT}   Dossiers : {store.data / 'clients'}")
    if os.environ.get("COMPTA_OPEN"):  # set by demarrer.bat
        threading.Timer(1, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
