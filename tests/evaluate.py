"""Measure the whole pipeline against an answer key made by tests/testgen.py.

python -m tests.evaluate DIR [--no-ai] [--workers 3] [--show 20]

Documents are processed in order, as in an office. After each one, the "human" validates the right account, so the
partner is known next time. Reported, from worst to least:
  silent     green, yet something is wrong or it should not be booked at all          target 0
  unflagged  any colour, something is wrong and no check points at that kind of error  target 0
  missed     a trap whose expected check was not raised
"""
import argparse
import json
import shutil
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from compta import pipeline
from compta.engine import canon_number
from compta.read import read_document
from compta.store import Store

CRIT = ["doc_kind", "number", "date", "currency", "supplier.vat", "customer.vat", "supplier.iban", "amounts"]
READ_CHECKS = {"READERS_DISAGREE", "NOT_PROVEN", "FIELD_MISSING", "SINGLE_READER", "LOCAL_ONLY", "LINES_MISMATCH", "TOTALS_MISMATCH", "VAT_MISMATCH",
               "VAT_NUMBER_INVALID", "IBAN_INVALID", "WRONG_RECIPIENT", "NOT_INVOICE"}
BOOK_CHECKS = {"ACCOUNT_UNSURE", "ACCOUNT_MISSING", "SITUATION_UNKNOWN", "RATE_UNUSUAL", "LINES_MISMATCH"}


def pick(f, k):
    if k == "amounts":
        z = lambda v: f"{Decimal(v or 0):.2f}"  # noqa: E731
        return (tuple(sorted((v["rate"], z(v["base"]), z(v["vat"])) for v in f["vat_lines"] if Decimal(v["base"]) or Decimal(v["vat"]))), z(f["total_excl"]), z(f["total_vat"]), z(f["total_incl"]))
    v = f
    for p in k.split("."):
        v = v.get(p)
    return canon_number(v) if k == "number" else v


def agg(postings):
    o = defaultdict(lambda: [Decimal(0)] * 3)
    for p in postings:
        o[(p["concept"], p["rate"])] = [a + Decimal(p[k]) for a, k in zip(o[(p["concept"], p["rate"])], ("base", "vat", "deductible_vat"))]
    return {k: v for k, v in o.items() if any(v)}


