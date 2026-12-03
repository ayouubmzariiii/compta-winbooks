"""Winbooks Classic import files: ACT.TXT (entries) and CSF.TXT (new customers/suppliers).

Format: docs/research/winbooks.md section 1, checked against Winbooks' official sample file.
"""
import csv
import ctypes
import io
import re
import sys
import unicodedata
from decimal import Decimal

# VAT codes present in the official sample file. Anything else must come from the client's dossier.
OFFICIAL_CODES = set("""211100 211200 211400 212000 221000 222000 231000 244100 244200 111100 111102 111104 112101 112104 112204 112304
112404 112504 113101 113104 113204 113304 113404 113504 121102 131000 144100 144200 144300""".split())


# With Windows' "Unicode UTF-8" option (code page 65001), Winbooks destroys every accented letter it imports: write them without accent.
NO_ACCENTS = sys.platform == "win32" and ctypes.windll.kernel32.GetACP() == 65001
PLAIN = str.maketrans({"œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE", "ß": "ss", "ø": "o", "Ø": "O", "€": "EUR", "’": "'", "‘": "'", "–": "-", "—": "-"})


def txt(s, n) -> str:
    """Quoted text field: cp1252, no quotes or line breaks, cut to the field length."""
    out = ""
    s = unicodedata.normalize("NFC", " ".join(str(s or "").split()))
    for ch in s.translate(PLAIN) if NO_ACCENTS else s:
        try:
            ch.encode("ascii" if NO_ACCENTS else "cp1252")
        except UnicodeEncodeError:
            ch = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode() or "?"
        out += "".join(c if c.isprintable() else " " for c in ch.replace('"', "'"))  # after conversion: some characters become quotes
    return '"' + out[:n] + '"'


def code(s, n) -> str:
    """Account, journal, third party, VAT code: a code that does not fit is refused, never cut into another one."""
    s = str(s or "")
    if len(s) > n or not s.isprintable() or '"' in s:
        raise ValueError(f"code « {s} » : {n} caractères maximum")
    return txt(s, n)


def num(v) -> str:
    return f"{Decimal(str(v)):.3f}"


def day(v) -> str:
    v = v.replace("-", "") if v else "    "
    if not re.fullmatch(r"\d{8}| {4}", v):
        raise ValueError(f"date invalide « {v[:20]} »")
    return v


def period(client: dict, book_date: str) -> str:
    return f"{(int(book_date[5:7]) - int(client.get('bookyear_start_month', 1))) % 12 + 1:02d}"


def year_head(shown: str, year: str) -> str | None:
    """"2026" in 20260412, "26" in 26000412, None in a plain 412."""
    return next((h for h in (year, year[2:]) if shown.startswith(h) and len(shown) - len(h) >= 3), None)


def next_number(client: dict, journal: str, year: str, last: int | None) -> tuple[int, str]:
    """(counter, Winbooks number). last_numbers holds the last number used in Winbooks, as printed there ("20260412"), or a simple count (412 -> 26000413)."""
    table = client.get("last_numbers") or {}
    ref = table.get(f"{journal}/{year}")
    if not isinstance(ref, str):
        old = max((k for k, v in table.items() if k.startswith(journal + "/") and isinstance(v, str) and k < f"{journal}/{year}"), default=None)
        if ref is None and old:  # new book year: same pattern, with the new year in front
            y, shown = old.rsplit("/", 1)[1], table[old]
            head = year_head(shown, y)
            if head is None:
                raise ValueError(f"numérotation du journal {journal} pour {year} : indiquer le dernier numéro dans last_numbers (0 au départ)")
            ref = year[-len(head):] + "0" * (len(shown) - len(head))
        else:
            n = max(last or 0, int(ref or 0)) + 1
            if n > 999999:
                raise ValueError("numérotation du journal épuisée")
            return n, f"{year[2:]}{n:06d}"
    n = max(last or 0, int(ref) if ref.isdigit() else 0) + 1
    head = year_head(ref, year)
    if not ref.isdigit() or len(ref) > 8 or (str(n).zfill(len(ref))[:len(head)] != head or len(str(n)) > len(ref) if head else len(str(n)) > 8):  # never run into next year's numbers
        raise ValueError(f"numérotation du journal {journal} épuisée ou invalide ({ref})")
    return n, str(n).zfill(len(ref))


def act_rows(client: dict, doc: dict) -> list[str]:
    """doc: {entry, docnumber, third, name, number, payment_ref}"""
    e, rows = doc["entry"], []
    for ln in e["lines"]:
        ext = ln["ext"] or ((doc.get("payment_ref") or "") if ln["order"] == "001" else "")
        cells = [txt(ln["type"], 1), code(e["journal"], 6), txt(e["dbktype"], 1), code(doc["docnumber"], 8), txt(ln["order"], 3), '""',
                 code(ln["account"], 8), code(doc["third"], 10), '""', txt(period(client, e["date"]), 2),
                 day(e["date"]), day(e["docdate"]), day(e["duedate"]),
                 txt(f"{doc['number']} {doc['name']}", 40), txt(ext, 35), "0.000", num(ln["amount"]), num(ln["vatbase"]), code(ln["vatcode"], 6),
                 "0.000", '""', "0.000", "0.000", code(ln["vatimput"], 6), "0.00000", "0", '""', "    ",
                 "F", "F", "F", "F", "F", '" "', "F", '" "', '""', '""']
        rows.append(",".join(cells + list(client.get("act_extra") or [])))
    return rows


def csf_row(p: dict, extra=()) -> str:
    vat, country = p.get("vat") or "", (p.get("country") or "BE")[:2]
    shown = f"{vat[2:6]}.{vat[6:9]}.{vat[9:12]}" if vat.startswith("BE") else vat
    t, e = txt, '""'
    cells = [code(p["ref"], 10), t(p["type"], 1), t(p["name"], 40), e, e, e, e, e, t("1" if vat else "0", 1), t(country, 2), t(shown, 17),
             e, e, e, e, e, e, e, t("F", 1), e, e, e, e, e, "    "] + ["0.000"] * 8 + ["F", '" "', "F", e, "F", *extra]
    return ",".join(cells)


def check_act(text: str) -> list[str]:
    """Re-read a produced (or official) ACT file and verify what Winbooks itself will verify."""
    errors, docs, width = [], {}, None
    for n, r in enumerate(csv.reader(io.StringIO(text)), 1):
        width = width or len(r)
        if len(r) < 38 or len(r) != width:
            errors.append(f"ligne {n} : {len(r)} champs")
            continue
        if any(not re.fullmatch(r"\d{8}|\s*", x) for x in r[10:13]):
            errors.append(f"ligne {n} : date invalide")
        docs.setdefault((r[1], r[3]), []).append(r)
    for key, rows in docs.items():
        total = sum(Decimal(r[16]) for r in rows)
        if total:
            errors.append(f"{key} : déséquilibre {total}")
        if len({r[11] for r in rows}) != 1:
            errors.append(f"{key} : dates différentes")
        imput = {}
        for r in rows:
            if r[0] == "3" and r[4] != "VAT" and r[23]:
                imput[r[23]] = imput.get(r[23], Decimal(0)) + Decimal(r[16])
        for code, base in imput.items():
            declared = sum((Decimal(r[17]) for r in rows if r[4] == "VAT" and r[18] == code), Decimal(0))
            if abs(declared) != abs(base):
                errors.append(f"{key} : code {code}, base {declared} pour des imputations de {base}")
    return errors
