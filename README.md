# Compta Winbooks

Reads purchase and sales invoices, prepares the Belgian entries and VAT, and leaves one job to a person: the final check.
Validated documents are exported as Winbooks Classic import files. Only free OpenRouter models are used.

Design and rules: [docs/PLAN.md](docs/PLAN.md). Legal and technical sources: `docs/research/`.

![The review screen, with fictional data](docs/ecran.jpg)

## How it works

1. **Add invoices**: Peppol XML, PDF, scan or photo. Use the button, drag them into the window, or drop them in `data/inbox/<client id>/`.
2. **Check**: each invoice has a score, a colour and a list of things to know. Correct if needed, then press Valider.
3. **Export to Winbooks**: one zip file, imported with the menu Dossier > Importer.

The full guide, in French, is in the program (button **Guide**).

## Start

Needs Windows, Python 3.11 or newer, and a free OpenRouter key for PDF and scans.

1. Create a file `.env` next to this one with the line `OPENROUTER_API_KEY=...`. It is never sent to git.
2. Double-click `demarrer.bat`. It installs what is missing, starts the program and opens http://127.0.0.1:8765.

Without the launcher:

```powershell
python -m pip install -r requirements.txt
```

```powershell
python -m compta.app
```

To try it on fictional companies (they are read with the free models, so about 20 seconds per scan):

```powershell
python -m tests.testgen data/essai 40 --seed 5 --clients 3
```

```powershell
Rename-Item data/essai/docs inbox
```

```powershell
python -m compta.app data/essai
```

## What the person sees

- A score, a colour, and one sentence per thing to know. Red ticks must be confirmed one by one.
- **Green means**: known supplier, known bank account, and the same line text already validated for that supplier. A new dossier therefore starts orange and turns green as lines are validated and exported.
- Accounts proposed by the AI are always marked "à confirmer". The AI can never turn a document green.
- Missing VAT rates or lines can be typed in ("Ajouter un taux", "Corriger ou répartir les lignes").
- Reverse charge is computed at 21 %. For food, books and other 6 % or 12 % goods, choose the rate under "Traitement TVA".

## Connect a Winbooks company

1. New company: create it in Winbooks first, with its VAT number, its book year (twelve months) and the standard chart of accounts.
2. Close Winbooks and **copy** the company's folder, for example `C:\winbooks\Data\Dupont`, to another place. The copy is only read, and nothing leaves the computer.
3. Let the program prepare the client file from it: name, VAT number, book year, journals, last numbers, central accounts, VAT codes, every supplier with the accounts it is usually booked on.

```powershell
python -m compta.connect "C:/copie/Dupont" dupont
```

4. Read `data/clients/dupont_a_verifier.txt` with the accountant. Winbooks' standard chart has almost no detailed expense accounts (61...): the file lists the ones to create, with a number and a name. Create them in Winbooks, copy the folder again, delete `data/clients/dupont.json`, run step 3 again: they are then recognised.
5. Fill in the car percentage, the activity and the closed period in `data/clients/dupont.json`, then set `vat_codes_checked` to `true`. Until then every document stays blocked.
6. Start the program, validate a few invoices, export.
7. Open a **copy** of the company in Winbooks, menu Dossier > Importer, choose the `.zip` of the exported folder (copying it to `C:\winbooks\Export` first makes it easy to find), press **Tester**, then **Importer** if the list is empty. Then compare with the same invoices typed by hand.

Winbooks' messages in that list: "écritures existent déjà" = this batch is already in, stop. "Le nom du dossier est différent" = wrong company, stop. "Rupture de numérotation" = a late invoice in an earlier month, or numbers that do not follow: choose Accepter only for a late invoice. Anything else: ask the accountant.

After creating a journal or a book year in Winbooks, or changing the name or options of a purchase or sales journal, copy the company's folder again and run this (the import gives the journals the name and options of the last copy):

```powershell
python -m compta.connect "C:/copie/Dupont" dupont --zip
```

Winbooks' help says the menu needs a licence with the "import/export" module. `ACT.TXT` and `CSF.TXT` in the same folder are the same entries for WBLinkInterface or the API: import a batch one way only. Dossiers with more than nine book years, or whose last one is not twelve months, get no zip.

