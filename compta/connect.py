"""Prepare a client file from a COPY of a Winbooks Classic dossier (DBF tables). Read only, nothing leaves this computer.

python -m compta.connect "C:/copie/DUPONT" dupont [--data data]

Writes data/clients/<id>.json, <id>_a_verifier.txt and <id>_winbooks.zip (for Winbooks' menu Dossier > Import). Everything is a proposal drawn from the dossier's own history:
no document can be approved until the accountant has checked it and set "vat_codes_checked" to true.
With --zip, only <id>_winbooks.zip is made again: needed for every new book year or journal, from a fresh copy.
"""
import argparse
import json
import re
import struct
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from .engine import C, CENTRAL, D0, RC, grids, keyword_concepts, vat_code
from .ids import iban_ok, norm_vat, vat_ok
from .winbooks import year_head

ACT = """DOCTYPE DBKCODE DBKTYPE DOCNUMBER DOCORDER OPCODE ACCOUNTGL ACCOUNTRP BOOKYEAR PERIOD DATE DATEDOC DUEDATE COMMENT COMMENTEXT AMOUNT AMOUNTEUR VATBASE VATCODE
CURRAMOUNT CURRCODE CUREURBASE VATTAX VATIMPUT CURRATE REMINDLEV MATCHNO OLDDATE ISMATCHED ISLOCKED ISIMPORTED ISPOSITIVE ISTEMP MEMOTYPE ISDOC DOCSTATUS DICFROM CODAKEY""".split()
CSF = """NUMBER TYPE NAME1 NAME2 CIVNAME1 CIVNAME2 ADRESS1 ADRESS2 VATCAT COUNTRY VATNUMBER PAYCODE TELNUMBER FAXNUMBER BNKACCNT ZIPCODE CITY DEFLTPOST LANG CATEGORY CENTRAL
VATCODE CURRENCY LASTREMLEV LASTREMDAT TOTDEB1 TOTCRE1 TOTDEBTMP1 TOTCRETMP1 TOTDEB2 TOTCRE2 TOTDEBTMP2 TOTCRETMP2 ISLOCKED MEMOTYPE ISDOC F28150 WBMODIFIED""".split()
CENTRALID = {"supplier": "S1", "customer": "C1", "vat_in": "V01", "vat_out": "V03", "vat_rc": "V08", "vat_ic": "V04", "vat_report": "V05", "vat_nonded": "V09"}
ROLE = {"0": "purchase", "1": "purchase_cn", "2": "sale", "3": "sale_cn"}


def read_dbf(path: Path, b: bytes | None = None, first="utf-8") -> tuple[list, list]:
    """([(name, type, length, decimals)], rows as dicts of stripped text). Deleted rows are skipped."""
    b = path.read_bytes() if b is None else b
    if len(b) < 33:
        raise SystemExit(f"{path.name} : table DBF vide ou abîmée.")
    n, head, size = struct.unpack("<IHH", b[4:12])
    enc = {0x01: "cp437", 0x02: "cp850"}.get(b[29], "cp1252")
    fields, i = [], 32
    while i + 32 <= head and b[i] != 0x0D:
        fields.append((b[i:i + 11].split(b"\0")[0].decode("ascii", "replace").strip().upper(), chr(b[i + 11]), b[i + 16], b[i + 17]))
        i += 32
    if not fields or 1 + sum(f[2] for f in fields) != size or len(b) < head + n * size:
        raise SystemExit(f"{path.name} : structure DBF inattendue ou fichier incomplet. Refaire la copie, Winbooks fermé.")
    rows = []
    for r in range(n):
        rec = b[head + r * size:head + (r + 1) * size]
        if rec[:1] == b"*":
            continue
        row, p = {}, 1
        for name, _, length, _ in fields:
            raw = rec[p:p + length]
            try:
                text = raw.decode(first)  # a PC with Windows' UTF-8 option writes this in the same tables
            except UnicodeDecodeError:
                text = raw.decode(enc, "replace")
            row[name] = text.replace("\0", " ").strip()
            p += length
        rows.append(row)
    return fields, rows


