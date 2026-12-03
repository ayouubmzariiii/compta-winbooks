"""Accounts for the server mode. On one's own computer there is no login: the screen is only reachable from there."""
import hashlib
import hmac
import secrets
import time

from .pipeline import Refused
from .store import Store

DAYS = 14
_fails: dict[str, list[float]] = {}


def h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _hash(password: str, salt: bytes) -> str:
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=2**26).hex()


def users(store: Store) -> list[dict]:
    return store.rows("SELECT name,admin FROM users ORDER BY name")


def add_user(store: Store, name: str, password: str, admin=False, first=False):
    """Also sets a new password for an existing name. first: the account written in the settings of the server, whose password may be short for a start."""
    name = " ".join(str(name or "").split())[:60]
    if len(name) < 2 or name == "système":
        raise Refused("Indiquer le nom de la personne.")
    if len(str(password or "")) < 10 and not (first and password):
        raise Refused("Le mot de passe doit avoir au moins 10 caractères.")
    with store.tx() as db:
        old = store.rows("SELECT name,admin FROM users WHERE name=? COLLATE NOCASE", name)
        if old:
            name, admin = old[0]["name"], old[0]["admin"]
        db.execute("INSERT OR REPLACE INTO users VALUES(?,?,?)", (name, _hash(password, secrets.token_bytes(16)), int(admin)))
        db.execute("DELETE FROM sessions WHERE user=?", (name,))
        db.execute("DELETE FROM settings WHERE key='short' AND value=?", (name,))
        if len(password) < 10:
            db.execute("INSERT OR REPLACE INTO settings VALUES('short',?)", (name,))


def remove_user(store: Store, name: str):
    with store.tx() as db:
        db.execute("DELETE FROM users WHERE name=?", (name,))
        db.execute("DELETE FROM sessions WHERE user=?", (name,))
        if not store.rows("SELECT 1 FROM users WHERE admin=1"):
            raise Refused("Il faut garder au moins un responsable.")


def login(store: Store, name: str, password: str, ip: str) -> str:
    """A session token. Five wrong passwords block this address, and this name from this address, for five minutes."""
    t = time.time()
    for k in [k for k, v in _fails.items() if t - v[-1] > 300]:
        del _fails[k]
    if len(_fails.get(ip, [])) >= 5:
        raise Refused("Trop d'essais. Réessayer dans cinq minutes.")
    u = store.rows("SELECT * FROM users WHERE name=? COLLATE NOCASE", " ".join(str(name or "").split()))
    stored = u[0]["hash"] if u else _hash("", b"0" * 16)  # the same time for an unknown name
    if not hmac.compare_digest(_hash(str(password or "")[:200], bytes.fromhex(stored.split(":")[0])), stored) or not u:
        _fails.setdefault(ip, []).append(t)
        raise Refused("Nom ou mot de passe incorrect.")
    _fails.pop(ip, None)
    return session(store, u[0]["name"])


def session(store: Store, name: str) -> str:
    t, token = time.time(), secrets.token_urlsafe(32)
    with store.tx() as db:
        db.execute("DELETE FROM sessions WHERE expires<?", (t,))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (h(token), name, t + DAYS * 86400))
    return token


# ---------------------------------------------------------------- access given on the Winbooks computer
# A person asks on the website and gets a number. The Winbooks computer shows name and number; only there is it allowed.
# The answer goes to the browser that asked, which alone knows the secret of its request. Kept in memory: a restart only means asking again.

WAIT = 900
_asks: dict[str, dict] = {}  # fingerprint of the secret -> request
_tickets: dict[str, tuple[str, float]] = {}


def _fresh():
    for k in [k for k, a in list(_asks.items()) if time.time() - a["at"] > WAIT]:
        _asks.pop(k, None)


