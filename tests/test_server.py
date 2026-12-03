"""Server mode: login, rights, and the whole way Winbooks computer -> server -> Winbooks computer."""
import threading

import pytest
from fastapi.testclient import TestClient
from test_connect import folder  # noqa: F401
from test_review import ubl

from compta import agent, app, auth, pipeline, sync
from compta.store import Store

HOST = "http://localhost:8765"
ADA, BOB = {"name": "Ada", "password": "correct horse"}, {"name": "Bob", "password": "battery staple"}


def web(**headers):
    return TestClient(app.app, base_url=HOST, headers={"x-compta": "1", **headers})


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "store", Store(tmp_path / "server"))
    monkeypatch.setattr(app, "URL", HOST)
    monkeypatch.setattr(app, "remote", {"at": None, "list": []})
    monkeypatch.setattr(auth, "_fails", {})
    c = web()
    assert c.post("/api/setup", json={**ADA, "code": "wrong"}).status_code == 409
    assert c.post("/api/setup", json={**ADA, "code": app.SETUP["code"]}).status_code == 200
    return c


def test_the_login_protects_everything(server):
    out = web()
    for path in ("/api/meta", "/api/docs?client=x&status=review", "/api/docs/1/page/0", "/api/settings", "/api/zip/x/y", "/api/link/x"):
        assert out.get(path).status_code == 401, path
    for path in ("/api/export/x", "/api/upload/x", "/api/users", "/api/company/x", "/api/agent", "/api/agent/read", "/api/refresh/x"):
        assert out.post(path, json={}).status_code == 401, path
    assert out.post("/api/setup", json={**BOB, "code": app.SETUP["code"]}).status_code == 409  # only once
    assert out.get("/api/session", headers={"host": "evil.example"}).status_code == 403
    assert out.post("/api/login", json=ADA, headers={"x-compta": ""}).status_code == 403

    assert server.post("/api/users", json=BOB).status_code == 200
    bob = web()
    assert bob.post("/api/login", json=BOB).status_code == 200 and bob.get("/api/meta").status_code == 200
    cookie = bob.cookies.jar.__iter__().__next__()
    assert cookie.has_nonstandard_attr("HttpOnly")
    for path in ("/api/settings", "/api/users", "/api/connector", "/api/companies", "/api/company/x", "/api/winbooks/x"):
        assert bob.post(path, json={}).status_code == 403, path
    assert server.post("/api/users", json={"remove": "Ada"}).status_code == 409  # the last one in charge stays
    assert server.post("/api/users", json={"remove": "Bob"}).status_code == 200 and bob.get("/api/meta").status_code == 401

    for _ in range(5):
        out.post("/api/login", json={**ADA, "password": "guess"})
    assert "Trop d'essais" in out.post("/api/login", json=ADA).json()["error"]


def test_first_account_from_the_server_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "store", Store(tmp_path / "s"))
    monkeypatch.setattr(app, "URL", HOST)
    monkeypatch.setattr(app.threading.Thread, "start", lambda self: None)
    monkeypatch.setenv("COMPTA_ADMIN", "ada@example.com")
    monkeypatch.setenv("COMPTA_PASSWORD", "short")
    app.server()
    monkeypatch.setenv("COMPTA_PASSWORD", "other")
    app.server()  # a restart changes nothing
    monkeypatch.undo()
    s = Store(tmp_path / "s")
    assert auth.who(s, auth.login(s, "Ada@example.com", "short", "x")) == {"name": "ada@example.com", "admin": 1, "short": 1}
    with pytest.raises(pipeline.Refused):
        auth.add_user(s, "ada@example.com", "tiny")
    auth.add_user(s, "ada@example.com", "a longer one")
    assert not auth.who(s, auth.login(s, "ada@example.com", "a longer one", "x"))["short"]


def test_plain_http_stays_in_the_office():
    for ok in ("https://compta.exemple.be", "http://192.168.1.20:8765", "http://serveur:8765/"):
        assert agent.safe_url(ok) == ok.rstrip("/")
    for bad in ("http://compta.exemple.be", "http://93.184.216.34:8765", "ftp://x", "https://x/path", "compta.exemple.be"):
        with pytest.raises(pipeline.Refused):
            agent.safe_url(bad)