def find(folder: Path, table: str) -> Path | None:
    hits = [p for p in folder.rglob("*") if p.is_file() and re.fullmatch(rf"(.*_)?{table}\.DBF", p.name, re.I)]
    if len(hits) > 1:
        raise SystemExit(f"Plusieurs tables {table} trouvées ({', '.join(str(p.relative_to(folder)) for p in hits[:4])}). Indiquer le dossier d'une seule société.")
    return hits[0] if hits else None


def extra(fields: list, base: list, name: str, warn: list) -> list:
    """Empty values for the optional columns this dossier has after the documented ones."""
    if [f[0] for f in fields[:len(base)]] != base:
        warn.append(f"BLOQUANT : les premières colonnes de {name} ne sont pas celles documentées par Winbooks. Ne pas importer, montrer ce fichier au support : {' '.join(f[0] for f in fields)}")
    return [{"N": f"{0:.{d}f}", "F": f"{0:.{d}f}", "D": "    ", "L": "F"}.get(t, '""') for _, t, _, d in fields[len(base):]]


def old_account(s: str) -> str | None:
    """Twelve-digit Belgian account of older cards, as an IBAN."""
    s = re.sub(r"\D", "", s)
    if len(s) != 12 or (int(s[:10]) % 97 or 97) != int(s[10:]):
        return None
    iban = f"BE{98 - int(s + '111400') % 97:02d}{s}"
    return iban if iban_ok(iban) else None


def uses():
    """Every VAT case the program can book: (label, side, treatment, nature, rate, deductible share, kind outside the base)."""
    for t, rates in (("T", "6 12 21"), ("0", "0"), ("CO", "0"), ("EUG", "0"), ("EUS", "0"), ("EXP", "0")):
        for r in rates.split():
            yield f"vente {t}", "sale", t, "1", r, Decimal(1), ""
    for side in ("sale", "purchase"):
        for hb in "123":
            yield f"hors base TVA ({side})", side, "HB", "1", "0", Decimal(1), hb
    for nature in "123":
        yield f"achat sans TVA, nature {nature}", "purchase", "EX", nature, "0", D0, ""
        for t in ("DOM", *sorted(RC)):
            for r in ("6", "12", "21"):
                for d, label in ((Decimal(1), ""), (Decimal("0.5"), ", TVA partielle"), (D0, ", TVA non déductible")):
                    yield f"achat {t}, nature {nature}{label}", "purchase", t, nature, r, d, ""


def wrong(codes: dict, c: str, side, t, nature, rate, d) -> str | None:
    """Why this code must not be used: the boxes Winbooks will fill with it are compared with the ones of the program (grids)."""
    row = codes.get(c)
    if not row:
        return "absent du dossier"
    if not row["DATE_BEG"] <= time.strftime("%Y%m%d") <= (row["DATE_END"] or "9"):
        return f"plus valable depuis le {row['DATE_END']}"
    if number(row["RATE"]) != Decimal(rate):
        return f"taux {row['RATE']}"
    if t in RC | {"DOM"} and row["TYPDED"] != ("0" if d == 1 else "1" if d == 0 else "2"):
        return "type de déduction différent"
    b, v = Decimal(100), Decimal(rate)
    dv = v * d
    if side == "purchase":
        concept = next(k for k, x in C.items() if x[2] == "8" + nature)
    p = {"base": b, "vat": v, "deductible_vat": dv, "treatment": t, "rate": rate, "concept": concept if side == "purchase" else None}
    second = codes.get(row["CODEND"]) if row["TYPDED"] == "2" else None  # the other half of a partly deductible purchase
    if row["TYPDED"] == "2" and row["CODEND"] != vat_code({"data_class": "synthetic"}, side, t, nature, rate, D0)[1]:
        return f"code lié {row['CODEND'] or 'absent'}"
    for cn, kind in ((False, "INV"), (True, "CN")):
        got = defaultdict(Decimal)
        for sign, box in re.findall(r"([+-])(\d\d)", row["BASE_" + kind]):
            got[box] += b if sign == "+" else -b
        for sign, box in re.findall(r"([+-])(\d\d)", row["TAX_" + kind]):
            x = dv if box in ("59", "63") else v
            got[box] += x if sign == "+" else -x
        if second:
            for sign, box in re.findall(r"([+-])(8\d|62)", second["TAX_" + kind]):
                got[box] += (v - dv) * (1 if sign == "+" else -1)
        want = defaultdict(Decimal, grids(side, cn, [p]))
        for g in (got, want):  # credit note on a reverse charge: Winbooks leaves out the part that cancels itself in 61 and 62
            g["62"] -= g.pop("61", D0)
        if any(got[k] != want[k] for k in {*got, *want}):
            return f"grilles Winbooks {shown(got)} au lieu de {shown(want)}" + (" (note de crédit)" if cn else "")
    return None


