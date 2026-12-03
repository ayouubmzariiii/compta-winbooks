"""Keeps the program in step with the company's live Winbooks folder. Winbooks is only ever READ: its tables are copied to a temporary
folder first, and none of it is sent to a model.

Two ways to the same result: Winbooks on this computer (folder read here), or on another one, where agent.py reads it and sends only the
result of read(). cancel() takes back an export that never reached Winbooks.
"""
import base64
import json
import re
import shutil
import tempfile
import threading
import time
import unicodedata
from pathlib import Path

from . import pipeline
from .connect import connect, find, read_dbf
from .engine import partner_key
from .ids import norm_vat
from .package import TABLES, template
from .pipeline import Refused
from .store import Store, now

USUAL, EXPORT = Path("C:/winbooks/Data"), Path("C:/winbooks/Export")
ZIPNAME = re.compile(r"[A-Za-z0-9_-]{1,60}_\d{8}T\d{6}-\d+\.zip")
BROKEN = (SystemExit, OSError, KeyError, ValueError, IndexError)
_lock = threading.Lock()
BY_HAND = 2  # value of winbooks.remote: 0 = folder on this computer, 1 = through the connector, 2 = files sent from the browser


# ---------------------------------------------------------------- on the computer where Winbooks is

def files(folder: Path) -> list[Path]:
    main = find(folder, "ACT") if folder.is_dir() else None
    if not main:
        raise Refused(f"Aucune société Winbooks dans {folder}. Choisir le dossier de la société, par exemple C:\\winbooks\\Data\\Dupont.")
    code = main.name[:-len("ACT.DBF")].upper()
    want = {code + n.upper() for n in (*TABLES, "PARAM.DBF", "CODEVAT.DBF")}
    return [p for p in main.parent.iterdir() if p.name.upper() in want or re.fullmatch(re.escape(code) + r"DBK_\d+\.DBF", p.name.upper())]


def stamp(paths: list[Path]) -> str:
    return json.dumps(sorted((p.name, (s := p.stat()).st_size, s.st_mtime_ns) for p in paths))


def company(folder: Path) -> dict:
    """Name, VAT number and state of one Winbooks folder, without reading its entries."""
    src = files(folder)
    param = {r["ID"].upper(): r["VALUE"] for r in read_dbf(next(p for p in src if p.name.upper().endswith("PARAM.DBF")))[1]}
    return {"folder": str(folder), "name": param.get("SOCNAME", ""), "vat": norm_vat("BE" + re.sub(r"\D", "", param.get("SOCVATNO", ""))), "stamp": stamp(src),
            "busy": time.time() - max(p.stat().st_mtime for p in src) < 10}


def companies(extra=()) -> list[dict]:
    out = []
    for d in [d for base in (USUAL, *map(Path, extra)) if base.is_dir() for d in (*([base] if any(base.glob("*ACT.DBF")) else []), *sorted(base.iterdir()))]:
        try:
            if d.is_dir():
                out.append(company(d))
        except (Refused, StopIteration, *BROKEN):
            continue
    return out


def copied(folder: Path, work):
    """work(copy) on a copy in which no table changed while it was made. Returns (state of the folder, result)."""
    src = files(folder)
    with tempfile.TemporaryDirectory() as t:
        for _ in range(4):
            mark = stamp(src)
            for p in src:
                shutil.copy2(p, t)
            if stamp(src) == mark:
                return mark, work(Path(t))
            time.sleep(1)
    raise Refused("Winbooks est en train d'enregistrer. Réessayer dans un instant.")


def read(copy: Path, client: dict) -> dict:
    """What the program needs, and nothing more: no bank entries, no balances, no general ledger."""
    vat = company(copy)["vat"]
    if vat != norm_vat(client["vat"]):
        raise Refused(f"Ce dossier Winbooks n'est pas celui de {client['name']} : le numéro de TVA est différent.")
    new, _ = connect(copy, client["id"], client)
    # TYPE 3 = accounts; the others are only titles. A locked account refuses entries.
    names = {r["NUMBER"]: r.get("NAME11", "") for r in read_dbf(find(copy, "ACF"))[1] if r["TYPE"] == "3" and r.get("ISLOCKED") != "T"}
    refs = [[{"1": "sale", "2": "purchase"}[r["TYPE"]], r["NUMBER"]] for r in read_dbf(find(copy, "CSF"))[1] if r["TYPE"] in ("1", "2")]
    booked = {}
    for r in read_dbf(find(copy, "ACT"))[1]:
        if r["DBKTYPE"] in ("0", "1", "2", "3") and r["DOCTYPE"] in ("1", "2"):  # the line of the customer or supplier holds the total
            d = r["DATEDOC"] or r["DATE"]
            b = booked.setdefault((r["DBKCODE"], r["DOCNUMBER"]), [r["DBKCODE"], r["DOCNUMBER"], r["DBKTYPE"], r["ACCOUNTRP"], f"{d[:4]}-{d[4:6]}-{d[6:]}", 0, r["COMMENT"]])
            b[5] += round(float(r["AMOUNTEUR"] or 0) * 100)
    try:
        pack = base64.b64encode(template(copy)).decode()
    except ValueError:
        pack = None  # no zip for this company: ACT.TXT stays usable, an old template would block the export of a new year
    return {"keep": {k: new[k] for k in ("last_numbers", "accounts", "act_extra", "csf_extra")} | {"chart": list(names), "names": names},
            "cards": new["suppliers"], "refs": refs, "booked": [[*b[:5], abs(b[5]), b[6]] for b in booked.values()], "zip": pack}


