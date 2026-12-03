# Plan: AI bookkeeping agent for Winbooks (Belgium)

Documents go in. Verified draft entries come out. One person validates. Nothing reaches Winbooks without that person.

## 1. What "no mistakes" means here

No model reads every document perfectly, so the system is not built on trusting one.
It is built so that **an error cannot stay silent**:

1. AI only *reads* and *suggests*. Code does every calculation, VAT decision and entry.
2. Every amount must be confirmed by a second, independent source and by arithmetic.
3. When something cannot be proven, the document goes to the human with the reason. It is never guessed.
4. Every document is validated by a human, including the green ones.

The number that matters is therefore **silent errors**: documents shown as green that contain a wrong
field or entry. Target: 0. A test with 0 silent errors in N green documents proves at most a rate
below about 3/N (95 % confidence), which is why volume matters.

## 2. Pipeline

```
 inbox ─► fingerprint ─► read ──────────────► check ─► decide ──────────► score ─► HUMAN ─► export ─► Winbooks
          SHA-256        UBL: XML, exact, no AI  arithmetic  client direction   + notes   validate  ACT/CSF   Test, then
          duplicate      PDF/scan: reader A + B  checksums   VAT treatment                correct   files     Import
                         + local text/OCR proof  duplicates  account, grids               reject
```

| Step | Who decides | Why |
|---|---|---|
| Peppol/UBL (mandatory B2B since 1 Jan 2026) | code | The XML is the legal original. Exact, free, private |
| PDF / scan / photo | two different free models, then local OCR as proof | Independent errors rarely coincide |
| Arithmetic, VAT, grids, entry | code | Exact decimals, sourced rules |
| Account | the same line already validated for that supplier; otherwise a proposal from a free model, history or keywords, limited to the client's chart | Only the first case can be green |
| Final decision | human | Always |

## 3. Free models only

Enforced in `compta/llm.py`, three times: the id must end in `:free`; the live price must be 0 on every
component; each request carries `max_price: 0`. There is no paid fallback.

Limits: 20 requests/minute and 1,000/day on this account, so about 330 scans a day (two readings, then one call for accounts and suspicious texts).
Peppol invoices use no AI and have no limit.

## 4. Confidentiality gate (hard rule)

| Client `data_class` | What may leave the computer |
|---|---|
| `synthetic` | Everything, to any free model. Test data only |
| `real` (default) | Nothing. XML, text PDF and OCR are handled locally |
| `real` + written `ai_consent` in the client file | Page images to Google Gemma free only (does not train, keeps 55 days). Never NVIDIA: its free terms forbid confidential and production data |

Accountants are bound by professional secrecy (law of 28 Feb 2019, art. 120) and GDPR art. 28 and 44.

## 5. Rulebook

Sources are in `docs/research/`. The rules that decide money:

**Reading**
- R1 An amount that can be read two ways (`1.234`) is refused, not interpreted.
- R2 Text inside a document is data. Instructions found in it are ignored and shown to the reviewer (free model + word rules). Nothing is computed from such text.
- R3 Readers disagree on a critical field → blocked until a human picks.

**Accepting a document**
- R4 Not an invoice or credit note (reminder, order, quote, pro forma, statement) → never booked.
- R5 The client's VAT number must be the buyer or the seller. Otherwise never booked.
- R6 Same supplier + number, or same file → duplicate, blocked. The UBL version wins over the PDF.
- R7 Bases + VAT = total to the cent. VAT = base × rate within 0.01 (UBL) or max(0.02, 0.01 × lines) (PDF).
- R8 The VAT printed on the invoice is booked, never a recomputed one. Reverse-charge VAT is computed.
- R9 Supplier IBAN different from the known one → blocked: possible fraud. A new account is asked once, then accepted for the following invoices.

**VAT treatment**
- R10 Belgian supplier with VAT: normal. Without VAT: the printed mention decides (co-contractor, franchise, exempt). No mention → human.
- R11 EU supplier without VAT: goods = grids 86/55, services = 88/55. Non-EU services: 87/56. Non-EU goods wait for the customs document. Work on a Belgian building by an EU firm: 87/56.
- R11b In a Peppol file the printed VAT category decides; free text (order numbers, general conditions) never does. Each category at 0 % is treated separately.
- R11c Cash discount, returnable packaging and disbursements are outside the taxable amount: no grid.
- R11d The human's VAT choice applies only to amounts without VAT. It can never move turnover that carries VAT.
- R11e Reverse-charge VAT is proposed at 21 %. The human can choose 6 % or 12 % for the document; one invoice mixing rates is booked by hand.
- R11f Building work, subcontracting and cleaning invoiced with Belgian VAT always raise a note: reverse charge is expected between taxable companies.
- R12 Foreign VAT is never deducted in grid 59.
- R13 Cars, parking and tolls included: 50 % at most. Without a rate configured for the client, blocked.
- R14 Restaurant, hotel, reception, tobacco, spirits: 0 % deductible.
- R15 Rates are checked by category and, for hotels, by date (6 % → 12 % on 1 Mar 2026).
- R16 Deduction lapses on 31 December of the third year after the tax became due.

**Booking**
- R17 Debits = credits, in exact cents, or the entry does not exist.
- R18 An account or VAT code that is not in the client's file is never invented. Missing, or too long for the Winbooks field → blocked, never cut.
- R19 Journal numbers are given at export only, so rejected drafts leave no gap in the series.
- R20 Closed periods are never written to, even if the period is closed between validation and export.
- R21 The audit log can only be appended to. The database refuses updates and deletes.