def test_winbooks_on_another_computer(server, folder, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sync, "USUAL", tmp_path / "no Winbooks on the server")
    monkeypatch.setattr(sync, "EXPORT", tmp_path / "Export")
    sync.EXPORT.mkdir()
    code = server.post("/api/connector", json={}).json()["code"]
    office = web(authorization="Bearer " + code)
    with pytest.raises(pipeline.Refused, match="code du connecteur"):
        agent.once(web(authorization="Bearer nope"))

    def during(call):
        """What the connector does every few seconds, while the screen waits."""
        stop = threading.Event()
        t = threading.Thread(target=lambda: [agent.once(office, [folder]) for _ in iter(lambda: stop.wait(0.1), True)])
        t.start()
        try:
            return call()
        finally:
            stop.set()
            t.join()

    agent.once(office, [folder])  # the company comes by itself
    cid = server.get("/api/meta").json()["clients"][0]["id"]
    assert not [c for c in server.get("/api/companies").json() if c["remote"]]
    assert server.get("/api/link/" + cid).json()["remote"] and server.get("/api/meta").json()["winbooks"][cid]["at"]
    c = server.get("/api/company/" + cid).json()
    assert c["chart"] and not c["vat_codes_checked"] and c["report"]
    bad = server.post("/api/company/" + cid, json={**c, "vat_codes_checked": True, "accounts": {"telecom": "999999"}})
    assert bad.status_code == 409 and "999999" in bad.json()["error"]
    account = next(iter(a for a in c["chart"] if a.startswith("61")))
    assert server.post("/api/company/" + cid, json={**c, "car_vat_pct": "35", "vat_codes_checked": True, "accounts": {"telecom": account}}).status_code == 200
    s = app.store
    assert s.clients()[cid]["accounts"]["telecom"] == account and s.clients()[cid]["car_vat_pct"] == 35

    i, _ = pipeline.add(s, cid, "a.xml", ubl([("Abonnement internet", "100.00", "21", "S", "")], day="2026-11-02"))
    pipeline.process(s, i, use_ai=False)
    r = pipeline.edit(s, i, "Ada", concepts={"0": "telecom"})
    d = server.get(f"/api/docs/{i}").json()
    for x in [x["key"] for x in r["checks"] if x["colour"] == "red" and x["confirmable"]]:
        pipeline.edit(s, i, "Ada", confirmed=[x])
    d = server.get(f"/api/docs/{i}").json()
    a = server.post(f"/api/docs/{i}/approve", json={"seal": d["seal"], "who": "Someone else"})
    assert a.status_code == 200, a.text
    assert s.rows("SELECT who FROM audit WHERE doc=? ORDER BY id DESC", i)[0]["who"] == "Ada"  # the session decides, not the body

    # export reads Winbooks first, through the connector, which then brings the zip to Winbooks
    out = during(lambda: server.post("/api/export/" + cid, json={})).json()
    agent.once(office, [folder])
    assert (sync.EXPORT / out["zip"]).read_bytes() == server.get(f"/api/zip/{cid}/{out['batch']}").content
    during(lambda: server.post("/api/cancel/" + cid, json={"batch": out["batch"]}))
    agent.once(office, [folder])
    assert not list(sync.EXPORT.iterdir()) and s.rows("SELECT status FROM docs WHERE id=?", i)[0]["status"] == "approved"

    # the office computer is off: no export with numbers that may be old
    monkeypatch.setattr(sync.wait, "__defaults__", (0.5,))
    assert "ne répond pas" in server.post("/api/export/" + cid, json={}).json()["error"]


def test_the_program_signs_in_and_makes_its_own_code(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "store", Store(tmp_path / "server"))
    monkeypatch.setattr(app, "URL", HOST)
    monkeypatch.setattr(app, "remote", {"at": None, "list": []})
    monkeypatch.setattr(auth, "_fails", {})

    def sign_in(who, **k):
        return agent.sign_in(HOST, who["name"], who["password"], transport=web()._transport, **k)

    with pytest.raises(pipeline.Refused, match="pas encore de compte"):
        sign_in(ADA)
    auth.add_user(app.store, **ADA, admin=True)
    auth.add_user(app.store, **BOB)
    with pytest.raises(pipeline.Refused, match="incorrect"):
        sign_in({**ADA, "password": "guess"})
    with pytest.raises(pipeline.Refused, match="responsable"):
        sign_in(BOB)
    code = sign_in(ADA)
    assert not app.store.rows("SELECT 1 FROM sessions")  # signed out again
    assert web(authorization="Bearer " + code).post("/api/agent", json={}).status_code == 200
    with pytest.raises(agent.Linked):  # a PC is at work: never replaced in silence
        sign_in(ADA)
    assert web(authorization="Bearer " + code).post("/api/agent", json={}).status_code == 200
    new = sign_in(ADA, replace=True)
    assert web(authorization="Bearer " + code).post("/api/agent", json={}).status_code == 401
    assert web(authorization="Bearer " + new).post("/api/agent", json={}).status_code == 200