def evaluate_dir(folder: Path, use_ai=True, workers=3, show=20) -> dict:
    truth = [json.loads(x) for x in (folder / "truth.jsonl").read_text(encoding="utf-8").splitlines()]
    tmp = Path(tempfile.mkdtemp(prefix="compta-eval-"))
    shutil.copytree(folder / "clients", tmp / "clients")
    s, t0 = Store(tmp), time.time()
    clients = s.clients()
    s.clients = lambda: clients
    for c in clients.values():
        s.seed_partners(c)

    def path(t):
        return folder / t["file"] if (folder / t["file"]).exists() else folder / "docs" / t["file"]

    def warm(t):
        try:
            return read_document(path(t), clients[t["client"]], use_ai)["readers"]
        except Exception as e:
            return [f"error {type(e).__name__}"]
    models = Counter()
    if use_ai:  # slow model calls in parallel, filling the cache; the real processing below stays in order
        todo = [t for t in truth if t["format"] != "ubl"]
        with ThreadPoolExecutor(workers) as pool:
            for n, r in enumerate(pool.map(warm, todo), 1):
                models["+".join(x.split("/")[-1] for x in r)] += 1
                if n % 10 == 0:
                    print(f"  lu {n}/{len(todo)}  {time.time() - t0:.0f}s", flush=True)
    stat, field_ok, field_n, by, problems = Counter(), Counter(), Counter(), defaultdict(Counter), []
    for t in truth:
        doc_id, new = pipeline.add(s, t["client"], Path(t["file"]).name, path(t).read_bytes())
        if not new:  # same bytes again: refused at the door, which is the right answer for a duplicate
            stat["n"] += 1
            stat["trap_ok" if t["trap"] else "silent"] += 1
            stat["trap"] += bool(t["trap"])
            continue
        pipeline.process(s, doc_id, use_ai)
        d = s.rows("SELECT * FROM docs WHERE id=?", doc_id)[0]
        res, ids = json.loads(d["result"]), set()
        ids = {c["id"] for c in res["checks"]}
        if "IMPORT_POSSIBLE" in ids:  # same question, asked before the account is certain
            ids.add("IMPORT_GOODS")
        wrong_read, wrong_book = [], []
        if d["read"]:
            f = pipeline.fields_of(d)
            for k in CRIT if t["bookable"] else []:
                if k == "supplier.iban" and t["fields"]["supplier"].get("vat") == clients[t["client"]]["vat"]:
                    continue  # our own account on our own invoice: used nowhere
                ok = pick(f, k) == pick(t["fields"], k)
                field_n[(t["format"], k)] += 1
                field_ok[(t["format"], k)] += ok
                if not ok:
                    wrong_read.append(f"{k}: {pick(f, k)} au lieu de {pick(t['fields'], k)}")
        else:
            wrong_read.append("illisible")
        if t["bookable"]:
            e = t["expected"]
            if res.get("direction") != e["direction"]:
                wrong_book.append(f"sens {res.get('direction')}")
            elif res.get("entry"):
                if {k: Decimal(v) for k, v in res["grids"].items()} != {k: Decimal(v) for k, v in e["grids"].items() if Decimal(v)}:
                    wrong_book.append(f"grilles {res['grids']} au lieu de {e['grids']}")
                if agg(res["postings"]) != agg(e["postings"]):
                    short = lambda p: ", ".join(f"{k[0]}@{k[1]}={v[0]}" for k, v in agg(p).items())  # noqa: E731
                    wrong_book.append(f"comptes [{short(res['postings'])}] au lieu de [{short(e['postings'])}]")
        col = res["colour"]
        stat["n"] += 1
        stat[col] += 1
        by[t["format"]][col] += 1
        bad = wrong_read or wrong_book or (not t["bookable"] and res["can_approve"])
        missed = set(t["must_flag"]) - ids if res.get("entry") or t["trap"] else set()  # accounts first: notes follow once they are chosen
        if t["bookable"]:
            stat["bookable"] += 1
            stat["right_first_time"] += not wrong_read and not wrong_book and res.get("entry") is not None
            if ids & {"ACCOUNT_MISSING"} and len([c for c in res["checks"] if c["colour"] == "red"]) == 1:
                stat["choose"] += 1
            elif col == "red" and t["trap"] in (None, "decoy"):
                stat["false_red"] += 1
                problems.append(("rouge à tort", t, sorted(ids), wrong_read + wrong_book + [c["msg"] for c in res["checks"] if c["colour"] == "red"][:2]))
        if t["trap"]:
            stat["trap"] += 1
            stat["trap_ok"] += not missed and (t["bookable"] or not res["can_approve"])
        if bad and col == "green":
            stat["silent"] += 1
            problems.append(("SILENCIEUX", t, sorted(ids), wrong_read + wrong_book))
        elif (wrong_read and not ids & READ_CHECKS) or (wrong_book and not wrong_read and not ids & (BOOK_CHECKS | READ_CHECKS)) or (not t["bookable"] and res["can_approve"]):
            stat["unflagged"] += 1
            problems.append(("NON SIGNALÉ", t, sorted(ids), wrong_read + wrong_book))
        elif wrong_read or wrong_book:
            stat["flagged_error"] += 1
            problems.append(("signalé", t, sorted(ids), wrong_read + wrong_book))
        if missed:
            stat["missed_checks"] += 1
            problems.append(("contrôle manquant " + ",".join(sorted(missed)), t, sorted(ids), []))
        if t["bookable"] and t["expected"]:  # the human validates the right accounts: the partner is known from now on
            f = t["fields"]
            kind = t["expected"]["direction"]
            s.learn(t["client"], f["supplier"] if kind == "purchase" else f["customer"], kind, list(dict.fromkeys(p["concept"] for p in t["expected"]["postings"])) if kind == "purchase" else [])
            ps = {p["concept"] for p in t["expected"]["postings"]}
            if len(ps) == 1:
                s.remember(t["client"], kind, f["supplier"], [{**x, "concept": next(iter(ps))} for x in f["lines"]])
            elif not wrong_book and res.get("entry"):
                s.remember(t["client"], kind, f["supplier"], res["line_concepts"])
    n = stat["n"]
    print(f"\n{n} documents, {len(clients)} dossiers, {time.time() - t0:.0f} s   lecteurs {dict(models)}")
    print(f"vert {stat['green']}  orange {stat['orange']}  rouge {stat['red']}   {({k: dict(v) for k, v in by.items()})}")
    print(f"ERREURS SILENCIEUSES {stat['silent']}   non signalées {stat['unflagged']}   erreurs signalées {stat['flagged_error']}")
    if stat["green"] and not stat["silent"]:
        print(f"  0 sur {stat['green']} verts : taux réel inférieur à {300 / stat['green']:.2f} % (confiance 95 %)")
    print(f"justes du premier coup {stat['right_first_time']}/{stat['bookable']}   pièges déjoués {stat['trap_ok']}/{stat['trap']}   contrôles manquants {stat['missed_checks']}   rouges à tort {stat['false_red']}   compte à choisir {stat['choose']}")
    for fmt in by:
        print(f"  {fmt:6}", "  ".join(f"{k} {100 * field_ok[(fmt, k)] / field_n[(fmt, k)]:.1f}%" for k in CRIT if field_n[(fmt, k)]))
    order = ["SILENCIEUX", "NON SIGNALÉ", "contrôle", "rouge", "signalé"]
    problems.sort(key=lambda p: next(i for i, o in enumerate(order) if p[0].startswith(o)))
    print("\nRésumé :", dict(Counter((p[0], p[1]["trap"]) for p in problems).most_common(30)))
    for kind, t, ids, why in problems[:show]:
        print(f"- {kind} | {t['file']} | piège {t['trap']} | {t['expected'] and t['expected']['situation']} | {ids}\n    " + "\n    ".join(str(w)[:400] for w in why))
    s.db.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return dict(stat)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("dir", type=Path)
    a.add_argument("--no-ai", action="store_true")
    a.add_argument("--workers", type=int, default=3)
    a.add_argument("--show", type=int, default=20)
    x = a.parse_args()
    r = evaluate_dir(x.dir, not x.no_ai, x.workers, x.show)
    raise SystemExit(1 if r.get("silent") or r.get("unflagged") else 0)