def export_folder(folders=()) -> Path | None:
    """Where the import menu of this Winbooks looks: next to its Data folder. None: no Winbooks here."""
    for base in (b for f in folders for b in list(Path(f).parents)[:2]):  # given: the Data folder, or one company in it
        if (base / "Export").is_dir():
            return base / "Export"
    if not EXPORT.is_dir() and USUAL.is_dir():
        EXPORT.mkdir(exist_ok=True)
    return EXPORT if EXPORT.is_dir() else None


def deliver(put: list, drop: list, fetch, folder: Path | None = None) -> list[str]:
    """Exports waiting for Winbooks are placed where its import menu looks; those imported or cancelled are removed, so they cannot be imported twice.
    Returns the names that are in place."""
    EXPORT = folder or export_folder()
    if not EXPORT:
        return []
    for name in filter(ZIPNAME.fullmatch, drop):
        try:
            (EXPORT / name).unlink(missing_ok=True)
        except OSError:
            pass  # still open in Winbooks: next time
    for name in filter(ZIPNAME.fullmatch, put):
        if not (EXPORT / name).exists():
            tmp = EXPORT / (name + ".tmp")
            tmp.write_bytes(fetch(name))
            tmp.replace(EXPORT / name)
    return [n for n in put if ZIPNAME.fullmatch(n) and (EXPORT / n).exists()]


# ---------------------------------------------------------------- on the computer where the program is

def state(store: Store, client_id: str) -> dict | None:
    r = store.rows("SELECT * FROM winbooks WHERE client=?", client_id)
    return r[0] if r else None


def failed(store: Store, client_id: str, why: str):
    with store.tx() as db:  # keep what was read last time, but say it is old
        db.execute("UPDATE winbooks SET error=?, seen=? WHERE client=?", (why, time.time(), client_id))


def refresh(store: Store, client_id: str, folder: str | None = None, quiet=False) -> bool:
    """True when something was read. quiet: the regular check, which waits until nobody is typing in Winbooks. Raises Refused."""
    client, old = store.clients().get(client_id), state(store, client_id)
    if not client:
        raise Refused("Dossier inconnu")
    if old and old["remote"] == BY_HAND and not folder:
        return False  # only a person can send newer files
    if old and old["remote"] and not folder:
        return False if quiet else wait(store, client_id)
    folder = folder or (old or {}).get("folder")
    if not folder:
        return False
    with _lock:
        try:
            c = company(Path(folder))
            if old and old["folder"] == folder and old["stamp"] == c["stamp"] and not old["error"] or quiet and c["busy"]:
                return False
            mark, snap = copied(Path(folder), lambda t: read(t, client))
            take(store, client_id, folder, mark, snap)
        except (Refused, StopIteration, *BROKEN) as e:
            why = str(e) if isinstance(e, Refused) else f"Lecture de Winbooks impossible : {e}"
            failed(store, client_id, why)
            raise Refused(why) from e
    return True


wanted: dict[tuple, float] = {}  # clients whose screen is waiting for the other computer


def wait(store: Store, client_id: str, seconds=25) -> bool:
    """Winbooks is on another computer: its connector looks every few seconds. Wait until it has looked after this moment."""
    start, before = time.time(), state(store, client_id)["at"]
    wanted[str(store.data), client_id] = start
    while time.time() - start < seconds:
        s = state(store, client_id)
        if (s["seen"] or 0) > start:
            wanted.pop((str(store.data), client_id), None)
            if s["error"]:
                raise Refused(s["error"])
            return s["at"] != before
        time.sleep(0.3)
    raise Refused("L'ordinateur où se trouve Winbooks ne répond pas. Vérifier qu'il est allumé, connecté à internet, et que Compta Winbooks y est ouvert.")