@pytest.mark.parametrize("kind", [1, sync.BY_HAND])
def test_an_export_reaches_the_program_on_the_winbooks_computer(server, tmp_path, monkeypatch, kind):
    """Without Winbooks' sample: the batch is written as pipeline.export leaves it."""
    data = tmp_path / "winbooks" / "Data"
    data.mkdir(parents=True)
    monkeypatch.setattr(sync, "USUAL", data)
    monkeypatch.setattr(sync, "EXPORT", tmp_path / "winbooks" / "Export")  # does not exist yet
    monkeypatch.setattr(agent, "status", {})
    said = []
    monkeypatch.setattr(agent, "told", said.append)
    monkeypatch.setattr(sync, "companies", lambda *_: [{"folder": "x", "name": "Dupont SRL", "vat": sync.norm_vat("BE0123456749"), "stamp": "same", "busy": False}])
    s, batch = app.store, "20261203T181500-1"
    (s.data / "clients").mkdir(exist_ok=True)
    (s.data / "clients" / "dupont.json").write_text('{"id":"dupont","name":"Dupont SRL","vat":"BE0123456749"}', encoding="utf-8")
    name = f"dupont_{batch}.zip"
    (s.data / "exports" / "dupont" / batch).mkdir(parents=True)
    (s.data / "exports" / "dupont" / batch / name).write_bytes(b"PK zip")
    with s.tx() as db:
        db.execute("""INSERT INTO winbooks(client,folder,remote,seen,stamp,data) VALUES('dupont','x',?,0,'same','{"accounts":{},"last_numbers":{}}')""", (kind,))
        db.execute("INSERT INTO docs(client,sha,file,stored,status,batch,docnumber,total,created,result) VALUES('dupont','s','a.xml','a.xml','exported',?,'1','121.00','2026-12-03','{\"entry\":{\"journal\":\"ACHATS\"}}')", (batch,))
    office = web(authorization="Bearer " + server.post("/api/connector", json={}).json()["code"])

    agent.once(office)
    assert (sync.EXPORT / name).read_bytes() == b"PK zip" and app.remote["placed"] == [name] and app.brought(name, kind)
    e = agent.status["exports"][0]
    assert (e["company"], e["n"], e["state"], e["placed"], e["last"]) == ("Dupont SRL", 1, "waiting", True, True) and len(said) == 1
    (sync.EXPORT / name).unlink()
    agent.once(office)  # removed by mistake: it comes back
    assert (sync.EXPORT / name).exists()
    with s.tx() as db:
        db.execute("INSERT INTO booked(client,journal,number,cents) VALUES('dupont','ACHATS','1',12100)")
    agent.once(office)  # imported: it cannot be imported twice
    assert not (sync.EXPORT / name).exists() and agent.status["exports"][0]["state"] == "imported"

    monkeypatch.setattr(sync, "cancel", lambda store, *a: said.append(a))
    assert office.post("/api/agent/cancel", json={"client": "dupont", "batch": batch, "who": "Ada"}).status_code == 200 and said[-1] == ("dupont", batch, "Ada")
    assert office.post("/api/agent/cancel", json={"client": "other", "batch": batch, "who": "Ada"}).status_code == 409
    assert web().post("/api/agent/cancel", json={}).status_code == 401
    for path in ("received/open", "received/cancel", "update", "update/check"):  # never on a server
        assert server.post("/api/" + path, json={}).status_code == 409, path


