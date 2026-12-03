"""Connecting a Winbooks Classic dossier, with the entries of Winbooks' own sample file written as DBF tables."""
import csv
import io
import json
import struct
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

import pytest
from test_core import ME, SUP
from test_review import ubl

from compta import connect, package, pipeline
from compta.engine import CENTRAL, C, vat_code
from compta.store import Store
from compta.winbooks import csf_row, next_number

SAMPLE = Path("data/reference/ACT.TXT")
VAT = "CODE RATE TYPDED BASE_INV TAX_INV BASE_CN TAX_CN CODEND DATE_BEG DATE_END".split()
CODES = {r[0]: dict(zip(VAT, [*r, "19930101", "20991231"])) for r in (x.split("|") for x in """111104|21.00|0|+81|+59|-81+85|+63|
112104|21.00|0|+82|+59|-82+85|+63|
112504|21.00|2|+82|+59|-82+85|+63|112204
112204|21.00|1|+82|+82|-82+85|-82|
112304|21.00|0|+82+87|+56+59|-82-87+85||
112404|21.00|1|+82+87|+56+82|-82-87+85|+62-82|
122304|21.00|0|+82+88|+55+59|-82-88+84||
122604|21.00|2|+82+88|+55+59|-82-88+84||122404
122404|21.00|1|+82+88|+55+82|-82-88+84|+62-82|
132304|21.00|0|+82+87|+57+59|-82-87+85||
111102|5.00|0|+81|+59|-81+85|+63|
211400|21.00|0|+03|+54|+49|+64|
221000|0.00|0|+46||+48||""".splitlines())}  # lines of Winbooks' own table; 111102 and 132304 made wrong on purpose


def dbf(path, names, rows, extra=()):
    fields = [(n, "C", 40, 0) for n in names] + list(extra)
    head = 32 + 32 * len(fields) + 1
    out = struct.pack("<BBBBIHH", 3, 126, 12, 3, len(rows), head, 1 + sum(f[2] for f in fields)).ljust(29, b"\0") + b"\x03\0\0"
    for n, t, size, d in fields:
        out += n.encode().ljust(11, b"\0") + t.encode() + b"\0" * 4 + bytes([size, d]) + b"\0" * 14
    out += b"\r"
    for r in rows:
        out += (b"*" if r.get("_deleted") else b" ") + b"".join(str(r.get(f[0], "")).encode("cp1252").ljust(f[2])[:f[2]] for f in fields)
    path.write_bytes(out + b"\x1a")


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "PARFI"
    d.mkdir()
    if not SAMPLE.exists():
        pytest.skip("official Winbooks sample not downloaded")
    act = [dict(zip(connect.ACT, r)) for r in csv.reader(SAMPLE.open(encoding="cp1252"))]
    dbf(d / "PARFI_ACT.DBF", connect.ACT, act, [("WOW", "C", 1, 0), ("QUANTITY", "N", 10, 3), ("DISCDATE", "D", 8, 0), ("X", "L", 1, 0)])
    chart = {v[1]: v[0] for v in C.values()} | {a: k for k, a in CENTRAL.items()} | {r["ACCOUNTGL"]: "x" for r in act if r["ACCOUNTGL"]}
    chart.pop(C["fuel"][1])
    chart["616599"] = "Carburant véhicules"
    chart["616200"] = "Mazout chaudière"  # the usual number of the telephone, used for something else here
    chart["616201"] = "Téléphone et internet"
    dbf(d / "PARFI_ACF.DBF", ["TYPE", "NUMBER", "NAME11", "CENTRALID"],
        [{"TYPE": "3", "NUMBER": a, "NAME11": n, "CENTRALID": next((connect.CENTRALID[k] for k, x in CENTRAL.items() if x == a), "")} for a, n in chart.items()])
    third = {r["ACCOUNTRP"] for r in act if r["DOCTYPE"] == "2"}
    cards = [{"NUMBER": n, "TYPE": "2", "NAME1": n, "COUNTRY": "BE"} for n in sorted(third)]
    cards[0].update(VATNUMBER=f"{SUP[2:6]}.{SUP[6:9]}.{SUP[9:]}", BNKACCNT="539-0075470-34")
    cards += [{"NUMBER": "CLI", "TYPE": "1", "NAME1": "Café Été", "COUNTRY": "FR"}, {"NUMBER": "GONE", "TYPE": "2", "NAME1": "Gone", "_deleted": True}]
    dbf(d / "PARFI_CSF.DBF", connect.CSF, cards, [("EMAIL", "C", 60, 0)])
    months = "".join(f"01{m:02d}2026" for m in range(1, 13))
    dbf(d / "PARFI_PARAM.DBF", ["ID"], [{"ID": k, "VALUE": v} for k, v in {"Socname": "Parfi", "SocVatno": f"BE {ME[2:6]}.{ME[6:9]}.{ME[9:]}", "BOOKYEARCOUNT": "2",
        "BOOKYEAR1.LONGLABEL": "Exercice 2010", "BOOKYEAR2.LONGLABEL": "Exercice 2026", "BOOKYEAR2.PERDATE": f"01012026{months}31122026"}.items()], [("VALUE", "C", 250, 0)])
    dbf(d / "PARFI_dbk_02.dbf", ["DBKID", "DBKTYPE"], [{"DBKID": j, "DBKTYPE": t} for j, t in (("ACHATS", "0"), ("NCACHA", "1"), ("VENTES", "2"), ("NCVEN", "3"))])
    dbf(d / "PARFI_CODEVAT.DBF", VAT, CODES.values())
    for t in "ANF ANT COUNTRY CURRENCY MEMO TABLE ZIPCODE".split():  # only their columns matter
        dbf(d / f"PARFI_{t}.DBF", ["KEY"], [{"KEY": "x"}])
    return d


