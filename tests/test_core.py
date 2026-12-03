"""Law examples, Winbooks format and safety rules. Run: python -m pytest tests -q"""
import csv
import json
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from compta import llm, pipeline
from compta.engine import evaluate
from compta.ids import be_vat_ok, iban_ok, money, norm_vat, ogm_ok
from compta.read import GEMMA, GEMMA_S, ReadError, merge, parse_ubl, readers_for
from compta.store import Store
from compta.winbooks import check_act

ME, SUP = "BE0199999845", "BE0199999944"
CLIENT = {"id": "t", "name": "Test Client", "vat": ME, "data_class": "synthetic", "regime": "normal", "car_vat_pct": 50, "today": "2026-12-02", "closed_until": None}
KNOWN = lambda *c: {"ibans": [], "concepts": list(c), "name": "x"}  # noqa: E731


def doc(base="1000.00", rate="21", vat="210.00", kind="invoice", sup=SUP, cus=ME, desc="Service", mentions=(), date="2026-11-02", cats=(), unit=None):
    total = f"{Decimal(base) + Decimal(vat):.2f}"
    return {"doc_kind": kind, "number": "F-1", "date": date, "due_date": None, "currency": "EUR", "supplier": {"name": "Zorba", "vat": sup, "country": sup[:2], "iban": None},
            "customer": {"name": "C", "vat": cus, "country": cus[:2]}, "payment_ref": None, "ref_invoice": "F-0",
            "lines": [{"description": desc, "quantity": "1", "unit_price": unit or base, "net": base, "vat_rate": rate}],
            "vat_lines": [{"rate": rate, "base": base, "vat": vat, "categories": list(cats)}], "total_excl": base, "total_vat": vat, "total_incl": total, "mentions": list(mentions)}


def run(f, concept=None, client=CLIENT, **ctx):
    return evaluate(client, f, {"format": "ubl", "partner": KNOWN(*([concept] if concept else [])), **ctx})


def g(s):
    return dict(x.split("=") for x in s.split(";"))


LAW = [  # docs/research/vat.md sections 3 and 13
    ("P82", doc(), "telecom", "82=1000.00;59=210.00"),
    ("P81", doc(), "goods_resale", "81=1000.00;59=210.00"),
    ("P83", doc(), "asset_machine", "83=1000.00;59=210.00"),
    ("PCAR50", doc(), "repair_car", "82=1105.00;59=105.00"),
    ("PREST", doc("100.00", "12", "12.00"), "restaurant", "82=112.00"),
    ("PHOT", doc("100.00", "12", "12.00"), "hotel", "82=112.00"),
    ("PREC", doc(), "reception", "82=1210.00"),
    ("PGIFT", doc(unit="60.00"), "gift", "82=1210.00"),
    ("PEX", doc(rate="0", vat="0.00", mentions=["Exempté de TVA, art. 44 du Code"]), "insurance", "82=1000.00"),
    ("PFR", doc(rate="0", vat="0.00", mentions=["Régime particulier de la franchise de taxe"]), "telecom", "82=1000.00"),
    ("PCO", doc(rate="0", vat="0.00", mentions=["Autoliquidation"]), "repair_building", "82=1000.00;87=1000.00;56=210.00;59=210.00"),
    ("PEUG", doc(rate="0", vat="0.00", sup="DE123456789"), "goods_resale", "81=1000.00;86=1000.00;55=210.00;59=210.00"),
    ("PEUS", doc(rate="0", vat="0.00", sup="IE1234567A"), "it_services", "82=1000.00;88=1000.00;55=210.00;59=210.00"),
    ("PNEU", doc(rate="0", vat="0.00", sup="US"), "it_services", "82=1000.00;87=1000.00;56=210.00;59=210.00"),
    ("CP-D", doc(kind="credit_note"), "goods_resale", "81=-1000.00;85=1000.00;63=210.00"),
    ("CP-50", doc(kind="credit_note"), "repair_car", "82=-1105.00;85=1000.00;63=105.00"),
    ("CP-0", doc("100.00", "12", "12.00", kind="credit_note"), "restaurant", "82=-112.00;85=100.00"),
    ("CP-86", doc(rate="0", vat="0.00", sup="DE123456789", kind="credit_note"), "goods_resale", "81=-1000.00;86=-1000.00;84=1000.00;62=210.00;61=210.00"),
    ("CP-88", doc(rate="0", vat="0.00", sup="IE1234567A", kind="credit_note"), "it_services", "82=-1000.00;88=-1000.00;84=1000.00;62=210.00;61=210.00"),
    ("CP-87", doc(rate="0", vat="0.00", mentions=["Btw verlegd"], kind="credit_note"), "repair_building", "82=-1000.00;87=-1000.00;85=1000.00;62=210.00;61=210.00"),
    ("S21", doc(sup=ME, cus=SUP), None, "03=1000.00;54=210.00"),
    ("S06", doc(rate="6", vat="60.00", sup=ME, cus=SUP), None, "01=1000.00;54=60.00"),
    ("SCO", doc(rate="0", vat="0.00", sup=ME, cus=SUP, mentions=["Autoliquidation"]), None, "45=1000.00"),
    ("SEUG", doc(rate="0", vat="0.00", sup=ME, cus="DE123456789", cats=["K"]), None, "46=1000.00"),
    ("SEUS", doc(rate="0", vat="0.00", sup=ME, cus="DE123456789", cats=["AE"]), None, "44=1000.00"),
    ("SEXP", doc(rate="0", vat="0.00", sup=ME, cus="US"), None, "47=1000.00"),
    ("CS-T", doc(sup=ME, cus=SUP, kind="credit_note"), None, "49=1000.00;64=210.00"),
    ("CS-E", doc(rate="0", vat="0.00", sup=ME, cus="DE123456789", cats=["K"], kind="credit_note"), None, "48=1000.00"),
]


