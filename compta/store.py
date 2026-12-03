"""SQLite storage. The audit log is append-only: the database itself refuses updates and deletes (R21)."""
import hashlib
import json
import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .engine import canon_number, is_extra, line_key, partner_key

DATA = Path(os.environ.get("COMPTA_DATA") or Path(__file__).resolve().parent.parent / "data")
SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, client TEXT NOT NULL, file TEXT NOT NULL, sha TEXT NOT NULL, stored TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN('queued','review','approved','rejected','exported','error')), read TEXT, human TEXT NOT NULL DEFAULT '{}',
  result TEXT, dupkey TEXT, number TEXT, docdate TEXT, total TEXT, colour TEXT, score INTEGER, docnumber TEXT, batch TEXT,
  created TEXT NOT NULL, UNIQUE(client, sha));
CREATE INDEX IF NOT EXISTS dup ON docs(client, dupkey);
CREATE TABLE IF NOT EXISTS partners(client TEXT, key TEXT, name TEXT, vat TEXT, country TEXT, ref TEXT, ibans TEXT NOT NULL DEFAULT '[]',
  concepts TEXT NOT NULL DEFAULT '[]', kind TEXT, in_winbooks INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(client, key, kind), UNIQUE(client, ref, kind));
CREATE TABLE IF NOT EXISTS memory(client TEXT, kind TEXT, partner TEXT, line TEXT, concept TEXT, PRIMARY KEY(client, kind, partner, line, concept));
CREATE TABLE IF NOT EXISTS counters(client TEXT, journal TEXT, year TEXT, last INTEGER, PRIMARY KEY(client, journal, year));
CREATE TABLE IF NOT EXISTS winbooks(client TEXT PRIMARY KEY, folder TEXT NOT NULL, remote INTEGER NOT NULL DEFAULT 0, at TEXT, seen REAL, stamp TEXT, error TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY COLLATE NOCASE, hash TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS booked(client TEXT, journal TEXT, number TEXT, dbktype TEXT, ref TEXT, date TEXT, cents INTEGER, comment TEXT, PRIMARY KEY(client, journal, number));
CREATE INDEX IF NOT EXISTS booked_ref ON booked(client, ref);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT NOT NULL, who TEXT NOT NULL, action TEXT NOT NULL, doc INTEGER,
  detail TEXT NOT NULL, chain TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'audit log is append-only'); END;
