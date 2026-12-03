"""The zip that Winbooks' own menu Dossier > Import accepts, made from the same lines as ACT.TXT and CSF.TXT.

template(): prepared once from a copy of the dossier (empty tables, book years, journals), kept as data/clients/<id>_winbooks.zip.
package(): one export. Format: docs/research/winbooks.md section 0b. Winbooks stores these rows as they come, so every column it would compute is filled here.
"""
import csv
import io
import json
import re
import zipfile
from decimal import Decimal
from pathlib import Path

from .connect import find, read_dbf
from .winbooks import NO_ACCENTS, txt

TABLES = ("Act.dbf", "csf.dbf", "acf.dbf", "DBK.DBF", "ANF.DBF", "ANT.DBF", "COUNTRY.DBF", "CURRENCY.DBF", "MEMO.DBF", "TABLE.DBF", "ZIPCODE.DBF")
ZIP = Path("zip")
MATCH = "MATCHNO DBKCODE BOOKYEAR PERIOD DOCNUMBER DOCTYPE DOCORDER OPCODE AMOUNTEUR".split()  # EXPMATCH.dbf only exists in the zip


def header(b: bytes) -> bytes:
    """An empty table with the same columns, as Winbooks writes it in its own zip."""
    o = bytearray(b[:int.from_bytes(b[8:10], "little")])
    o[4:8], o[28:30] = bytes(4), b"\1\0"
    for i in range(32, len(o) - 31, 32):
        if o[i] == 0x0D:
            break
        o[i + 28:i + 32] = bytes(4)
    return bytes(o)


def template(folder: Path) -> bytes:
    """Raises ValueError when this dossier cannot use the zip; the ACT.TXT route still works."""
    main = find(folder, "ACT")
    if not main or not main.name.isascii():
        raise ValueError("table ACT absente de la copie, ou code de dossier avec accent")
    code = main.name[:-len("ACT.DBF")].upper()  # "PARFILUX_": the tables of the company itself, not those of its subfolders
    beside = {p.name.upper(): p for p in main.parent.iterdir()}
    paths = {n: beside.get(code + n.upper()) for n in TABLES if n != "DBK.DBF"}
    param = {r["ID"].upper(): r["VALUE"] for r in read_dbf(find(folder, "PARAM"))[1]}
    start, years = None, {}
    for n in range(int(param.get("BOOKYEARCOUNT") or 0), 0, -1):
        days = re.findall(r"\d{8}", param.get(f"BOOKYEAR{n}.PERDATE", ""))[1:-1]
        start = start or (days[0][2:4] if days else "")
        dbk = beside.get(f"{code}DBK_{n:02d}.DBF")
        if n > 9 or not dbk or [int(d[2:4]) for d in days] != [(int(start or 1) - 1 + k) % 12 + 1 for k in range(12)]:
            continue  # ponytail: Winbooks documents the book year as one digit, 1 to 9. Look at a real export before adding the tenth
        paths.setdefault("DBK.DBF", dbk)
        years[days[0][4:]] = {"n": str(n), "label": param.get(f"BOOKYEAR{n}.SHORTLABEL", ""),
                              "journals": {r["DBKID"]: r for r in read_dbf(dbk)[1] if r["DBKID"] and r["DBKTYPE"] in ("0", "1", "2", "3")}}
    if param.get("BOOKYEARCOUNT") not in {y["n"] for y in years.values()}:
        raise ValueError("le dernier exercice n'a pas douze mois, est au-delà du neuvième, ou sa table DBK manque")
    if lost := [n for n in TABLES if not paths.get(n)]:
        raise ValueError(f"tables absentes de la copie : {', '.join(lost)}")
    if odd := {f"{n} {f}" for n, p in paths.items() for f, t, *_ in read_dbf(p)[0] if t not in "CNFLDM"}:
        raise ValueError(f"colonnes d'un type non prévu : {', '.join(sorted(odd))}")
    act = paths["Act.dbf"].read_bytes()
    cols = {f[0]: act[32 + 32 * i:64 + 32 * i] for i, f in enumerate(read_dbf(paths["Act.dbf"])[0])}
    match = act[:8] + (33 + 32 * len(MATCH)).to_bytes(2, "little") + (1 + sum(cols[k][16] for k in MATCH)).to_bytes(2, "little") + act[12:32]
    at = 1
    for k in MATCH:
        match += cols[k][:12] + at.to_bytes(4, "little") + cols[k][16:]
        at += cols[k][16]
    meta = {"code": code.rstrip("_"), "name": param.get("SOCNAME", ""), "language": param.get("LANGCREATION") or "F",
            "revision": param.get("FILEREVISION", ""), "start": int(start), "years": years}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in TABLES:
            z.writestr(n, header(paths[n].read_bytes()))
        z.writestr("EXPMATCH.dbf", header(match + b"\r"))
        z.writestr("meta.json", json.dumps(meta, ensure_ascii=False, indent=1))
    return out.getvalue()


def fill(head: bytes, rows: list[dict]) -> bytes:
    enc = "ascii" if NO_ACCENTS else "cp1252"
    fields = read_dbf(ZIP, head)[0]
    o = bytearray(head)
    o[4:8] = len(rows).to_bytes(4, "little")
    for r in rows:
        o += b" "
        for n, t, w, d in fields:
            v = str(r.get(n, "")).strip()
            if t in "NF":
                v = f"{Decimal(v or 0) + 0:.{d}f}".rjust(w)
            elif t == "L":
                v = v or ("" if n in ("ISLOCKED", "DBKLOCKED") else "F")
            b = v.encode(enc)
            if len(b) > w:
                raise ValueError(f"« {v} » trop long pour la colonne {n}")
            o += b.ljust(w)
    return bytes(o) + b"\x1a"


