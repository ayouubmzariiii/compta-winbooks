# Compta Winbooks

## [⬇ Download the Windows installer (.exe)](https://github.com/ayouubmzariiii/compta-winbooks/releases/latest/download/ComptaWinbooks-Installer.exe)

Reads purchase and sales invoices, prepares the Belgian entries and VAT, and leaves one job to a person: the final check.
Validated documents are exported as Winbooks Classic import files. Only free OpenRouter models are used.

Design and rules: [docs/PLAN.md](docs/PLAN.md). Legal and technical sources: `docs/research/`.

![The review screen, with fictional data](docs/ecran.jpg)

## How it works

1. **Add invoices**: Peppol XML, PDF, scan or photo. Use the button, drag them into the window, or drop them in `data/inbox/<client id>/`.
2. **Check**: each invoice has a score, a colour and a list of things to know. Correct if needed, then press Valider.
3. **Export to Winbooks**: one zip file, imported with the menu Dossier > Importer.

The full guide, in French, is in the program (button **Guide**).

## Three ways to use it

1. **On one computer**: the Windows program, next to Winbooks.
2. **Website, by hand**: send the Winbooks folder from the browser, download the zip. Nothing to install.
3. **Website + Windows program**, for a team: the program on the Winbooks computer creates the organization, its address and an access for each person, keeps the website up to date and brings the exports back.

The program and the website both ask which one at the start. On the website it can be changed per company.

## Install on a Windows computer

Download `ComptaWinbooks-Installer.exe` from the [releases](../../releases/latest) and open it. No administrator rights needed. It adds the program to the Start menu, with an icon on the desktop and a start with Windows if you tick them. Close the window and it keeps running next to the clock, to follow Winbooks; **Quitter** is in that icon's menu.

The installer is not signed, so Windows may say that it protected your computer: More info, Run anyway.

Then everything is on screen: **Réglages** adds the company found in Winbooks, and takes the free OpenRouter key. Data is in `%LOCALAPPDATA%\Compta Winbooks`; removing the program leaves it there.

When a newer release is on GitHub, the program shows **Mettre à jour** (or Réglages, *Ce programme*): it downloads the installer, checks it against the SHA-256 that GitHub announces, closes, installs and opens again. Versions up to 1.0.3 do not have this button: install the next one by hand, once.

A new version: push a tag (`v1.0.1`). GitHub builds the installer, installs it on a clean Windows, reads a PDF and a scan with it, and publishes it.

## On a server, for several people

```
cd deploy/server
docker compose --profile caddy up -d --build
```

The domain must point to the server. Write the domain and the first account in `deploy/server/.env` first (see the top of `docker-compose.yml`). Caddy obtains the https certificate. That first person gives access to the others in **Réglages**.

When the server already has nginx (first disable the old site that uses this domain: remove its link in `/etc/nginx/sites-enabled/`), leave out `--profile caddy`, then:

```
sudo cp nginx.conf /etc/nginx/sites-available/miwa.ink
sudo ln -s /etc/nginx/sites-available/miwa.ink /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d miwa.ink
```

Inside an office network, without a domain, on any computer with Python:

```powershell
python -m compta.app data --url http://192.168.1.20:8765
```

Plain http is refused for an address on the internet: passwords would be readable.

**Nothing to install on the Winbooks computer:** on the website, *Choisir le dossier Winbooks* sends the tables of one company (read, then deleted from the server), the export downloads its zip, and **Actualiser** sends the tables again after each import. The steps are in the website's guide.

**Or automatically.** Install the Windows program on the computer that has Winbooks, choose *À plusieurs, sur le site* and give the organization a name. It gets its own address, such as `https://miwa.ink/fiduciaire-dupont`, and the companies of that computer are copied there, with the invoices not exported yet. The program calls the server every four seconds (no port to open in the office), sends what changed in Winbooks, and puts the exports in `C:\winbooks\Export`; its page **Exports** shows which are imported, and can cancel the last one. If that computer is off, checking goes on but exporting waits, because the last numbers could be old.

**Who gets in.** In the program, page **Personnes**: a name and a password for each person, to hand over with the address. They sign in from any browser, also from the main address, and arrive in their organization. They can change their password there. The computer that created the organization is trusted by the website, so whoever can use that Windows session can give and remove access: lock it. To link another computer, or the same one again, use *J'ai déjà une organisation* with the account of a person in charge.

**Several organizations on one server.** Each has its own folder and database (`data/orgs/<id>`), and sees only its own people, companies and invoices. Anyone with the program can create one on your server: at most 3 per day from one address, 200 in all. `COMPTA_ORGS=0` closes this. They all use the server's OpenRouter key, so they share its daily limit.

What goes to the server: account numbers and names, supplier and customer cards with their bank accounts, last numbers, and number, date, total and comment of the invoices already booked. Not the bank journal, balances or ledger. Every person with access sees every company of their organization. Back up the `data` volume.

## Start from the source

Needs Windows, Python 3.11 or newer.

1. Double-click `demarrer.bat`. It installs what is missing, starts the program and opens http://127.0.0.1:8765.
2. Put the OpenRouter key in **Réglages**, or in a file `.env` next to this one: `OPENROUTER_API_KEY=...`. It is never sent to git.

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
2. **Réglages**: companies found in `C:\winbooks\Data` are listed, press **Ajouter**. The client file is prepared from Winbooks (only read): name, VAT number, book year, journals, last numbers, central accounts, VAT codes, every supplier with the accounts it is usually booked on.
3. Read the report with the accountant. Winbooks' standard chart has almost no detailed expense accounts (61...): the report lists the ones to create, with a number and a name. Create them in Winbooks, press **Actualiser**, and choose them in "Compte de chaque catégorie".
4. Fill in the activity, the car percentage and the closed period, then tick **Vérifié par le comptable**. Until then every document stays blocked.
5. Validate a few invoices, export.
6. Open a **copy** of the company in Winbooks, menu Dossier > Importer, choose the `.zip` of the exported folder (copying it to `C:\winbooks\Export` first makes it easy to find), press **Tester**, then **Importer** if the list is empty. Then compare with the same invoices typed by hand.

Winbooks' messages in that list: "écritures existent déjà" = this batch is already in, stop. "Le nom du dossier est différent" = wrong company, stop. "Rupture de numérotation" = a late invoice in an earlier month, or numbers that do not follow: choose Accepter only for a late invoice. Anything else: ask the accountant.

### Stay in step with Winbooks

A company added in Réglages follows Winbooks from the start; for one made by hand, press **Relier à Winbooks** once. The program reads the live folder (read only, Winbooks may stay open): usable accounts, cards, last numbers, invoices already booked, journals and book years. It reads again after every change, before every export, and when you press **Actualiser**. An account that Winbooks does not have is blocked, an invoice already typed in Winbooks is shown as a duplicate, and an export that was never imported can be cancelled.

All of it stays in the local database. The only thing a model ever receives from it is the usual category of a supplier ("advertising"), and only when AI is allowed for that company.

Without this link: after creating a journal or a book year in Winbooks, or changing the name or options of a purchase or sales journal, copy the company's folder again and run this (the import gives the journals the name and options of the last copy):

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

The same client file can be made from a copy of the folder, without the screen: `python -m compta.connect "C:/copie/Dupont" dupont`.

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