def take(store: Store, cid: str, folder: str, mark: str, snap: dict, remote=False):
    tpl = store.data / "clients" / f"{cid}_winbooks.zip"
    with store.tx() as db:
        for s in snap["cards"]:
            card(store, db, cid, s)
        refs = {tuple(x) for x in snap["refs"]}
        for p in store.rows("SELECT key,ref,kind FROM partners WHERE client=? AND in_winbooks=1", cid):
            if (p["kind"], p["ref"]) not in refs:  # its import never happened, or the card was deleted: send it again with the next invoice
                db.execute("UPDATE partners SET in_winbooks=0 WHERE client=? AND key=? AND kind=?", (cid, p["key"], p["kind"]))
        db.execute("DELETE FROM booked WHERE client=?", (cid,))
        db.executemany("INSERT INTO booked VALUES(?,?,?,?,?,?,?,?)", [(cid, *b) for b in snap["booked"]])
        db.execute("INSERT OR REPLACE INTO winbooks(client,folder,remote,at,seen,stamp,error,data) VALUES(?,?,?,?,?,?,NULL,?)",
                   (cid, folder, int(remote), now(), time.time(), mark, json.dumps(snap["keep"], ensure_ascii=False)))
        store.log("système", "lu dans Winbooks", None, client=cid, accounts=len(snap["keep"]["chart"]), cards=len(snap["cards"]), documents=len(snap["booked"]))
        for d in store.rows("SELECT id FROM docs WHERE client=? AND status='review'", cid):
            pipeline.reevaluate(store, d["id"])
    if snap["zip"]:
        tpl.with_suffix(".tmp").write_bytes(base64.b64decode(snap["zip"]))
        tpl.with_suffix(".tmp").replace(tpl)
    else:
        tpl.unlink(missing_ok=True)


def card(store: Store, db, cid: str, s: dict):
    """The card in Winbooks decides on the reference; what people validated here is kept."""
    key, kind = partner_key(s), s["kind"]
    same = store.rows("SELECT key FROM partners WHERE client=? AND ref=? AND kind=? AND key<>?", cid, s["ref"], kind, key)
    if same and store.partner(cid, s, kind):
        db.execute("DELETE FROM partners WHERE client=? AND key=? AND kind=?", (cid, same[0]["key"], kind))
    elif same:  # its VAT number or name was changed in Winbooks
        db.execute("UPDATE partners SET key=?, name=?, vat=?, country=? WHERE client=? AND key=? AND kind=?", (key, s["name"], s["vat"], s["country"], cid, same[0]["key"], kind))
    store.learn(cid, s, kind, s.get("concepts") or [], in_winbooks=True)
    db.execute("UPDATE partners SET ref=?, name=?, in_winbooks=1 WHERE client=? AND key=? AND kind=?", (s["ref"], s["name"], cid, key, kind))


def sent(store: Store, folder: Path, name: str, may_add: bool) -> str:
    """Winbooks files sent from the browser: a new company, or a newer state of a known one (found by its VAT number)."""
    try:
        vat = company(folder)["vat"]
        c = next((c for c in store.clients().values() if norm_vat(c["vat"]) == vat), None)
        if not c and not may_add:
            raise Refused("Cette société n'est pas encore ici. Le responsable doit l'ajouter.")
        if not c:
            return add_company(store, {**draft(folder), "folder": name}, BY_HAND)
        mark, snap = copied(folder, lambda t: read(t, c))
    except (StopIteration, *BROKEN) as e:
        raise Refused(f"Fichiers Winbooks incomplets ou illisibles. Choisir le dossier d'une seule société. Détail : {e}") from e
    with _lock:
        take(store, c["id"], name, mark, snap, BY_HAND)
    return c["id"]


def draft(folder: Path) -> dict:
    """A new company: the client file proposed from its Winbooks folder, the list to check, and the first reading."""
    def work(t):
        client, report = connect(t, "x")
        return {"client": client, "report": report, "snap": read(t, client)}
    mark, out = copied(folder, work)
    return {**out, "folder": str(folder), "stamp": mark}


def add_company(store: Store, d: dict, remote=False) -> str:
    clients = store.clients()
    if same := next((c for c in clients.values() if norm_vat(c["vat"]) == d["client"]["vat"]), None):
        raise Refused(f"Cette société existe déjà : {same['name']}.")
    name = unicodedata.normalize("NFKD", re.split(r"[\\/]", d["folder"].rstrip("\\/"))[-1]).encode("ascii", "ignore").decode().lower()
    base = cid = re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:30] or "societe"
    n = 1
    while cid in clients or (store.data / "clients" / f"{cid}.json").exists():
        n += 1
        cid = f"{base}-{n}"
    folder = store.data / "clients"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{cid}_a_verifier.txt").write_text(d["report"].replace("x.json", f"{cid}.json"), encoding="utf-8")
    (folder / f"{cid}.json").write_text(json.dumps({**d["client"], "id": cid}, ensure_ascii=False, indent=1), encoding="utf-8")
    take(store, cid, d["folder"], d["stamp"], d["snap"], remote)
    return cid


