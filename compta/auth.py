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


def remove_user(store: Store, name: str, all_=False):
    """all_: the Winbooks computer may also remove the last person in charge, because it can always add one."""
    with store.tx() as db:
        db.execute("DELETE FROM users WHERE name=?", (name,))
        db.execute("DELETE FROM sessions WHERE user=?", (name,))
        if not all_ and not store.rows("SELECT 1 FROM users WHERE admin=1"):
            raise Refused("Il faut garder au moins un responsable.")


def verify(store: Store, name: str, password: str) -> str | None:
    u = store.rows("SELECT * FROM users WHERE name=? COLLATE NOCASE", " ".join(str(name or "").split()))
    stored = u[0]["hash"] if u else _hash("", b"0" * 16)  # the same time for an unknown name
    ok = hmac.compare_digest(_hash(str(password or "")[:200], bytes.fromhex(stored.split(":")[0])), stored)
    return u[0]["name"] if u and ok else None


def sign_in(stores: list, name: str, password: str, ip: str) -> tuple[int, str]:
    """(which organization, name). The same name may exist in several: the password tells which one.
    Five wrong passwords block this name from this address, twenty block the address, for five minutes."""
    t, who_ = time.time(), (ip, " ".join(str(name or "").split()).lower())
    for k in [k for k, v in list(_fails.items()) if t - v[-1] > 300]:
        _fails.pop(k, None)
    if len(_fails.get(ip, [])) >= 20 or len(_fails.get(who_, [])) >= 5:
        raise Refused("Trop d'essais. Réessayer dans cinq minutes.")
    here = [i for i, s in enumerate(stores) if s.rows("SELECT 1 FROM users WHERE name=? COLLATE NOCASE", " ".join(str(name or "").split()))][:8]
    good = [(i, n) for i in here or [0] if (n := verify(stores[i], name, password))]
    if not good:
        for k in (ip, who_):
            _fails.setdefault(k, []).append(t)
        raise Refused("Nom ou mot de passe incorrect.")
    if len(good) > 1:
        raise Refused("Vous avez un accès dans plusieurs organisations. Ouvrez l'adresse de celle que vous voulez.")
    _fails.pop(who_, None)
    return good[0]


def login(store: Store, name: str, password: str, ip: str) -> str:
    return session(store, sign_in([store], name, password, ip)[1])


def session(store: Store, name: str) -> str:
    t, token = time.time(), secrets.token_urlsafe(32)
    with store.tx() as db:
        db.execute("DELETE FROM sessions WHERE expires<?", (t,))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (h(token), name, t + DAYS * 86400))
    return token


_tickets: dict[str, tuple[str, float]] = {}


def ticket(store: Store, org: str) -> str | None:
    """Opens the website from the Winbooks computer, as the person in charge. Works once, for one minute, in this organization only."""
    admins = [u["name"] for u in users(store) if u["admin"]]
    if len(admins) != 1:
        return None  # nobody, or the history would show the wrong person: the login page opens instead
    for k in [k for k, v in list(_tickets.items()) if v[1] < time.time()]:
        _tickets.pop(k, None)
    t = f"{org}.{secrets.token_urlsafe(32)}"
    _tickets[h(t)] = (admins[0], time.time() + 60)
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
