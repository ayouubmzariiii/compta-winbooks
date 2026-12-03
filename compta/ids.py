"""Deterministic parsing and checksums: money, dates, VAT numbers, IBAN, structured communication."""
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def q(x) -> Decimal:
    return Decimal(x).quantize(CENT, ROUND_HALF_UP)


def money(s) -> Decimal | None:
    """Parse a printed amount. Returns None when absent or ambiguous: never guesses."""
    if s is None or isinstance(s, bool):
        return None
    if isinstance(s, (int, float, Decimal)):
        s = str(s)
        return q(s) if Decimal(s) == q(s) else None
    t = re.sub(r"(?i)eur|€|[\s  '’]", "", str(s)).replace("−", "-")
    neg = t.startswith(("-", "(")) or t.endswith("-")
    t = t.strip("-()+")
    if not re.fullmatch(r"[\d.,]*\d", t):
        return None
    if "," in t and "." in t:
        dec = max(t.rfind(","), t.rfind("."))
        t = re.sub(r"[.,]", "", t[:dec]) + "." + t[dec + 1:]
    elif "," in t or "." in t:
        sep = "," if "," in t else "."
        if t.count(sep) > 1:
            if not re.fullmatch(r"\d{1,3}(\%s\d{3})+" % sep, t):
                return None
            t = t.replace(sep, "")
        elif len(t.split(sep)[1]) == 3:  # 1.234 = thousands or three decimals: ambiguous
            return None
        else:
            t = t.replace(sep, ".")
    try:
        v = Decimal(t)
    except InvalidOperation:
        return None
    if v != q(v):
        return None
    return q(-v if neg else v)


def iso_date(s) -> date | None:
    try:
        return date.fromisoformat(str(s).strip()[:10])
    except ValueError:
        return None


def be_vat_ok(v: str) -> bool:
    m = re.fullmatch(r"BE([01]\d{9})", v)
    return bool(m) and 97 - int(m[1][:8]) % 97 == int(m[1][8:])


def norm_vat(s) -> str | None:
    """Canonical VAT number (BE0403170701). Nine-digit Belgian numbers get their leading zero."""
    t = re.sub(r"[^A-Z0-9]", "", str(s or "").upper())
    t = re.sub(r"^(TVA|BTW|VAT)", "", t)
    if re.fullmatch(r"NL[\dO]{9}B[\dO]{2}", t):  # a Dutch number has only digits around its B: the letter O is a misread zero
        t = "NL" + t[2:].replace("O", "0")
    if re.fullmatch(r"\d{9,10}", t):
        t = "BE" + t
    if re.fullmatch(r"BE\d{9}", t):
        t = "BE0" + t[2:]
    return t or None


# Format only for other member states; VIES is the authority on validity.
EU_VAT = {"AT": r"U\d{8}", "BG": r"\d{9,10}", "CY": r"\d{8}[A-Z]", "CZ": r"\d{8,10}", "DE": r"\d{9}",
          "DK": r"\d{8}", "EE": r"\d{9}", "EL": r"\d{9}", "ES": r"[A-Z0-9]\d{7}[A-Z0-9]", "FI": r"\d{8}",
          "FR": r"[A-Z0-9]{2}\d{9}", "HR": r"\d{11}", "HU": r"\d{8}", "IE": r"\d[A-Z0-9]\d{5}[A-Z]{1,2}",
          "IT": r"\d{11}", "LT": r"(\d{9}|\d{12})", "LU": r"\d{8}", "LV": r"\d{11}", "MT": r"\d{8}",
          "NL": r"\d{9}B\d{2}", "PL": r"\d{10}", "PT": r"\d{9}", "RO": r"\d{2,10}", "SE": r"\d{12}",
          "SI": r"\d{8}", "SK": r"\d{10}", "XI": r"\d{9}(\d{3})?"}


def vat_ok(v: str | None) -> bool:
    if not v:
        return False
    if v.startswith("BE"):
        return be_vat_ok(v)
    return v[:2] in EU_VAT and bool(re.fullmatch(EU_VAT[v[:2]], v[2:]))


def iban_ok(s) -> bool:
    t = re.sub(r"\s", "", str(s or "")).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", t) or (t[:2] == "BE" and len(t) != 16):
        return False
    return int("".join(str(int(c, 36)) for c in t[4:] + t[:4])) % 97 == 1


def ogm_ok(s) -> bool:
    d = re.sub(r"\D", "", str(s or ""))
    return len(d) == 12 and (int(d[:10]) % 97 or 97) == int(d[10:])