def test_draft_comes_from_the_dossier_and_is_locked(folder, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["x", str(folder), "parfi", "--data", str(tmp_path / "d")])
    connect.main()
    c = json.loads((tmp_path / "d/clients/parfi.json").read_text(encoding="utf-8"))
    assert c["journals"] == {"purchase": "ACHATS", "purchase_cn": "NCACHA", "sale": "VENTES", "sale_cn": "NCVEN"} and c["bookyear_start_month"] == 1
    assert {k: c["accounts"][k] for k in ("supplier", "customer", "vat_in", "vat_out", "vat_rc", "vat_ic", "vat_nonded")} == \
        {"supplier": "440000", "customer": "400000", "vat_in": "411100", "vat_out": "451100", "vat_rc": "451300", "vat_ic": "451810", "vat_nonded": "640120"}
    assert "fuel" not in c["accounts"] and "616599 Carburant" in (tmp_path / "d/clients/parfi_a_verifier.txt").read_text(encoding="utf-8")
    assert c["name"] == "Parfi" and c["vat"] == ME and c["accounts"]["telecom"] == "616201"
    assert {k for k, v in c["vat_codes"].items() if v} == set(CODES) - {"111102", "132304"} and not c["vat_codes_checked"]
    assert c["act_extra"] == ['""', "0.000", "    ", "F"] and c["csf_extra"] == ['""'] and len(csf_row({"ref": "A", "type": "2", "name": "A"}).split(",")) == len(connect.CSF)
    s = {x["ref"]: x for x in c["suppliers"]}
    assert "GONE" not in s and s["CLI"]["name"] == "Café Été" and s["CLI"]["kind"] == "sale"
    first = next(x for x in c["suppliers"] if x["vat"] == SUP)
    assert first["iban"] == "BE68539007547034" and first["kind"] == "purchase"
    with pytest.raises(SystemExit):
        connect.main()  # never overwrites

    store = Store(tmp_path / "d")
    store.seed_partners(c)
    i, _ = pipeline.add(store, "parfi", "a.xml", ubl([("Abonnement internet", "100.00", "21", "S", "")], day="2026-11-02"))
    pipeline.process(store, i, use_ai=False)
    assert store.partner("parfi", {"vat": SUP}, "purchase")["ref"] == first["ref"]
    r = pipeline.edit(store, i, "Ana", concepts={"0": "telecom"})
    assert not r["can_approve"] and any("pas encore vérifié" in x["msg"] for x in r["checks"])
    (tmp_path / "d/clients/parfi.json").write_text(json.dumps({**c, "vat_codes_checked": True}), encoding="utf-8")
    assert pipeline.reevaluate(store, i)["can_approve"]  # 112104 was found in the dossier with the right rate
    pipeline.approve(store, i, "Ana")
    out = pipeline.export(store, "parfi", "Ana")
    rows = list(csv.reader((out / "ACT.TXT").open(encoding="cp1252")))
    assert {r[3] for r in rows} == {"20260001"} and {len(r) for r in rows} == {42} and not (out / "CSF.TXT").exists()

    # the same lines in the zip for Winbooks' own menu, with the columns Winbooks does not compute there
    z = zipfile.ZipFile(next(out.glob("*.zip")))
    inner = zipfile.ZipFile(io.BytesIO(z.read("@DBK@PARFI.zip")))
    act = connect.read_dbf(Path("Act"), inner.read("Act.dbf"))[1]
    assert z.comment.endswith(b",DBKLIST=ACHATS@11 2026@20260001@20260001@11@ Make by XCeedZip")  # without the last @ Winbooks books the last journal twice
    assert [(r["ACCOUNTGL"], Decimal(r["AMOUNTEUR"])) for r in act] == [(r[6], Decimal(r[16])) for r in rows] and {r["BOOKYEAR"] for r in act} == {"2"}
    assert [(r["OPCODE"], Decimal(r["VATTAX"])) for r in act] == [("", 21), ("", 0), ("FIXED", 0)]
    assert b"BOOKYEAR=2" in inner.read("PARAM.INI") and [r["DBKID"] for r in connect.read_dbf(Path("Dbk"), inner.read("DBK.DBF"))[1]] == ["ACHATS"]
    tpl = tmp_path / "d/clients/parfi_winbooks.zip"
    text = (out / "ACT.TXT").read_bytes().decode("cp1252")
    with pytest.raises(ValueError, match="2027.*--zip"):  # book year unknown when the template was made
        package.package(tpl, "2027", text, "", "x")
    with pytest.raises(ValueError, match="bookyear_start_month"):
        package.package(tpl, "2026", text.replace('"11",20261102', '"05",20261102'), "", "x")
    monkeypatch.setattr(package, "NO_ACCENTS", False)
    package.package(tpl, "2026", text.replace(rows[0][13], "CAFÉ’S BAR"), "", "x")  # its cp1252 bytes are also valid UTF-8
    with pytest.raises(ValueError, match="journal"):
        package.package(tpl, "2026", text.replace("ACHATS", "AUTRE"), "", "x")
    monkeypatch.setattr(sys, "argv", ["x", str(folder), "parfi", "--data", str(tmp_path / "d"), "--zip"])
    tpl.unlink()
    connect.main()
    assert tpl.exists()