def shown(g: dict) -> str:
    return " ".join(f"{k}={v:.2f}" for k, v in sorted(g.items()) if v) or "aucune"


def number(v) -> Decimal:
    return Decimal(v) if re.fullmatch(r"-?\d+(\.\d+)?", v or "") else D0


def plain(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()


def top(counter: Counter):
    return counter.most_common(1)[0][0] if counter else None


def connect(folder: Path, cid: str, known: dict | None = None) -> tuple[dict, str]:
    """known: the client file already in use, whose journals and accounts count when reading the history."""
    known = known or {}
    paths = {t: find(folder, t) for t in ("ACT", "CSF", "ACF", "CODEVAT", "PARAM")}
    if lost := [t for t in ("ACT", "CSF", "ACF", "PARAM") if not paths[t]]:
        raise SystemExit(f"Tables introuvables dans {folder} : {', '.join(lost)}. Si le dossier est en version SQL, il n'a pas de fichiers DBF : demander une copie DBF au fournisseur Winbooks.")
    warn, (act_f, act), (csf_f, csf), (_, acf) = [], read_dbf(paths["ACT"]), read_dbf(paths["CSF"]), read_dbf(paths["ACF"])
    codes = {r.get("CODE", ""): r for r in read_dbf(paths["CODEVAT"])[1]} if paths["CODEVAT"] else {}
    chart = {r["NUMBER"]: r.get("NAME11", "") for r in acf if r.get("TYPE") == "3"}
    param = {r["ID"].upper(): r["VALUE"] for r in read_dbf(paths["PARAM"])[1]}
    name, vat = param.get("SOCNAME", ""), norm_vat("BE" + re.sub(r"\D", "", param.get("SOCVATNO", "")))
    if not vat_ok(vat):
        raise SystemExit(f"Numéro de TVA de la société incorrect dans Winbooks : « {param.get('SOCVATNO', '')} ». Le corriger dans Dossier, Paramètres.")
    out = {"id": cid, "name": name, "vat": vat, "data_class": "real", "regime": "normal", "activity": "", "car_vat_pct": None, "closed_until": None}
    act_extra, csf_extra = extra(act_f, ACT, "ACT", warn), extra(csf_f, CSF, "CSF", warn)

    # --- calendar, journals and numbers, from the entries themselves
    inv = [r for r in act if r.get("DBKTYPE") in ROLE and re.fullmatch(r"\d{8}", r.get("DATE") or r.get("DATEDOC") or "")]
    for r in inv:
        r["DATE"] = r["DATE"] or r["DATEDOC"]
    last = param.get("BOOKYEARCOUNT", "")
    days = re.findall(r"\d{8}", param.get(f"BOOKYEAR{last}.PERDATE", ""))[1:-1]  # ddmmyyyy; the first and last are opening and closing
    start = int(days[0][2:4]) if days else 1
    if [int(x[2:4]) for x in days] != [(start - 1 + n) % 12 + 1 for n in range(12)]:
        warn.append("BLOQUANT : le dernier exercice n'a pas douze périodes mensuelles. Le programme calcule les périodes par mois : ne pas importer.")
    years = [param.get(f"BOOKYEAR{n}.LONGLABEL", "") for n in range(1, int(last or 0) + 1)]
    out["bookyear_start_month"] = start
    used = defaultdict(Counter)
    for r in inv:
        used[ROLE[r["DBKTYPE"]]][r["DBKCODE"]] += 1
    ids = {r["DBKID"]: r["DBKTYPE"] for p in sorted(folder.rglob("*")) if re.fullmatch(rf".*_dbk_0*{last}\.dbf", p.name, re.I)
           for r in reversed(read_dbf(p)[1]) if r["DBKID"] and r.get("DBKTYPE2") != "1"}  # journals of the last book year, the first of each type; not those of the invoicing module
    out["journals"] = {k: j for n, k in ROLE.items() if (j := top(Counter({x: c for x, c in used[k].items() if ids.get(x) == n})) or next((x for x, t in reversed(ids.items()) if t == n), None))}
    if absent := [k for k in ROLE.values() if k not in out["journals"]]:
        warn.append(f"Aucun journal de ce type dans le dernier exercice, à créer dans Winbooks et à compléter dans « journals » : {', '.join(absent)}.")
    seen = defaultdict(set)
    for r in inv:
        if r["DBKCODE"] in {*out["journals"].values(), *(known.get("journals") or {}).values()} and r["DOCNUMBER"].isdigit():
            seen[r["DBKCODE"], str(int(r["DATE"][:4]) - (int(r["DATE"][4:6]) < start))].add(r["DOCNUMBER"])
    out["last_numbers"] = {}
    for (j, y), ns in sorted(seen.items()):
        size = top(Counter(len(x) for x in ns if year_head(x, y)))
        dated = [x for x in ns if year_head(x, y) and len(x) == size]
        out["last_numbers"][f"{j}/{y}"] = max(dated) if len(dated) * 2 > len(ns) else max(ns, key=int)  # a stray number must not set the series

    # --- central accounts: the ones set in Winbooks (Dossier, Paramètres, Comptes centralisateurs)
    central = {r["CENTRALID"]: r["NUMBER"] for r in acf if r.get("TYPE") == "3" and r.get("CENTRALID")}
    accounts, notes = {}, []
    for k, default in CENTRAL.items():
        a = central.get(CENTRALID[k])
        if a:
            accounts[k] = a
        notes.append((k, a, f"compte centralisateur {CENTRALID[k]} de Winbooks" if a else f"pas de compte centralisateur {CENTRALID[k]} dans le dossier (habituel : {default})"))

    # --- one account per category: number and label must agree (612000 is office supplies in one chart and telephone in another)
    words = defaultdict(list)
    for a, label in chart.items():
        if a[:1] in "267":
            for k in keyword_concepts(label)[:1]:
                words[k].append(a)
    size, create = top(Counter(map(len, chart))) or 6, []
    for k, (label, default, *_) in C.items():
        same = {plain(label[:40]), plain(label.split(" (")[0])}
        a = next((x for x in sorted(chart) if x[:2] == default[:2] and plain(chart[x]) in same), default.ljust(size, "0"))
        if a in chart and (a in words[k] or plain(chart[a]) in same or a[:2] == "70"):
            accounts[k] = a
        guess = [x for x in words[k] if x != a and x[:2] == a[:2]][:4]
        if k not in accounts and len(a) == size and not guess:
            free = next((x for n in range(99) if (x := str(int(a) + n)) not in chart and x not in {y for y, _ in create}), None)
            create.append((free, label[:40].strip()))
        notes.append((k, accounts.get(k), label if k not in accounts else "", "possible : " + ", ".join(f"{x} {chart[x]}" for x in guess) if guess else ""))
    out["accounts"] = accounts = {**accounts, **(known.get("accounts") or {})}

    # --- VAT codes: kept only when the dossier's own table gives the right rate and the same return boxes as this program
    vat_codes, bad, rare = {}, [], []
    for use, side, t, nature, r, d, hb in uses():
        c = vat_code({"data_class": "synthetic"}, side, t, nature, r, d, hb)[1]
        if "/" in c:
            rare.append(c)
            vat_codes[c] = ""
            continue
        why = wrong(codes, c, side, t, nature, r, d)
        vat_codes[c] = "" if why else c  # empty = never used
        if why:
            bad.append((c, use, f"{r} %", why))
    good = [c for c, x in vat_codes.items() if x]
    out["vat_codes_checked"], out["vat_codes"] = False, vat_codes
    if not codes:
        warn.append("Table CODEVAT absente de la copie : aucun code TVA n'a pu être repris. La copier aussi (elle est parfois dans le dossier commun de Winbooks).")

    # --- third parties, with the accounts they were booked on
    back = defaultdict(list)
    for k in C:
        if k in accounts:
            back[accounts[k]].append(k)
    hist = defaultdict(Counter)
    for r in inv:
        if r["DOCTYPE"] == "3" and r["DOCORDER"] != "VAT" and r["DBKTYPE"] in "01" and len(back[r["ACCOUNTGL"]]) == 1:  # one account for several categories proves nothing
            hist[r["ACCOUNTRP"]][back[r["ACCOUNTGL"]][0]] += 1
    cards, no_vat, twice, keys = [], [], [], set()
    for r in csf:
        kind = {"1": "sale", "2": "purchase"}.get(r["TYPE"])
        if not kind or not r["NUMBER"]:
            continue
        country = r["COUNTRY"].upper() or "BE"
        v = norm_vat(r["VATNUMBER"] if re.match(r"[A-Za-z]{2}", r["VATNUMBER"]) else (country if r["VATNUMBER"] else "") + r["VATNUMBER"])
        if v and not vat_ok(v):
            warn.append(f"Fiche {r['NUMBER']} ({r['NAME1']}) : numéro de TVA incorrect {r['VATNUMBER']}.")
            v = None
        iban = re.sub(r"[^A-Z0-9]", "", r.get("IBANAUTO", "").upper())
        iban = iban if iban_ok(iban) else old_account(r["BNKACCNT"])
        s = {"kind": kind, "ref": r["NUMBER"], "name": r["NAME1"], "vat": v, "country": country, "iban": iban}
        if kind == "purchase":
            s["concepts"] = [k for k, _ in hist[r["NUMBER"]].most_common(3)]
        key = (kind, v or r["NAME1"].casefold())
        if key in keys:
            twice.append(f"{r['NUMBER']} {r['NAME1']}")
            continue
        keys.add(key)
        if not v and country == "BE" and kind == "purchase":
            no_vat.append(f"{r['NUMBER']} {r['NAME1']}")
        cards.append(s)
    out["suppliers"] = cards
    out["act_extra"], out["csf_extra"] = act_extra, csf_extra

    def table(rows):
        return "\n".join("  " + " | ".join(str(x if x not in (None, "") else "-") for x in r) for r in rows)
    report = f"""À VÉRIFIER PAR LE COMPTABLE : {name} ({vat})
Tout ce qui suit est une proposition tirée de la copie du dossier. Aucune pièce ne peut être validée tant que "vat_codes_checked" n'est pas true dans {cid}.json (case « vérifié par le comptable » dans Réglages).

1. ALERTES
{chr(10).join('  ' + w for w in warn) or '  aucune'}

2. À REMPLIR À L'ÉCRAN (bouton Réglages) OU DANS {cid}.json
  activity       activité de la société, en quelques mots
  car_vat_pct    % de TVA déductible sur les voitures (50 au plus)
  closed_until   dernier jour de la dernière période clôturée, par exemple "2026-09-30"

3. JOURNAUX, DERNIERS NUMÉROS, EXERCICE
  Journaux : {out['journals']}
  Derniers numéros : {out['last_numbers']}
  Exercices dans Winbooks : {', '.join(years)} (une facture d'un autre exercice ne pourra pas être importée)
  Premier mois de l'exercice : {start}
  Si quelqu'un continue d'encoder à la main dans les mêmes journaux, prévoir un journal réservé à ce programme, ou mettre ces numéros à jour avant chaque export.
  Après la création d'un journal ou d'un exercice dans Winbooks : rien à faire si la société est reliée à Winbooks ; sinon recopier le dossier et relancer cet outil avec --zip.

4. COMPTES CENTRAUX
{table([(k, a, chart.get(a, ''), n) for k, a, n in notes[:len(CENTRAL)]])}

5. UN COMPTE PAR CATÉGORIE (« - » = à choisir dans le plan comptable, dans Réglages ou dans « accounts », sinon ces pièces restent bloquées)
{table([(k, a, chart.get(a, n), x) for k, a, n, x in notes[len(CENTRAL):]])}

  Comptes que rien ne remplace dans ce plan : les créer dans Winbooks avec ce numéro et ce nom, recopier le dossier, puis relancer cet outil. Ils seront reconnus.
{table(create) or '  aucun'}

6. CODES TVA : {len(good)} codes repris. Pour chacun, le taux et les grilles de la déclaration ont été comparés avec la table de ce dossier (facture et note de crédit).
  Codes refusés (pièces bloquées) :
{table(bad) or '  aucun'}
  Cas rares pour lesquels Winbooks n'a pas de code standard (opération/nature/taux/part déductible), bloqués tant que « vat_codes » n'en donne pas :
  {', '.join(rare)}

7. FICHES : {sum(s['kind'] == 'purchase' for s in cards)} fournisseurs, {sum(s['kind'] == 'sale' for s in cards)} clients repris
  Fournisseurs belges sans numéro de TVA valable (à compléter dans Winbooks, sinon une seconde fiche sera proposée) : {len(no_vat)}
{chr(10).join('  ' + x for x in no_vat[:200])}
  Fiches en double, seule la première est utilisée : {len(twice)}
{chr(10).join('  ' + x for x in twice[:200])}
"""
    return out, report


def save_template(folder: Path, target: Path):
    from .package import template  # package uses this module
    out = target.with_name(f"{target.stem}_winbooks.zip")
    try:
        new = template(folder)
        out.with_suffix(".tmp").write_bytes(new)
        out.with_suffix(".tmp").replace(out)
        print(f"Créé : {out}")
    except ValueError as err:
        out.unlink(missing_ok=True)  # an old one would block every export of the new year
        print(f"Pas de zip pour le menu Dossier > Importer de Winbooks ({err}). ACT.TXT reste utilisable.")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("folder", type=Path)
    a.add_argument("id")
    a.add_argument("--data", type=Path, default=Path("data"))
    a.add_argument("--zip", action="store_true")
    o = a.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", o.id):
        sys.exit("Identifiant : lettres, chiffres, - et _ seulement.")
    if not o.folder.is_dir():
        sys.exit(f"Dossier introuvable : {o.folder}")
    target = o.data / "clients" / f"{o.id}.json"
    if o.zip:
        if not target.exists():
            sys.exit(f"{target} n'existe pas encore : lancer d'abord sans --zip.")
        param = {r["ID"].upper(): r["VALUE"] for r in read_dbf(find(o.folder, "PARAM") or sys.exit("Table PARAM introuvable."))[1]}
        if norm_vat("BE" + re.sub(r"\D", "", param.get("SOCVATNO", ""))) != norm_vat(json.loads(target.read_text(encoding="utf-8"))["vat"]):
            sys.exit(f"Ce dossier est celui d'une autre société ({param.get('SOCNAME', '')}).")
        return save_template(o.folder, target)
    if target.exists():
        sys.exit(f"{target} existe déjà : choisir un autre identifiant ou le déplacer d'abord.")
    client, report = connect(o.folder, o.id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(client, ensure_ascii=False, indent=1), encoding="utf-8")
    note = target.with_name(f"{o.id}_a_verifier.txt")
    note.write_text(report, encoding="utf-8")
    print(f"Créé : {target}\nÀ faire vérifier par le comptable : {note}")
    save_template(o.folder, target)


if __name__ == "__main__":
    main()