def package(tpl: Path, year: str, act_text: str, csf_text: str, subject: str) -> tuple[str, bytes]:
    """(file name, zip) for one export. ValueError when it cannot be trusted: then nothing is exported."""
    with zipfile.ZipFile(tpl) as z:
        heads = {n: z.read(n) for n in z.namelist()}
    meta = json.loads(heads.pop("meta.json"))
    again = f"Recopier le dossier Winbooks et relancer « python -m compta.connect <copie> {tpl.stem[:-9]} --zip ». Sans le fichier {tpl.name}, seul ACT.TXT est exporté"
    y = meta["years"].get(year)
    if not y:
        raise ValueError(f"l'exercice {year} n'était pas dans Winbooks lors de la préparation du zip, ou n'a pas douze mois. {again}")
    names = {n: [f[0] for f in read_dbf(ZIP, heads[n])[0]] for n in ("Act.dbf", "csf.dbf")}
    act, csf = ([dict(zip(names[n], r)) for r in csv.reader(io.StringIO(t))] for n, t in (("Act.dbf", act_text), ("csf.dbf", csf_text)))
    vat, spans = {}, {}
    for r in csf:
        r["ISLOCKED"] = ""
    for r in act:
        if int(r["PERIOD"]) != (int(r["DATE"][4:6]) - meta["start"]) % 12 + 1:
            raise ValueError(f"l'exercice commence au mois {meta['start']} dans Winbooks : corriger bookyear_start_month dans le fichier du dossier")
        k = r["DBKCODE"], r["DOCNUMBER"]
        if r["DOCORDER"] == "VAT" and r["VATCODE"]:
            vat[k] = vat.get(k, 0) + Decimal(r["AMOUNTEUR"])
        spans.setdefault((r["DBKCODE"], r["PERIOD"]), []).append(r["DOCNUMBER"])
    for r in act:
        r["BOOKYEAR"], r["ISPOSITIVE"], r["ISLOCKED"] = y["n"], "T", ""
        if r["DOCORDER"] == "VAT":
            r["OPCODE"] = "FIXED"
        if r["DOCORDER"] == "001":
            r["VATTAX"] = vat.get((r["DBKCODE"], r["DOCNUMBER"]), 0) * (1 if r["DBKTYPE"] in "01" else -1)
    used = list(dict.fromkeys(j for j, _ in spans))
    if lost := [j for j in used if j not in y["journals"]]:
        raise ValueError(f"journal {', '.join(lost)} absent de l'exercice {year} lors de la préparation du zip. {again}")
    ini = ["[GENERAL]", f"BOOKYEAR={y['n']}", f"SHORTNAME={meta['code']}", f"LANGUAGE={meta['language']}", f"FILEREVISION={meta['revision']}", "[CLOSEDPER]",
           "SALES=-1", "PURCHASES=-1", "FINANCIALS=-1", "OPERATIONS=-1"]  # -1 = nothing to close: Winbooks would close the periods given here
    # Winbooks refuses a zip without its journals, and gives its own journals the name and options found here: those of the last copy of the dossier
    dbk = [{k: txt(v, 250)[1:-1] if k == "DBKDESC" else v for k, v in y["journals"][j].items()} for j in used]
    rows = {"Act.dbf": act, "csf.dbf": csf, "DBK.DBF": dbk}
    files = {n: fill(b, rows.get(n, [])) for n, b in heads.items()}
    files |= {"MEMO.fpt": bytes((0, 0, 0, 1, 0, 0, 4, 0)).ljust(512, b"\0"), "PARAM.INI": "\r\n".join([*ini, ""]).encode("ascii")}

    # read back what Winbooks will read: every column of ACT.TXT and CSF.TXT must be there, unchanged
    for n, text in (("Act.dbf", act_text), ("csf.dbf", csf_text)):
        fields, back = read_dbf(ZIP, files[n], "cp1252")
        sent = list(csv.reader(io.StringIO(text)))
        if len(back) != len(sent) or any(Decimal(r[k]) != Decimal(v) if t in "NF" else r[k] != v.strip() for r, x in zip(back, sent) for (k, t, *_), v in zip(fields, x)
                                         if k not in ("BOOKYEAR", "ISPOSITIVE", "OPCODE", "VATTAX", "ISLOCKED")):
            raise ValueError("le zip relu ne contient pas exactement les écritures validées")

    def word(s):  # the comment is split on "," and "@"
        return " ".join(re.sub(r"[,@=]", " ", txt(s, 250)[1:-1]).split())

    def size(n):
        return len(n), n

    # The last "@" matters: without it Winbooks does not see that the last journal was already imported, and books it twice.
    span = "".join(f"{j}@{p} {year}@{min(n, key=size)}@{max(n, key=size)}@{p}@" for (j, p), n in spans.items())
    inner, outer = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)
        z.comment = b"@WINBOOKS@,C:\\Temp\\"
    with zipfile.ZipFile(outer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"@DBK@{meta['code']}.zip", inner.getvalue())
        z.comment = (f"@WINBOOKS@,C:\\winbooks\\Export\\,TXTSUBJECT={word(subject)},SOCIETY={word(meta['name'])},BOOKYEARNAME={word(y['label'])},DBKLIST={span} Make by XCeedZip"
                     .encode("ascii" if NO_ACCENTS else "cp1252"))
    return f"{meta['code']}_{subject}.zip", outer.getvalue()