def test_numbers_continue_the_way_winbooks_shows_them():
    c = {"last_numbers": {"ACHATS/2026": "20260412", "VENTES/2026": 12, "OD/2026": "00087"}}
    assert next_number(c, "ACHATS", "2026", None) == (20260413, "20260413")
    assert next_number(c, "ACHATS", "2026", 20260500) == (20260501, "20260501")
    assert next_number(c, "ACHATS", "2027", None) == (20270001, "20270001")
    assert next_number(c, "VENTES", "2026", None) == (13, "26000013")
    assert next_number(c, "OD", "2026", None) == (88, "00088")
    assert next_number({"last_numbers": {"NC/2026": "9"}}, "NC", "2026", None) == (10, "10")
    with pytest.raises(ValueError):
        next_number(c, "OD", "2027", None)
    with pytest.raises(ValueError):
        next_number({"last_numbers": {"A/2026": "26999"}}, "A", "2026", None)


def test_a_new_card_never_takes_the_reference_of_an_existing_one(tmp_path):
    s = Store(tmp_path)
    s.learn("t", {"name": "Autre", "ref": SUP[2:]}, "purchase", [], True)
    assert s.learn("t", {"vat": SUP, "name": "Zorba"}, "purchase", [])["ref"] != SUP[2:]


def test_damaged_table_is_refused(folder):
    p = folder / "PARFI_CSF.DBF"
    p.write_bytes(p.read_bytes()[:-300])
    with pytest.raises(SystemExit, match="incomplet"):
        connect.connect(folder, "x")


@pytest.mark.skipif(not Path("data/reference/parfilux").exists(), reason="copy of the Winbooks demo company")
def test_every_code_fills_the_same_boxes_as_winbooks():
    codes = {r["CODE"]: r for r in connect.read_dbf(connect.find(Path("data/reference/parfilux"), "CODEVAT"))[1]}
    bad, n = [], 0
    for use, side, t, nature, rate, d, hb in connect.uses():
        c = vat_code({"data_class": "synthetic"}, side, t, nature, rate, d, hb)[1]
        if "/" not in c:
            n += 1
            bad += [(c, use, rate, x)] if (x := connect.wrong(codes, c, side, t, nature, rate, d)) else []
    assert not bad and n > 130