@pytest.mark.parametrize("code,f,concept,expected", LAW, ids=[x[0] for x in LAW])
def test_law(code, f, concept, expected):
    for side in ("supplier", "customer"):
        if f[side]["vat"] == "US":
            f[side]["vat"] = None
    r = run(f, concept)
    assert r["situation"] == code, r["checks"]
    assert r["grids"] == g(expected)
    assert sum(Decimal(x["amount"]) for x in r["entry"]["lines"]) == 0


def test_notice_return_example():
    """Section 3.5: full return, 71 = 945.00"""
    t = {}
    docs = [(doc("10000.00", vat="2100.00", sup=ME, cus=SUP), None), (doc("5000.00", "0", "0.00", sup=ME, cus=SUP, mentions=["Autoliquidation"]), None),
            (doc(sup=ME, cus=SUP, kind="credit_note"), None), (doc("4000.00", vat="840.00"), "goods_resale"),
            (doc(rate="0", vat="0.00", mentions=["Autoliquidation"]), "repair_building"), (doc(), "fuel")]
    for f, c in docs:
        for k, v in run(f, c)["grids"].items():
            t[k] = t.get(k, 0) + Decimal(v)
    assert {k: str(v) for k, v in t.items()} == g("03=10000.00;45=5000.00;49=1000.00;81=4000.00;82=2105.00;87=1000.00;54=2100.00;56=210.00;59=1155.00;64=210.00")


def test_green_is_possible_and_never_free():
    assert run(doc(desc="Abonnement internet"), "telecom")["colour"] == "orange"  # known supplier, but this line was never validated
    seen = {"memory": {"0": ["telecom"]}}
    r = run(doc(desc="Abonnement internet"), "telecom", **seen)
    assert (r["colour"], r["score"], r["can_approve"]) == ("green", 100, True)
    for change, check in [({"number": None}, "FIELD_MISSING"), ({"total_incl": "1210.01"}, "TOTALS_MISMATCH"), ({"currency": "USD"}, "CURRENCY"),
                          ({"doc_kind": "other"}, "NOT_INVOICE"), ({"date": "2027-01-01"}, "FUTURE_DATE"), ({"date": "2022-05-01"}, "VAT_LATE")]:
        r = run({**doc(desc="Abonnement internet"), **change}, "telecom")
        assert check in [c["id"] for c in r["checks"]] and r["colour"] == "red" and not r["can_approve"]