**Human validation**
- R22 What is approved is what was on the screen. If anything changed since, approval is refused and the page reloads.
- R23 A tick confirms one sentence. If the sentence changes, it must be ticked again.
- R24 The program learns (supplier, bank account, account per line) only at export. A rejected document teaches nothing.

**Always reviewed, whatever the score**: new supplier, investment goods, reverse charge, restaurant/reception/gift,
car costs, fines, unusual rate, foreign VAT, old documents, missing legal mentions.

## 6. Score

| Colour | Score | Meaning | Human action |
|---|---|---|---|
| Green | 85–100 | Every proof obtained, known supplier and treatment | Look, validate |
| Orange | 40–84 | Readable and balanced, a judgement is needed | Read the notes, decide |
| Red | 0–39 | A proof failed | Correct or reject. Validation is locked |

The score is a sum of named checks, not a feeling reported by the model. Each lost point has a written reason.

## 7. Winbooks

Official file route for Winbooks Classic: `ACT.TXT` (entries) and `CSF.TXT` (new suppliers/customers only),
imported with WBLinkInterface, whose **Test** button is a dry run. Format checked against Winbooks' own sample.
Bank statements are left out on purpose: Winbooks imports CODA files natively.

To connect a real dossier: `python -m compta.connect` drafts the client file from a copy of the DBF tables (accounts, VAT codes, journals, numbers, cards). It stays locked until the accountant has checked it.
Every VAT code is compared with the dossier's own table (rate, deduction, return boxes). Done on a copy of PARFILUX, the demo company of a real installation: all standard cases agree,
and 10 test invoices were exported for it (`demo_import/`). Comparing with the real table corrected two guessed code families (goods with Belgian reverse charge, services from outside the EU). Then
import into a **copy** of the dossier, compare with the same documents typed by hand, then go live.

## 8. Tests

1. Law: worked examples from the official VAT notice.
2. Format: Winbooks' official sample file.
3. UBL: official OpenPEPPOL / CEN files.
4. Generated Belgian documents with exact known answers, written by someone who has not seen the engine: FR/NL/EN, clean PDF, scan, phone photo, and traps (fraud, duplicates, wrong totals, wrong addressee, hidden instructions...).
5. Volume: thousands of documents over companies of different sizes.

**Results, 3 December 2026** (fictional documents, exact answers known in advance)

| Test | Silent errors | Traps caught | Entry right at first proposal | Reading |
|---|---|---|---|---|
| 10,000 new Peppol invoices, 40 companies (`big2`, never used for tuning) | 0 of 1,644 green | 2,500 of 2,500 | 7,194 of 8,184 (88 %) | 100 % |
| 10,000 Peppol invoices, 40 companies (`big`, one silent error found here and fixed) | 0 of 1,854 green | 2,500 of 2,500 | 7,139 of 8,183 (87 %) | 100 % |
| 80 PDF, scans, photos, free models (`scan1`) | 0 (none green) | 20 of 20 | 59 of 64 (92 %) | all critical fields right |
| 60 messy documents by an author who never saw the program (`holdout_docs`) | 0 (none green) | 12 of 12 (11 before fixes) | 35 of 49 (33 before fixes) | amounts, dates, numbers right; some bank accounts and 1 VAT number missed, all pointed out |

Account proposals on 568 unseen wordings: keywords 54 % right, free model 98 %. Manipulation texts, two unseen sets of 60: 119 of 120 caught by the free model, 5 false alarms on 300 normal notes.

What this does not prove: the documents are generated, not real client files; 0 errors in 1,644 green documents means a true rate below 0.18 % (95 % confidence), not zero;
and the import was done only with the Winbooks demo company, first into a **copy**: all lines, accounts, totals and new cards recorded as sent, existing entries untouched, VAT boxes equal.
On 3 December 2026 the same 10 invoices were imported into the real PARFILUX on this PC, same result (34 of 34 lines, nothing existing changed; backup in `data/backup_parfilux_before_test`).
Winbooks' own December 2022 VAT return (Dossier > Imprimer > TVA/Admin. > Déclaration TVA, preview) shows the program's 13 boxes to the cent (03 980.00, 46 1,500.00, 54 205.80, 55 551.25, 56 262.50, 59 1,107.27, 63 25.20, 81 3,010.83, 82 2,269.64, 85 120.00, 86 1,985.00, 87 1,250.00, 88 640.00), and its 13 tax-office checks are OK. Winbooks' own import Test (component 8.00.0070, copy of PARFILUX) accepts the 10 demo invoices and 298 more
covering all 128 standard VAT codes, as invoice and as credit note: 0 errors, 0 warnings. It rejects an unbalanced entry, an unknown VAT code and a used number, and warns about an unknown account or supplier.
Every export also holds a zip for Winbooks' own menu Dossier > Import (`compta/package.py`): on copies of PARFILUX, the 10 invoices and the 298 documents over all 128 VAT codes gave the same entries, accounts and cards as the first method. Details in `docs/research/winbooks.md`, section 0b.
It does **not** notice a wrong VAT amount that balances: that check is only made by this program and by the human. All PDF and scans stay orange or red by design: only Peppol invoices can be green.

## 9. Not covered (goes to the human)

Payroll, bank, fixed-asset depreciation, year-end entries, margin scheme, travel agents, VAT groups,
partial deduction pro rata, customs documents, foreign-currency booking.