def test_the_program_follows_winbooks(folder, tmp_path):
    from compta import sync
    data = tmp_path / "d"
    (data / "clients").mkdir(parents=True)
    c, _ = connect.connect(folder, "parfi")
    c = {**c, "vat_codes_checked": True, "suppliers": [], "last_numbers": {}}
    (data / "clients/parfi.json").write_text(json.dumps(c), encoding="utf-8")
    s = Store(data)

    def xml(n, net):
        return ubl([("Abonnement internet", net, "21", "S", "")], day="2026-11-02").replace(b">F-1<", f">{n}<".encode())

    def book(journal, number, ref, cents, comment, day="20261102"):
        rows = connect.read_dbf(folder / "PARFI_ACT.DBF")[1]
        rows.append({"DOCTYPE": "2", "DBKCODE": journal, "DBKTYPE": "0", "DOCNUMBER": number, "DOCORDER": "001", "ACCOUNTGL": "440000", "ACCOUNTRP": ref, "DATE": day, "DATEDOC": day,
                     "AMOUNTEUR": f"{-cents / 100:.3f}", "COMMENT": comment})
        dbf(folder / "PARFI_ACT.DBF", connect.ACT, rows, [("WOW", "C", 1, 0), ("QUANTITY", "N", 10, 3), ("DISCDATE", "D", 8, 0), ("X", "L", 1, 0)])

    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    assert sync.refresh(s, "parfi", str(folder)) and not sync.refresh(s, "parfi")  # nothing changed: nothing read
    assert before == {p.name: p.read_bytes() for p in folder.iterdir()}
    ref = s.partner("parfi", {"vat": SUP}, "purchase")["ref"]

    # an account that Winbooks does not have blocks; once created there, it is accepted
    i, _ = pipeline.add(s, "parfi", "a.xml", xml("INV-501", "100.00"))
    pipeline.process(s, i, use_ai=False)
    assert pipeline.edit(s, i, "Ana", concepts={"0": "telecom"})["can_approve"]
    acf = connect.read_dbf(folder / "PARFI_ACF.DBF")[1]
    dbf(folder / "PARFI_ACF.DBF", ["TYPE", "NUMBER", "NAME11", "CENTRALID"], [r for r in acf if r["NUMBER"] != "616201"])
    sync.refresh(s, "parfi")
    r = json.loads(s.rows("SELECT result FROM docs WHERE id=?", i)[0]["result"])
    assert not r["can_approve"] and any("616201" in x["msg"] and "Winbooks" in x["msg"] for x in r["checks"])
    dbf(folder / "PARFI_ACF.DBF", ["TYPE", "NUMBER", "NAME11", "CENTRALID"], acf)

    # numbers typed by hand in Winbooks are followed, and a document typed there is seen as a duplicate
    book("ACHATS", "20260007", ref, 24200, "FA INV-502")
    sync.refresh(s, "parfi")
    j, _ = pipeline.add(s, "parfi", "b.xml", xml("INV-502", "200.00"))
    pipeline.process(s, j, use_ai=False)
    assert any(x["id"] == "DUPLICATE" and "20260007" in x["msg"] for x in json.loads(s.rows("SELECT result FROM docs WHERE id=?", j)[0]["result"])["checks"])
    pipeline.approve(s, i, "Ana")
    out = pipeline.export(s, "parfi", "Ana")
    assert s.rows("SELECT docnumber FROM docs WHERE id=?", i)[0]["docnumber"] == "20260008"

    # an export that never arrived can be taken back, one that arrived cannot
    assert not sync.exports(s, "parfi")[0]["arrived"]
    sync.cancel(s, "parfi", out.name, "Ana")
    assert not out.exists() and s.rows("SELECT status,docnumber FROM docs WHERE id=?", i)[0] == {"status": "approved", "docnumber": None}
    out = pipeline.export(s, "parfi", "Ana")
    assert s.rows("SELECT docnumber FROM docs WHERE id=?", i)[0]["docnumber"] == "20260008"
    book("ACHATS", "20260008", ref, 12100, "INV-501 Zorba")
    with pytest.raises(pipeline.Refused, match="déjà dans Winbooks"):
        sync.cancel(s, "parfi", out.name, "Ana")
    assert sync.exports(s, "parfi")[0]["arrived"] == 1

    # another company's folder is refused, and the last good reading stays
    (data / "clients/other.json").write_text(json.dumps({**c, "id": "other", "vat": SUP}), encoding="utf-8")
    with pytest.raises(pipeline.Refused, match="numéro de TVA"):
        sync.refresh(s, "other", str(folder))
    (folder / "PARFI_ACT.DBF").write_bytes(b"x")
    with pytest.raises(pipeline.Refused):
        sync.refresh(s, "parfi")
    assert sync.state(s, "parfi")["error"] and s.clients()["parfi"]["chart"]
    assert s.audit_intact()