def test_wrong_recipient_and_iban_fraud():
    assert run(doc(cus="BE0403170701"))["checks"][0]["id"] == "WRONG_RECIPIENT"
    f = doc()
    f["supplier"]["iban"] = "BE68539007547034"
    r = evaluate(CLIENT, f, {"format": "ubl", "partner": {"ibans": ["BE41679200364210"], "concepts": ["telecom"], "name": "x"}})
    assert "IBAN_CHANGED" in [c["id"] for c in r["checks"]] and not r["can_approve"]


def test_car_without_configured_rate_is_blocked():
    r = run(doc(), "fuel", client={**CLIENT, "car_vat_pct": None})
    assert "CAR_RATE_MISSING" in [c["id"] for c in r["checks"]] and not r["can_approve"]


def test_real_client_never_gets_invented_accounts_or_codes():
    real = {**CLIENT, "data_class": "real"}
    r = run(doc(desc="Abonnement internet"), "telecom", client=real)
    assert not r["can_approve"] and "ACCOUNT_MISSING" in [c["id"] for c in r["checks"]]
    real.update(vat_codes_checked=True, accounts={"telecom": "616200", "supplier": "440000", "vat_in": "411000"})
    assert run(doc(desc="Abonnement internet"), "telecom", client=real)["can_approve"]


def test_confidentiality_gate():
    assert readers_for({"vat": ME}) == [] == readers_for({"data_class": "real", "ai_consent": {"date": "2026-01-01"}})
    ok = readers_for({"data_class": "real", "ai_consent": {"date": "2026-01-01", "signed_by": "A", "provider": "google-gemma-free"}})
    assert ok == [GEMMA, GEMMA_S] and not any("nvidia" in m for m in ok)


def test_only_free_models(monkeypatch):
    with pytest.raises(llm.LLMError, match="REFUSED"):
        llm.assert_free("openai/gpt-5")

    class R:
        def raise_for_status(self): pass
        def json(self): return {"data": [{"id": "x/y:free", "pricing": {"prompt": "0", "completion": "0", "image": "0.001"}}]}
    monkeypatch.setattr(llm.httpx, "get", lambda *a, **k: R())
    with pytest.raises(llm.LLMError, match="no longer free"):
        llm.assert_free("x/y:free")


def test_identifiers_and_money():
    assert money("1.234,56") == money("1,234.56") == money("€ 1 234,56") == Decimal("1234.56")
    assert money("1.234") is None and money("12,345,678") == Decimal(12345678) and money("-5,00") == Decimal("-5.00")
    assert be_vat_ok(ME) and not be_vat_ok("BE0431150351") and norm_vat("TVA BE 403.170.701") == "BE0403170701"
    assert iban_ok("BE68 5390 0754 7034") and not iban_ok("BE68 5390 0754 7035") and ogm_ok("+++010/8068/17183+++")


def test_readers_disagreement_is_never_silent():
    a, b = doc(), doc("1100.00", vat="231.00")
    f, issues = merge({**a, "mentions": []}, {**b, "mentions": []}, "total 1.210,00 et 1.331,00 1000,00 210,00 1100,00 231,00", True)
    assert any(i["id"] in ("READERS_DISAGREE", "NOT_PROVEN") and i["field"] == "amounts" for i in issues)


def test_xml_attacks_refused():
    with pytest.raises(ReadError):
        parse_ubl(b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x SYSTEM "file:///c:/windows/win.ini">]><a>&x;</a>')


ACT = Path("data/reference/ACT.TXT")
needs_act = pytest.mark.skipif(not ACT.exists(), reason="official sample not downloaded")