"""
_lock = threading.RLock()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, data: Path = DATA):
        self.data = Path(data)
        self.data.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.data / "compta.db", check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        # ponytail: one lock and one connection for the whole app; enough for one office, use a server database beyond that
        with _lock:
            if self.db.in_transaction:
                yield self.db
                return
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def rows(self, sql, *a):
        with _lock:
            return [dict(r) for r in self.db.execute(sql, a)]

    def log(self, who, action, doc=None, **detail):
        with self.tx() as db:
            prev = db.execute("SELECT chain FROM audit ORDER BY id DESC LIMIT 1").fetchone()
            at, d = now(), json.dumps(detail, ensure_ascii=False, sort_keys=True, default=str)
            chain = hashlib.sha256("|".join([prev["chain"] if prev else "", at, who, action, str(doc), d]).encode()).hexdigest()
            db.execute("INSERT INTO audit(at,who,action,doc,detail,chain) VALUES(?,?,?,?,?,?)", (at, who, action, doc, d, chain))

    def audit_intact(self) -> bool:
        prev = ""
        for r in self.rows("SELECT * FROM audit ORDER BY id"):
            prev = hashlib.sha256("|".join([prev, r["at"], r["who"], r["action"], str(r["doc"]), r["detail"]]).encode()).hexdigest()
            if prev != r["chain"]:
                return False
        return True

    # --- clients
    def clients(self) -> dict:
        d = self.data / "clients"
        out = {}
        for p in sorted(d.glob("*.json")) if d.exists() else []:
            c = json.loads(p.read_text(encoding="utf-8"))
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", str(c.get("id"))):
                raise ValueError(f"{p.name} : identifiant de dossier invalide")
            out[c["id"]] = c
        for w in self.rows("SELECT client,data FROM winbooks WHERE data IS NOT NULL"):  # what Winbooks holds now; the accountant's own choices stay
            if c := out.get(w["client"]):
                d = json.loads(w["data"])
                c.update(d, accounts={**d["accounts"], **(c.get("accounts") or {})}, last_numbers={**(c.get("last_numbers") or {}), **d["last_numbers"]})
        return out

    def seed_partners(self, client: dict):
        """Partners listed in the client file are already validated and exist in Winbooks."""
        with self.tx():
            for s in client.get("suppliers") or []:
                concepts = s.get("concepts") or ([s["concept"]] if s.get("concept") else [])
                kind = s.get("kind") or ("purchase" if concepts else "sale")
                if not self.partner(client["id"], s, kind):
                    self.learn(client["id"], s, kind, concepts, in_winbooks=True)

    # --- partners
    def partner(self, client: str, p: dict, kind: str) -> dict | None:
        r = self.rows("SELECT * FROM partners WHERE client=? AND key=? AND kind=?", client, partner_key(p), kind)
        return {**r[0], "ibans": json.loads(r[0]["ibans"]), "concepts": json.loads(r[0]["concepts"])} if r else None

    def learn(self, client: str, p: dict, kind: str, concepts: list, in_winbooks=False) -> dict:
        """Remember what a human validated. First validated concept first."""
        with self.tx() as db:
            old = self.partner(client, p, kind)
            ibans = list(dict.fromkeys(((old or {}).get("ibans") or []) + [x for x in (p.get("iban"), p.get("bank_other"), *(p.get("accounts") or [])) if x]))
            cs = list(dict.fromkeys(((old or {}).get("concepts") or []) + concepts))
            if old:
                db.execute("UPDATE partners SET ibans=?, concepts=? WHERE client=? AND key=? AND kind=?",
                           (json.dumps(ibans), json.dumps(cs), client, partner_key(p), kind))
            else:
                ref = p.get("ref") or (re.sub(r"[^A-Z0-9]", "", p["vat"])[-10:] if p.get("vat")
                                       else "X" + hashlib.sha256(partner_key(p).encode()).hexdigest()[:9].upper())
                base, n = ref, 1
                while not p.get("ref") and self.rows("SELECT 1 FROM partners WHERE client=? AND ref=? AND kind=?", client, ref, kind):
                    n += 1
                    ref = f"{base[:8]}{n:02d}"  # an existing card already uses this reference: importing it again would replace that card
                db.execute("INSERT INTO partners VALUES(?,?,?,?,?,?,?,?,?,?)",
                           (client, partner_key(p), p.get("name"), p.get("vat"), p.get("country") or (p.get("vat") or "")[:2],
                            ref, json.dumps(ibans), json.dumps(cs), kind, int(in_winbooks)))
            return self.partner(client, p, kind)

    # --- lines already validated by a human. Purchases: per supplier. Sales: for the whole company, which sells the same things to everyone.
    def remember(self, client: str, kind: str, partner: dict, lines: list):
        with self.tx() as db:
            for ln in lines:
                if line_key(ln["description"]) and ln["concept"] and not is_extra(ln):
                    db.execute("INSERT OR IGNORE INTO memory VALUES(?,?,?,?,?)",
                               (client, kind, partner_key(partner) if kind == "purchase" else "", line_key(ln["description"]), ln["concept"]))

    def forget(self, client: str, kind: str, partner: dict, lines: list):
        with self.tx() as db:
            for ln in lines:
                db.execute("DELETE FROM memory WHERE client=? AND kind=? AND partner=? AND line=? AND concept=?",
                           (client, kind, partner_key(partner) if kind == "purchase" else "", line_key(ln["description"]), ln["concept"]))

    def recall(self, client: str, kind: str, partner: dict, lines: list) -> dict:
        who = partner_key(partner) if kind == "purchase" else ""
        return {str(n): [r["concept"] for r in self.rows("SELECT concept FROM memory WHERE client=? AND kind=? AND partner=? AND line=?", client, kind, who, line_key(ln["description"]))]
                for n, ln in enumerate(lines) if line_key(ln["description"])}

    # --- duplicates (R6)
    def duplicates(self, client: str, doc_id: int, f: dict) -> tuple[str | None, str | None]:
        num, sure, maybe = canon_number(f["number"]), None, None
        for r in self.rows("SELECT id,file,number,docdate,total FROM docs WHERE client=? AND dupkey=? AND id<>? AND status NOT IN('rejected','error')",
                           client, dupkey(f), doc_id):
            label = f"document {r['id']} ({r['file']}, n° {r['number']} du {r['docdate']}, {r['total']} EUR)"
            same = [canon_number(r["number"]) == num, r["docdate"] == f["date"], r["total"] == f["total_incl"]]
            if same[0] and (same[1] or same[2]):
                sure = sure or label
            elif same[0] or (same[1] and same[2]):
                maybe = maybe or label
        return sure, maybe


def in_winbooks(store: Store, client: str, ref: str, sale: bool, f: dict) -> tuple[str | None, str | None]:
    """The same document, already booked in Winbooks by hand or by another import."""
    sure, maybe, num = None, None, canon_number(f["number"])
    cents = round(float(f["total_incl"] or 0) * 100)
    kind = {(False, False): "0", (False, True): "1", (True, False): "2", (True, True): "3"}[sale, f["doc_kind"] == "credit_note"]
    for r in store.rows("SELECT * FROM booked WHERE client=? AND ref=? AND dbktype=?", client, ref, kind):
        label = f"pièce {r['number']} du journal {r['journal']} dans Winbooks, {r['date']}, {r['cents'] / 100:.2f} EUR"
        named = len(num) >= 4 and num in canon_number(r["comment"])
        if named and r["cents"] == cents:
            sure = sure or label
        elif named and r["date"] == f["date"] or r["cents"] == cents and r["date"] == f["date"]:
            maybe = maybe or label
    return sure, maybe


def dupkey(f: dict) -> str:
    return partner_key(f["supplier"]) + "|" + str(f["doc_kind"])