def test_the_winbooks_computer_decides_who_gets_in(server, monkeypatch):
    monkeypatch.setattr(auth, "_asks", {})
    monkeypatch.setattr(agent, "status", {})
    monkeypatch.setattr(sync, "companies", lambda *_: [])
    said = []
    monkeypatch.setattr(agent, "told", said.append)
    bob, eve = web(), web()
    assert "pas connecté" in bob.post("/api/ask", json=BOB).json()["error"]  # nobody could allow it
    office = web(authorization="Bearer " + server.post("/api/connector", json={}).json()["code"])
    assert office.post("/api/agent", json={"companies": []}).status_code == 200
    assert "mis à jour" in bob.post("/api/ask", json=BOB).json()["error"]  # an old program cannot show it
    agent.once(office)
    assert bob.post("/api/ask", json={**BOB, "password": "short"}).status_code == 409

    mine = bob.post("/api/ask", json=BOB).json()
    agent.once(office)
    agent.once(office)
    a = agent.status["asks"][0]
    assert (a["name"], a["number"], a["known"]) == ("Bob", mine["number"], False) and len(said) == 1
    assert bob.post("/api/ask/wait", json=mine).json() == {"state": "waiting"} and bob.get("/api/meta").status_code == 401
    assert bob.post("/api/login", json=BOB).status_code == 409
    for who in (bob, eve):  # nobody allows himself
        assert who.post("/api/agent/people", json={"key": a["key"], "allow": True}).status_code == 401
        assert who.post("/api/agent/ticket", json={}).status_code == 401
    assert office.post("/api/agent/people", json={"key": a["key"], "allow": True}).status_code == 200
    assert eve.post("/api/ask/wait", json={"secret": a["key"]}).json()["state"] == "gone"  # what the computer sees does not open anything
    assert bob.post("/api/ask/wait", json=mine).json()["state"] == "allowed" and bob.get("/api/meta").status_code == 200
    assert eve.post("/api/ask/wait", json=mine).json()["state"] == "gone"  # only once
    assert bob.post("/api/users", json={}).status_code == 403  # not a person in charge
    again = web()
    assert again.post("/api/login", json=BOB).status_code == 200  # later: without the Winbooks computer

    no = eve.post("/api/ask", json={"name": "Eve", "password": "let me in please"}).json()
    office.post("/api/agent/people", json={"key": auth.asked(app.store)[0]["key"], "allow": False})
    assert eve.post("/api/ask/wait", json=no).json()["state"] == "refused" and eve.get("/api/meta").status_code == 401
    eve.post("/api/ask", json={"name": "ada", "password": "let me in please"})  # the name of the person in charge
    assert "responsable" in office.post("/api/agent/people", json={"key": auth.asked(app.store)[0]["key"], "allow": True}).json()["error"]
    assert web().post("/api/login", json=ADA).status_code == 200

    assert office.post("/api/agent/people", json={"remove": "Ada"}).status_code == 409
    assert office.post("/api/agent/people", json={"remove": "Bob"}).status_code == 200 and bob.get("/api/meta").status_code == 401

    t = office.post("/api/agent/ticket", json={"name": "Ada"}).json()
    pc = web()
    assert pc.post("/api/enter", json=t).status_code == 200 and pc.get("/api/settings").status_code == 200
    assert web().post("/api/enter", json=t).status_code == 409
    t = office.post("/api/agent/ticket", json={}).json()
    monkeypatch.setattr(auth.time, "time", lambda now=auth.time.time: now() + 61)
    assert web().post("/api/enter", json=t).status_code == 409


def test_a_copy_of_a_company_is_not_chosen_by_the_program(monkeypatch):
    monkeypatch.setattr(app, "copying", {})
    a, b, c = ({"folder": f, "name": f, "vat": v, "stamp": "1"} for f, v in (("a", "BE1"), ("copy of a", "BE1"), ("c", "BE2")))
    assert app.coming([a, b, c], set()) == ["c"]
    app.copying["c"]["error"] = "unreadable"
    assert app.coming([a, b, c], set()) == [] and app.coming([a, b, {**c, "stamp": "2"}], set()) == ["c"]
    assert app.coming([a, c], {"BE2"}) == ["a"] and "c" not in app.copying


def test_work_started_on_the_pc_goes_to_the_website(server, folder, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sync, "USUAL", tmp_path / "none")
    monkeypatch.setattr(sync, "EXPORT", tmp_path / "Export")
    monkeypatch.setattr(agent, "status", {})
    monkeypatch.setattr(app, "copying", {})
    pc = Store(tmp_path / "pc")
    cid = sync.add_company(pc, sync.draft(folder))
    p = pc.data / "clients" / f"{cid}.json"
    c = agent.json.loads(p.read_text(encoding="utf-8"))
    p.write_text(agent.json.dumps({**c, "activity": "parfums", "car_vat_pct": 35, "vat_codes_checked": True}), encoding="utf-8")
    i, _ = pipeline.add(pc, cid, "a.xml", ubl([("Abonnement internet", "100.00", "21", "S", "")], day="2026-11-02"))
    pipeline.process(pc, i, use_ai=False)
    office = web(authorization="Bearer " + server.post("/api/connector", json={}).json()["code"])
    office.post("/api/agent", json={"companies": sync.companies([folder]), "version": "1.0.4"})
    assert not app.copying and server.get("/api/meta").json()["pc"]["old"]  # an older program cannot bring the choices made there
    for _ in range(3):
        agent.once(office, [folder], pc)
    on = next(iter(app.store.clients().values()))
    assert (on["activity"], on["car_vat_pct"], on["vat_codes_checked"]) == ("parfums", 35, True)
    assert [d["file"] for d in app.store.rows("SELECT file FROM docs")] == ["a.xml"]  # once
    assert pc.rows("SELECT status FROM docs")[0]["status"] == "rejected"

    monkeypatch.setattr(app, "store", pc)  # the program on the PC itself
    monkeypatch.setattr(app, "URL", "")
    (pc.data / "agent.json").write_text('{"url":"https://x.example","code":"c"}', encoding="utf-8")
    assert "sur le site" in web().post("/api/export/" + cid, json={"who": "Ada"}).json()["error"]
    assert web().post(f"/api/docs/{i}/reopen", json={"who": "Ada"}).status_code == 409