@needs_act
def test_final_check_accepts_the_official_winbooks_invoices():
    """Cash-discount and VAT-only documents use features we never produce; every other official invoice must pass."""
    text = chr(10).join(r for r in ACT.read_text(encoding="cp1252").splitlines() if r.split(",")[2] in ('"0"', '"1"', '"2"', '"3"'))
    assert check_act(text) == []


@needs_act
@pytest.mark.parametrize("journal,number,f,concept", [
    ("ACHATS", "20100001", doc("8000.00", vat="1680.00"), "goods_resale"),
    ("ACHATS", "20100008", doc("6500.00", "0", "0.00", sup="ESB12345678"), "goods_resale"),
    ("ACHATS", "20100017", doc("233.88", vat="49.12"), "repair_car"),
    ("ACHATS", "20100020", doc("25000.00", vat="5250.00"), "asset_vehicle"),
    ("ACHATS", "20100023", doc("1515.15", "0", "0.00", mentions=["Exonéré art. 44"]), "insurance"),
    ("ACHATS", "20100028", doc("425.06", "0", "0.00", mentions=["Autoliquidation"]), "repair_building"),
    ("VENTES", "20100001", doc(sup=ME, cus=SUP), None),
    ("VENTES", "20100017", doc("1400.00", "0", "0.00", sup=ME, cus=SUP, mentions=["Cocontractant"]), None),
    ("NCVEN", "1", doc("2200.00", vat="462.00", sup=ME, cus=SUP, kind="credit_note"), None),
])
def test_same_lines_as_winbooks_itself(journal, number, f, concept):
    rows = [r for r in csv.reader(ACT.open(encoding="cp1252")) if r[1] == journal and r[3] == number]
    theirs = sorted((r[0], r[4], Decimal(r[16]), Decimal(r[17]), r[18], r[23]) for r in rows)
    r = run(f, concept, situation="EUG/6" if number == "20100008" else None)
    ours = sorted((x["type"], x["order"], Decimal(x["amount"]), Decimal(x["vatbase"]), x["vatcode"], x["vatimput"]) for x in r["entry"]["lines"])
    assert ours == theirs


def test_full_circuit(tmp_path):
    (tmp_path / "clients").mkdir()
    (tmp_path / "clients/t.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    s = Store(tmp_path)
    xml = Path(__file__).with_name("sample_ubl.xml").read_bytes()
    i, new = pipeline.add(s, "t", "a.xml", xml)
    assert new and pipeline.add(s, "t", "b.xml", xml) == (i, False)
    pipeline.process(s, i, use_ai=False)
    with pytest.raises(pipeline.Refused):
        pipeline.approve(s, i, "")
    pipeline.edit(s, i, "Ana", concepts={"0": "office_supplies", "1": "documentation"})
    pipeline.approve(s, i, "Ana")
    out = pipeline.export(s, "t", "Ana")
    act = (out / "ACT.TXT").read_bytes().decode("cp1252")
    assert check_act(act) == [] and act.count("\r\n") == 5 and '"26000001"' in act and (out / "CSF.TXT").exists()
    with pytest.raises(pipeline.Refused):
        pipeline.export(s, "t", "Ana")  # nothing is exported twice
    with pytest.raises(pipeline.Refused):
        pipeline.edit(s, i, "Ana", fields={"number": "X"})
    j, _ = pipeline.add(s, "t", "c.xml", xml + b"<!-- other bytes, same invoice -->")
    pipeline.process(s, j, use_ai=False)
    with pytest.raises(pipeline.Refused, match="Déjà"):
        pipeline.approve(s, j, "Ana")
    assert s.audit_intact()
    with pytest.raises(sqlite3.DatabaseError):
        s.db.execute("DELETE FROM audit")


def test_a_client_with_its_own_accounts_never_gets_a_default_one():
    from compta.engine import account
    assert account({"data_class": "synthetic"}, "documentation") == "612100"
    assert account({"data_class": "synthetic", "accounts": {"fuel": "615002"}}, "documentation") is None  # Winbooks: "compte manquant"