VAT codes are compared with the company's own VAT table: rate, deduction and the boxes of the VAT return, for invoices and credit notes. A code that differs is not used.

One export holds one book year, the oldest first. Press export again for the next year, and open that year in Winbooks before importing it.

### First import test, on Winbooks' demo company

`demo_import/` holds 10 fictional invoices for PARFILUX, dated December 2022 (the demo only has 2021 and 2022): purchases at 21 %, a car cost at 50 %, EU goods, EU services, reverse charge, a credit note, a new supplier, two sales. Import this folder with WBLinkInterface into PARFILUX, book year 2022, starting with **Test**. Import it only once.

`factures_test/` holds 9 other fictional supplier invoices for PARFILUX (7 Peppol XML, 2 PDF, December 2022), to go through the whole flow: add, check, export, import. They need a client file made from PARFILUX with `compta.connect`.

Winbooks' own Test can also be run from here, without WBLinkInterface (Winbooks closed). It works on a temporary copy of the company; with `-importIntoCopy` at the end it also imports into that copy:

```powershell
C:\Windows\SysWOW64\WindowsPowerShell1.0\powershell.exe -ExecutionPolicy Bypass -File tests\winbooks_test.ps1 demo_import
```

SQL dossiers have no DBF files: the client file is then written by hand, as below.

What `data/clients/<id>.json` contains:

```json
{
  "id": "dupont", "name": "Dupont SRL", "vat": "BE0123456789",
  "data_class": "real", "regime": "normal", "activity": "construction",
  "car_vat_pct": 35, "closed_until": "2026-09-30", "bookyear_start_month": 1,
  "journals": {"purchase": "ACHATS", "purchase_cn": "NCACH", "sale": "VENTES", "sale_cn": "NCVEN"},
  "last_numbers": {"ACHATS/2026": "20260412"},
  "accounts": {"supplier": "440000", "customer": "400000", "vat_in": "411000", "vat_out": "451000", "vat_rc": "451300",
               "vat_ic": "451100", "vat_report": "451500", "vat_nonded": "640120", "fuel": "615200", "telecom": "612300"},
  "vat_codes_checked": true,
  "vat_codes": {"112104": "112104", "122304": "122304", "EUG/3/21/0.5": "..."},
  "suppliers": [{"vat": "BE0987654321", "name": "Garage X", "iban": "BE...", "concept": "repair_car", "ref": "GARAGE"}]
}
```

- `accounts`: one entry per category used (list in `compta/engine.py`, table `C`). A category without an account blocks the document; nothing is invented. Parking and tolls have their own category `car_other`, because their VAT is capped like other car costs. Winbooks limits: 8 characters for an account, 6 for a journal or VAT code, 10 for a supplier reference.
- `vat_codes`: the Winbooks internal codes this dossier may use, `"standard code": "code in this dossier"`. An empty value is never used. The few cases without a standard code have a key `<treatment>/<nature>/<rate>/<deductible share>`, for example `EUG/3/21/0.5` for a car bought in another EU country (nature: 1 goods, 2 services, 3 investments). The screen names the exact key that is missing.
- `suppliers`: existing cards, with their Winbooks reference in `ref`. **List every existing card**, because importing a card that already exists replaces it in Winbooks.
- `last_numbers`: the last number used in each journal, exactly as Winbooks shows it. The program continues from there. If people keep typing in the same journal, use a separate journal.
- `act_extra`, `csf_extra`: values for the optional columns this dossier adds to the entry and card files.
- `ai_consent`: `{"date": "2026-12-02", "signed_by": "...", "provider": "google-gemma-free"}` only with the client's written agreement. Without it, PDF and scans stay on this computer. Peppol files never need AI.

## Test

```powershell
python -m pytest tests -q
```

```powershell
python -m tests.testgen data/test 200 --seed 7 --clients 5
```

```powershell
python -m tests.evaluate data/test
```

`--no-ai` measures the offline part only. The line to look at is `ERREURS SILENCIEUSES`: it must be 0.
`python -m tests.holdout_words -v` measures account proposals by keywords on wordings the program was not built on.

Measured results: [docs/PLAN.md](docs/PLAN.md), section 8.