# what became of an exported document: 'oui', 'non', or 'pris' when Winbooks holds another document under its number
ARRIVED = """CASE WHEN docs.status<>'exported' OR NOT EXISTS(SELECT 1 FROM winbooks w WHERE w.client=docs.client AND w.data IS NOT NULL) THEN NULL ELSE
 coalesce((SELECT CASE WHEN b.cents=CAST(round(docs.total*100) AS INTEGER) THEN 'oui' ELSE 'pris' END FROM booked b
  WHERE b.client=docs.client AND b.journal=json_extract(docs.result,'$.entry.journal') AND b.number=docs.docnumber),'non') END"""


def exports(store: Store, client_id: str) -> list[dict]:
    """Batches, the newest first, with what became of them."""
    return store.rows(f"SELECT batch, count(*) n, sum(arrived='oui') arrived, sum(arrived='pris') taken FROM (SELECT batch, {ARRIVED} arrived FROM docs WHERE client=? AND status='exported') "
                      "GROUP BY batch ORDER BY batch DESC", client_id)


def zips(store: Store, remote: bool) -> dict:
    """{put: {name: path} waiting for Winbooks, drop: [names] imported or cancelled}"""
    put, drop = {}, []
    for w in store.rows("SELECT client FROM winbooks WHERE (remote>0)=? AND data IS NOT NULL AND error IS NULL", int(remote)):
        cid = w["client"]
        for e in exports(store, cid)[:30]:
            for p in (store.data / "exports" / cid / e["batch"]).glob("*.zip"):
                if e["arrived"] or e["taken"]:
                    drop.append(p.name)
                else:
                    put[p.name] = p
        drop += [p.name for p in (store.data / "exports_annules" / cid).glob("*/*.zip")]
    return {"put": put, "drop": drop}


def overview(store: Store) -> list[dict]:
    """The last exports of every company, for the program on the Winbooks computer."""
    out, clients = [], store.clients()
    for w in store.rows("SELECT client FROM winbooks WHERE remote>0"):
        for i, e in enumerate(exports(store, w["client"])[:5] if w["client"] in clients else []):
            if p := next((store.data / "exports" / w["client"] / e["batch"]).glob("*.zip"), None):
                out.append({"name": p.name, "client": w["client"], "company": clients[w["client"]]["name"], "batch": e["batch"], "n": e["n"], "last": i == 0,
                            "state": "imported" if e["arrived"] else "taken" if e["taken"] else "waiting"})
    return sorted(out, key=lambda e: e["batch"], reverse=True)


def cancel(store: Store, client_id: str, batch: str, who: str):
    """Put back to 'approved' a batch that Winbooks never received. Only the last one: later numbers follow on from it."""
    who = pipeline._who(who)
    if not state(store, client_id):
        raise Refused("Relier d'abord cette société à Winbooks : le programme doit vérifier que cet export n'y est pas.")
    s = state(store, client_id)
    if s["remote"] == BY_HAND and time.time() - s["seen"] > 600:
        raise Refused("Envoyer d'abord les fichiers Winbooks actuels (bouton Actualiser) : le programme doit vérifier que cet export n'y est pas.")
    refresh(store, client_id)
    with pipeline._export_lock, store.tx() as db:
        last = exports(store, client_id)
        if not last or last[0]["batch"] != batch:
            raise Refused("Seul le dernier export peut être annulé.")
        if last[0]["arrived"]:
            raise Refused("Cet export est déjà dans Winbooks : corriger la pièce dans Winbooks.")
        start = int(store.clients()[client_id].get("bookyear_start_month", 1))
        for d in store.rows("SELECT * FROM docs WHERE client=? AND batch=?", client_id, batch):
            res, f = json.loads(d["result"]), pipeline.fields_of(d)
            e = res["entry"]
            db.execute("UPDATE counters SET last=last-1 WHERE client=? AND journal=? AND year=?", (client_id, e["journal"], str(int(e["date"][:4]) - (int(e["date"][5:7]) < start))))
            store.forget(client_id, res["direction"], f["supplier"] if res["direction"] == "purchase" else f["customer"], res["line_concepts"])
            db.execute("UPDATE docs SET status='approved', docnumber=NULL, batch=NULL WHERE id=?", (d["id"],))
            store.log(who, "export annulé, absent de Winbooks", d["id"], batch=batch)
        old = store.data / "exports" / client_id / batch
        if old.exists():  # its zip must not be imported any more
            gone = store.data / "exports_annules" / client_id
            gone.mkdir(parents=True, exist_ok=True)
            old.rename(gone / batch)
