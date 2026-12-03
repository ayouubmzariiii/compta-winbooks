"""One website, several organizations. Each has its own folder, database, people and connector; nothing is shared between them.

<data>/                    the first organization (a server from before this file, or a program on one's own computer)
<data>/orgs/<id>/          the others. org.json {name, slug}: what people see, the id never changes
"""
import json
import re
import secrets
import threading
import time
import unicodedata
from contextvars import ContextVar
from pathlib import Path

from .pipeline import Refused
from .store import Store

current: ContextVar = ContextVar("org", default=None)  # set for each request and each turn of the background work
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?")
RESERVED = {"api", "logo", "admin", "login", "www", "static", "assets"}
MAX, PER_DAY = 200, 3
_lock = threading.RLock()


class Org:
    def __init__(self, oid: str, data: Path):
        self.id, self.store = oid, Store(data)
        self.remote = {"at": None, "list": []}  # what the connector sees on the Winbooks computer, and "placed": the exports it put in Winbooks' folder
        self.drafts: dict[str, str | None] = {}  # folder asked from it -> None while waiting, then the client id or "!reason"
        self.copying: dict[str, dict] = {}  # companies of the linked computer that come to the site by themselves: folder -> {stamp, error}
        p = data / "org.json"
        self.info = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"name": "", "slug": ""}

    def save(self, name: str, slug: str):
        info = {**self.info, "name": name, "slug": slug}
        p = self.store.data / "org.json"
        p.with_suffix(".tmp").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        p.with_suffix(".tmp").replace(p)
        self.info = info


class Orgs:
    def __init__(self, root: Path):
        self.root, self.main, self.made = Path(root), Org("main", Path(root)), {}
        self.all = {"main": self.main}
        for p in sorted((self.root / "orgs").glob("*/org.json")):
            self.all[p.parent.name] = Org(p.parent.name, p.parent)

    def by_slug(self, slug: str) -> Org | None:
        return next((o for o in list(self.all.values()) if slug and o.info["slug"] == slug), None)

    def _named(self, name: str, mine: Org | None = None) -> tuple[str, str]:
        name = " ".join(str(name or "").split())[:60]
        base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()).strip("-")[:34].strip("-")
        if len(name) < 2 or not base:
            raise Refused("Indiquer le nom de l'organisation.")
        slug, n = base, 1
        while slug in RESERVED or (self.by_slug(slug) or mine) is not mine:
            n += 1
            slug = f"{base}-{n}"
        return name, slug

    def create(self, name: str, ip: str) -> Org:
        with _lock:
            t = time.time()
            self.made = {k: v for k, v in ((k, [x for x in v if t - x < 86400]) for k, v in self.made.items()) if v}
            if len(self.made.get(ip, [])) >= PER_DAY or len(self.all) > MAX:
                raise Refused("Trop d'organisations créées. Réessayer demain, ou utiliser une organisation existante.")
            name, slug = self._named(name)
            oid = secrets.token_hex(8)
            o = Org(oid, self.root / "orgs" / oid)
            o.save(name, slug)
            self.all[oid] = o
            self.made.setdefault(ip, []).append(t)
            return o

    def rename(self, o: Org, name: str):
        with _lock:
            o.save(*self._named(name, o))


class Current:
    """store, remote... of the organization of this request. Without one it fails: never the data of somebody else."""

    def __init__(self, get):
        object.__setattr__(self, "_get", get)

    def __getattr__(self, k):
        return getattr(self._get(), k)

    def __getitem__(self, k):
        return self._get()[k]

    def __setitem__(self, k, v):
        self._get()[k] = v

    def __contains__(self, k):
        return k in self._get()

    def __iter__(self):
        return iter(self._get())

    def __len__(self):
        return len(self._get())

    def __bool__(self):
        x = self._get()
        return bool(len(x)) if hasattr(x, "__len__") else True