def test_no_winbooks_on_that_computer(tmp_path, monkeypatch):
    monkeypatch.setattr(sync, "USUAL", tmp_path / "none")
    monkeypatch.setattr(sync, "EXPORT", tmp_path / "Export")
    assert sync.export_folder() is None and sync.deliver(["a_20261203T181500-1.zip"], [], None) == []
    (tmp_path / "D" / "Data" / "Dupont").mkdir(parents=True)
    (tmp_path / "D" / "Export").mkdir()
    for given in ("Data", "Data/Dupont"):
        assert sync.export_folder([tmp_path / "D" / given]) == tmp_path / "D" / "Export"


def test_winbooks_files_sent_from_the_browser(server, folder, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sync, "USUAL", tmp_path / "no Winbooks on the server")
    monkeypatch.setattr(sync, "EXPORT", tmp_path / "Export")
    sync.EXPORT.mkdir()

    def send(who, names=None):
        return who.post("/api/import", files=[("files", (f"Dupont/{p.name}", p.read_bytes())) for p in folder.iterdir() if names is None or p.name in names])

    server.post("/api/users", json=BOB)
    bob = web()
    bob.post("/api/login", json=BOB)
    assert web().post("/api/import", files=[("files", ("a/x.dbf", b""))]).status_code == 401
    assert send(bob).status_code == 409  # only the person in charge adds a company
    assert send(server, {"PARFI_PARAM.DBF"}).status_code == 409
    assert server.post("/api/import", files=[("files", ("a/../../evil.py", b""))]).status_code == 409
    cid = send(server).json()["id"]
    assert cid == "dupont" and send(bob).json()["id"] == cid  # afterwards everyone can send newer files
    w = server.get("/api/link/" + cid).json()
    assert w["by_hand"] and w["accounts"] and w["documents"]
    c = server.get("/api/company/" + cid).json()
    server.post("/api/company/" + cid, json={**c, "vat_codes_checked": True, "accounts": {"telecom": next(a for a in c["chart"] if a.startswith("61"))}})

    s = app.store
    i, _ = pipeline.add(s, cid, "a.xml", ubl([("Abonnement internet", "100.00", "21", "S", "")], day="2026-11-02"))
    pipeline.process(s, i, use_ai=False)
    r = pipeline.edit(s, i, "Ada", concepts={"0": "telecom"})
    pipeline.edit(s, i, "Ada", confirmed=[x["key"] for x in r["checks"] if x["colour"] == "red" and x["confirmable"]])
    server.post(f"/api/docs/{i}/approve", json={"seal": server.get(f"/api/docs/{i}").json()["seal"]})
    out = server.post("/api/export/" + cid, json={}).json()
    assert out["zip"] and not out["placed"] and server.get(f"/api/zip/{cid}/{out['batch']}").content[:2] == b"PK"

    # an export can only be cancelled against files sent a moment ago
    with s.tx() as db:
        db.execute("UPDATE winbooks SET seen=seen-3600")
    assert "Envoyer d'abord" in server.post("/api/cancel/" + cid, json={"batch": out["batch"]}).json()["error"]
    send(server)
    assert server.post("/api/cancel/" + cid, json={"batch": out["batch"]}).status_code == 200

    # the same company then becomes automatic, and can go back
    assert "pas été trouvée" in server.post("/api/winbooks/" + cid, json={"folder": ""}).json()["error"]
    office = web(authorization="Bearer " + server.post("/api/connector", json={}).json()["code"])
    agent.once(office, [folder])
    t = threading.Thread(target=lambda: [agent.once(office, [folder]) or threading.Event().wait(0.2) for _ in range(15)])
    t.start()
    assert not server.post("/api/winbooks/" + cid, json={"folder": ""}).json()["by_hand"]
    t.join()
    assert send(bob).status_code == 200 and server.get("/api/link/" + cid).json()["by_hand"]