def ask(store: Store, name: str, password: str, ip: str) -> dict:
    _fresh()
    name = " ".join(str(name or "").split())[:60]
    if len(name) < 2 or name == "système":
        raise Refused("Indiquer votre nom.")
    if not 10 <= len(str(password or "")) <= 200:
        raise Refused("Le mot de passe doit avoir au moins 10 caractères.")
    if len(_asks) >= 50 or sum(a["ip"] == ip for a in _asks.values()) >= 20:  # a whole office has one address
        raise Refused("Trop de demandes. Réessayer dans quinze minutes.")
    secret, used = secrets.token_urlsafe(32), {a["number"] for a in _asks.values()}
    number = next(n for n in iter(lambda: f"{secrets.randbelow(10000):04d}", None) if n not in used)
    _asks[h(secret)] = {"name": name, "hash": _hash(password, secrets.token_bytes(16)), "number": number, "ip": ip, "at": time.time(), "state": "waiting"}
    return {"secret": secret, "number": number}


def answer(store: Store, secret: str) -> tuple[str, str | None]:
    """(state, session token once allowed)"""
    _fresh()
    a = _asks.get(h(str(secret or "")))
    if not a:
        return "gone", None
    if a["state"] == "waiting":
        return "waiting", None
    _asks.pop(h(secret), None)
    return a["state"], session(store, a["name"]) if a["state"] == "allowed" else None


def asked(store: Store) -> list[dict]:
    _fresh()
    known = {u["name"].lower() for u in users(store)}
    return [{"key": k, "name": a["name"], "number": a["number"], "known": a["name"].lower() in known} for k, a in list(_asks.items()) if a["state"] == "waiting"]


def decide(store: Store, key: str, allow: bool, by: str):
    _fresh()
    a = _asks.get(str(key))
    if not a or a["state"] != "waiting":
        raise Refused("Cette demande n'existe plus. La personne doit en faire une nouvelle.")
    if allow:
        with store.tx() as db:
            old = store.rows("SELECT name,admin FROM users WHERE name=? COLLATE NOCASE", a["name"])
            if old and old[0]["admin"]:
                raise Refused("Ce nom est celui d'un responsable : son mot de passe se change sur le site, dans Réglages.")
            a["name"] = old[0]["name"] if old else a["name"]
            db.execute("INSERT OR REPLACE INTO users VALUES(?,?,0)", (a["name"], a["hash"]))
            db.execute("DELETE FROM sessions WHERE user=?", (a["name"],))
            store.log(by, "accès donné sur le PC de Winbooks", None, name=a["name"], known=bool(old))
    a["state"] = "allowed" if allow else "refused"


def ticket(store: Store, name: str) -> str:
    """Opens the website from the Winbooks computer, as a person in charge. Works once, for one minute."""
    admins = [u["name"] for u in users(store) if u["admin"]]
    who_ = next((a for a in admins if a.lower() == str(name or "").lower()), admins[0] if len(admins) == 1 else None)
    if not who_:
        raise Refused("Ce PC ne sait pas au nom de qui ouvrir le site. Connectez-vous sur le site, ou reliez ce PC à nouveau.")
    for k in [k for k, v in list(_tickets.items()) if v[1] < time.time()]:
        _tickets.pop(k, None)
    t = secrets.token_urlsafe(32)
    _tickets[h(t)] = (who_, time.time() + 60)
    return t


def enter(store: Store, t: str) -> str:
    who_, until = _tickets.pop(h(str(t or "")), (None, 0))
    if until < time.time() or not any(u["name"] == who_ and u["admin"] for u in users(store)):
        raise Refused("Ce lien n'est plus valable. Rouvrez le site depuis le PC de Winbooks.")
    return session(store, who_)


def who(store: Store, token: str | None) -> dict | None:
    r = store.rows("SELECT u.name, u.admin, EXISTS(SELECT 1 FROM settings WHERE key='short' AND value=u.name) short FROM sessions s JOIN users u ON u.name=s.user WHERE s.token=? AND s.expires>?", h(token), time.time()) if token else []
    return r[0] if r else None


def logout(store: Store, token: str | None):
    with store.tx() as db:
        db.execute("DELETE FROM sessions WHERE token=?", (h(token or ""),))


def new_code(store: Store) -> str:
    """The code of the connector. Only its fingerprint is kept; a new one replaces the old one."""
    code = secrets.token_urlsafe(24)
    with store.tx() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES('agent',?)", (h(code),))
    return code


def agent_ok(store: Store, header: str | None) -> bool:
    r = store.rows("SELECT value FROM settings WHERE key='agent'")
    return bool(r) and (header or "").startswith("Bearer ") and hmac.compare_digest(h(header[7:]), r[0]["value"])
