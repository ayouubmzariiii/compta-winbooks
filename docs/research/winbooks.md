# Research: winbooks (2026-12-02)

# Winbooks integration specification (researched 2026-12-02)

Status tags: **[P]** official page or official sample file, **[S]** third party, **[U]** unverified or inferred. Untagged items in a section inherit the tag in its heading.
Doc base: `W = https://help-winbooks.atlassian.net/wiki`.

## 0. Choose the route

| Product | Automated posting route | Dry run |
|---|---|---|
| Classic, local machine | Files + `WinbooksOfficeApi.dll` (COM). Needs API module | `Import.Test` |
| Classic, no API module | Same files + WBLinkInterface.exe, run by a person | TEST button |
| Classic SQL | `WblinkinterfaceNet8.exe`, from 8.07.060 [S] | check on site |
| Winbooks on Web (WoW) | REST `GLTransHeader`, or CSV import | none documented; validate locally |
| Virtual Invoice / Connect | document transport only; a person still encodes | n/a |

Not usable for invoices: Classic Excel import (thirds, accounts, OD up to 999 lines without VAT, fixed assets) [P]. The fiduciary ZIP is Winbooks-to-Winbooks and unavailable in SQL [P]. Do not write directly to the tables [S]. CODA has its own native module, so prefer it for bank statements [P].

Recommended design: one neutral journal-entry model, one writer per product. Build the Classic writer first only if the user confirms Classic.

---

## 0b. Confirmed on a real installation (2026-12-03, Winbooks 8.00.0070, demo company PARFILUX) [P]

- The first 38 columns of ACT and CSF are exactly the ones below. PARFILUX adds DISCDATE, DISCAMOUNT to ACT and 11 columns to CSF.
- `<DOSSIER>_CodeVat.dbf` holds every VAT code with its rate, deduction type and return boxes (BASE_INV, TAX_INV, BASE_CN, TAX_CN) and, for partly deductible codes, the linked non-deductible code (CODEND). The program's 130+ cases are compared with it in `tests/test_connect.py`.
- Digits of a purchase code: 1, zone (1 Belgium, 2 EU, 3 outside), nature (1 = 81, 2 = 82, 3 = 83), kind, rate (02, 03, 04). The kind is **not** regular (goods with Belgian reverse charge 1114.., services 1123..; EU services 1223..; services from outside the EU 1323.., while 1321.. is postponed import VAT, box 57). Table `BUY` in `compta/engine.py`.
- `<DOSSIER>_ACF.DBF`, column CENTRALID: S1 suppliers, C1 customers, V01 VAT to recover, V03 VAT due, V04 EU, V05 postponed / outside the EU, V08 Belgian reverse charge, V09 non-deductible.
- `<DOSSIER>_param.dbf`: name, VAT number, book years and their periods. `<DOSSIER>_dbk_NN.dbf`: journals of book year NN; DBKTYPE2 = 1 is kept for the invoicing module.
- An import goes into the one open book year (manual, field BOOKYEAR).
- The same number can mean another account in another chart (612000 is the mobile phone in PARFILUX), so number and label must agree.
- **Dossier > Import works with a zip we make** (`compta/package.py`, written at every export). Tried 3 Dec 2026 on copies of Parfilux, without WBLinkInterface or API module:
  - 10 invoices: all 151 tables identical to the API import, except Winbooks' own logbook. 298 invoices and credit notes over all 128 VAT codes: entries, accounts and cards identical.
  - Its "Tester" refuses (fatal) an unbalanced entry and a closed period, and blocks on an unknown account or journal, entries that already exist, and a gap in the numbering (can be accepted: a late invoice in an earlier month). It asks for confirmation when the company name differs.
  - The zip comment must end `...@12@ Make by XCeedZip`. Without the last `@`, the last journal is not recognised as already imported and is **booked twice without a word**.
  - Rows are stored as they come: BOOKYEAR, ISPOSITIVE, OPCODE=FIXED on VAT lines and VATTAX on line 001 have to be filled in.
  - The zip also changes settings: periods given in [CLOSEDPER] get closed (we send -1, which leaves closed periods closed), and DBK.DBF replaces the name and options of the journals without a word (cannot be left out: "journal inconnu").
  - The empty tables have the same columns as the dossier's own tables, so `python -m compta.connect` prepares them: no export by hand needed.
  - The help says this menu needs a licence with the "import/export" module. Only one company and one book year were tried; names with a comma or an "@" are sent without them, so Winbooks may then ask about the company name.
  - With Windows' UTF-8 option, Winbooks' own Dossier > Export damages cards with accents (JORQUIN is shifted in csf.dbf; the dossier itself is fine).
- WinbooksOfficeApi.dll 8.00.0070 **is** installed and registered (32-bit, `C:\Windows\SysWOW64`). WBLinkInterface is an optional feature of the same setup file ("winbooks-classic-and-virtualinvoice 800 setup.exe"), not selected here (SetupLog). Winbooks.exe is 8.00.0070; the "7.00" in Windows' program list is wrong.
- The component in the free version: no Winbooks.ini; `SetPath` = folder holding `Data\Parfilux`, `Init` answers 3, then Login("SYSTEM", ""), OpenDossier and OpenBookYear work. Counts are methods: `FatalErrors.Count()`. Script: `tests/winbooks_test.ps1`.
- On a PC with Windows' "Unicode UTF-8" option (code page 65001) the import replaces every accented letter by garbage. The export then writes text without accents (`NO_ACCENTS` in `compta/winbooks.py`).
- Official downloads, updates up to 8.09: https://www.exact.com/befr/entreprises/exact-winbooks/telechargements

## 1. Classic file import

### 1.1 Files [P]
One directory, exact names: `ACT.txt` (entries), optional `CSF` (thirds), `ACF` (general accounts), `ANT` (analytical entries), `ANF`, `DBK` (journals), `CURRENCY`, `TABLES`, `ZIPCODE`. A CSF-only or ACF-only import is allowed.

### 1.2 TXT syntax [P]
- ANSI, not Unicode. Use cp1252 (the sample DBF codepage byte is 0x03). Comma separator, CRLF, **no header**.
- C fields in double quotes; N, D, L fields unquoted. Dates `YYYYMMDD`; empty date = 4 spaces in the sample. Decimal point. Logicals `T`/`F`.
- Sample writes 3 decimals, but only 2 may be significant (`DEC_ERR`).
- Replace `"` in text, transliterate characters absent from cp1252, remove CR/LF, truncate to field length.
- The CSV variant is unquoted, so a comma inside text breaks it. **Use TXT.**

### 1.3 ACT: 38 base fields in order [P]

| # | Field | Type | Rule |
|---|---|---|---|
| 1 | DOCTYPE | C1 | Mandatory. 1 customer, 2 supplier, 3 general, 4 base of a 0% VAT code |
| 2 | DBKCODE | C6 | Mandatory. Journal code |
| 3 | DBKTYPE | C1 | 0 purchase, 1 purchase CN, 2 sale, 3 sale CN, 4 financial, 5 OD |
| 4 | DOCNUMBER | C8 | Mandatory. Digits, left-aligned |
| 5 | DOCORDER | C3 | 001, 002...; `VAT` for VAT lines; 998/999 financial counterparts |
| 6 | OPCODE | C5 | Leave blank (Winbooks writes MAIN, FIXED, VATFO...) |
| 7 | ACCOUNTGL | C8 | Mandatory on non-VAT type 3. Auto-filled on types 1/2 and VAT lines |
| 8 | ACCOUNTRP | C10 | Third reference. Mandatory on types 1/2 |
| 9 | BOOKYEAR | C1 | 1-9, auto |
| 10 | PERIOD | C2 | 00 opening, 01-12..., 99 closing. Blank = default period |
| 11 | DATE | D8 | Blank = DATEDOC |
| 12 | DATEDOC | D8 | Mandatory, same on every line of the document |
| 13 | DUEDATE | D8 | |
| 14 | COMMENT | C40 | |
| 15 | COMMENTEXT | C35 | Purchases: payment / structured communication |
| 16 | AMOUNT | N17.3 | Legacy BEF. 0 for EUR |
| 17 | AMOUNTEUR | N17.3 | Mandatory. Debit +, credit -. Non-zero on types 1-3. Document sum = 0 |
| 18 | VATBASE | N17.3 | See 1.4 |
| 19 | VATCODE | C6 | On VAT and type 4 lines. Internal 6-digit code; user codes such as `21` are converted |
| 20 | CURRAMOUNT | N17.3 | Foreign currency amount |
| 21 | CURRCODE | C3 | Blank for EUR |
| 22 | CUREURBASE | N17.3 | |
| 23 | VATTAX | N17.3 | Auto |
| 24 | VATIMPUT | C6 | Internal VAT code on base lines. Optional BE, mandatory LU |
| 25 | CURRATE | N12.5 | Sample: EUR amount x rate = currency amount |
| 26 | REMINDLEV | N1 | |
| 27 | MATCHNO | C8 | |
| 28 | OLDDATE | D8 | |
| 29 | ISMATCHED | L1 | F |
| 30 | ISLOCKED | L1 | F |
| 31 | ISIMPORTED | L1 | F |
| 32 | ISPOSITIVE | L1 | Docs: always F. Sample: mostly T |
| 33 | ISTEMP | L1 | F |
| 34 | MEMOTYPE | C1 | |
| 35 | ISDOC | L1 | F |
| 36 | DOCSTATUS | C1 | 1 ignore in reminders/payments, 2 paid |
| 37 | DICFROM | C16 | |
| 38 | CODAKEY | C3 | |

Optional trailing fields, order depends on activation order in the dossier: WOW C1, QUANTITY N10.3, DISCDATE D8, DISCAMOUNT N17.3, DATESTAMP D8, TIMESTAMP C8, USERNAME C15. **At setup, read the header of the real `<DOSSIER>_ACT.DBF` and generate that column list.** A different field count is fatal `ACC_FLD`; shorter files used by some exporters are [U].

### 1.4 Document structures and signs [P, derived from the official ACT.TXT]

| Line | Purchase (0) | Purchase CN (1) | Sale (2) | Sale CN (3) |
|---|---|---|---|---|
| Third: AMOUNTEUR | type 2, -total | +total | type 1, +total | -total |
| Third: VATBASE | +net | -net | +net | -net |
| Cost/revenue (type 3): AMOUNTEUR | +net | -net | -net | +net |
| VAT (type 3, DOCORDER `VAT`): AMOUNTEUR | +VAT | -VAT | -VAT | +VAT |
| VAT line: VATBASE | +base | **+base** | +base | **+base** |

Rules:
- Base lines carry VATIMPUT. VAT lines carry VATCODE. One VAT line per VAT code.
- **0% / exempt / exempt with base:** no VAT line; add type 4, ACCOUNTGL empty, AMOUNTEUR 0, VATBASE = base, VATCODE = code.
- The third line's VATBASE excludes codes outside turnover (seen: 244100 packaging, 144300 private/exempt).
- VATTAX on the third line: ACT.TXT has negative on purchases, positive on sales; an Annex 2 purchase row has it positive. Documented as auto-computed: leave blank, then verify.
- Central accounts (440000, 411100, 451100...) are dossier-specific. Let Winbooks fill them or read them from the dossier.

**Cocontractant purchase (reverse charge, 21% deductible), net 425.06:**

| DOCTYPE | DOCORDER | ACCOUNTGL | AMOUNTEUR | VATBASE | VATCODE | VATIMPUT |
|---|---|---|---|---|---|---|
| 2 | 001 | 440000 | -425.06 | 425.06 | | |
| 3 | 002 | 611200 | 425.06 | 0 | | 112304 |
| 3 | VAT | 411100 | 89.26 | 425.06 | 112304 | |
| 3 | VAT | 451300 | -89.26 | 0 | (empty) | |

Omitting the second VAT line is fatal `VAT_LIN`.

**Intra-EU goods purchase 6%, net 6500:** 440000 -6500; 600400 +6500; VAT 411100 +390 base 6500 code 121102; VAT 451810 -390, no code.

**Partially deductible 21% (car, 50%):** 440000 -283.00; 614700 +233.88 VATIMPUT 112504; 411100 +24.56 base 233.88 VATCODE 112504 COMMENTEXT `VATNDED=49.12`; 640120 +24.56 base 0 VATCODE 112204 COMMENTEXT `VATSHOW=NO`.

**VAT-only invoice:** code 111100; 440000 -33.60 base 0; 411100 +33.60.

**Bank / cash (4):** one line per movement. Customer receipt: type 1, 400000, -amount. Supplier payment: type 2, 440000, +amount. Other: type 3. No VATBASE/VATCODE. The official text samples contain no 55xxxx counterpart; Winbooks appears to create the 998/999 lines [U, test it]. Cocontractant codes are not allowed in OD/financial documents.

**OD (5):** type 1/2/3 lines, DOCORDER 001..., sum 0.

### 1.5 Official sample rows [P]
```
"1","VENTES","2","20100001","001","","400000","DUPONT","1","01",20100121,20100121,20100121,"VENTE D'un seule marchandise A","",0.000,1210.000,1000.000,"",0.000,"",0.000,210.000,"",0.00000,0,"10000005",20100121,T,F,F,T,F," ",F," ","",""
"3","VENTES","2","20100001","002","","700000","DUPONT","1","01",20100121,20100121,20100121,"SPRL DUPONT","",0.000,-1000.000,0.000,"",0.000,"",0.000,0.000,"211400",0.00000,0,"",    ,F,F,F,T,F," ",F," ","",""
"3","VENTES","2","20100001","VAT","FIXED","451100","DUPONT","1","01",20100121,20100121,20100121,"VENTE D'un seule marchandise A","",0.000,-210.000,1000.000,"211400",0.000,"",0.000,0.000,"",0.00000,0,"",    ,F,F,F,T,F," ",F," ","",""
"4","ACHATS","0","20100035","VAT","FIXED","","SECRETARIA","1","01",20100125,20100125,20100125,"FACTURE DU SECRETARIAT SOCIAL","",0.000,0.000,2258.500,"144300",0.000,"",0.000,0.000,"",0.00000,0,"",    ,F,F,F,T,F," ",F," ","",""
```
(The first row is already matched; for a new invoice leave MATCHNO and OLDDATE empty and ISMATCHED F.)

Minimal purchase, auto fields blank (Annex 2 / PDF mirror, unquoted, padding removed):
```
2,ACHATS,,248,,,440000,300296,,02,20070208,20070208,20070208,292040159167,,0,-10.250,8.470,,,,,1.780,,,,,,,,,,,,,,,
3,ACHATS,,248,,,600401,300296,,02,20070208,20070208,20070208,BRICO PLAN-IT,,0,8.470,,,,,,,111104,,,,,,,,,,,,,,
3,ACHATS,,248,,,411100,300296,,02,20070208,20070208,20070208,292040159167,,0,1.780,8.470,111104,,,,,,,,,,,,,,,,,,,
```
Minimal bank line:
```
1,ING,,9,,,400000,100539,,03,20070305,20070305,20070305,,,0,-186.670,0.000,,,,,0.000,,,,,,,,,,,,,,,
```
The complete official samples (88 documents; good golden fixtures) are at `W/download/attachments/3211402/ACT.TXT`, `ACTcsv.TXT`, `ACT.DBF`, `ACT.SDF`.

### 1.6 CSF: customers and suppliers, in order [P]
NUMBER C10, TYPE C1 (1 customer, 2 supplier), NAME1 C40, NAME2 C40, CIVNAME1 C6, CIVNAME2 C6, ADRESS1 C40, ADRESS2 C40, VATCAT C1 (1 liable, 2 exempt, 3 non-liable, 0 unknown), COUNTRY C2, VATNUMBER C17, PAYCODE C4, TELNUMBER C20, FAXNUMBER C20, BNKACCNT C14, ZIPCODE C10, CITY C30, DEFLTPOST C10, LANG C1, CATEGORY C5, CENTRAL C8, VATCODE C10, CURRENCY C3, LASTREMLEV C1, LASTREMDAT D8, TOTDEB1, TOTCRE1, TOTDEBTMP1, TOTCRETMP1, TOTDEB2, TOTCRE2, TOTDEBTMP2, TOTCRETMP2 (N17.3, leave empty), ISLOCKED L, MEMOTYPE C1, ISDOC L, F28150 C1, WBMODIFIED L.

Then dossier-dependent (read the DBF header): WOW C1, DISCPRCT N4.2, DISCTIME N2, EMAIL C30/C60, REG28150 C30, PAYLOCKED L, TOAPPROVE L, EREMINDERS C60, IBANAUTO C34, BICAUTO C11, STATUS281 L, SECNAME281 C40, FIRNAME281 C40, NUM281 C20, ZONn, INVISIBLE L, INTRASTAT C10, DATESTAMP, TIMESTAMP, USERNAME.

- Belgian VATNUMBER: `0999.999.999`, dots, no `BE`. Check digit validated when COUNTRY is BE or empty. If filled, VATCAT must be 1.
- NUMBER: letters and digits only (`CAR_ERR`, `CAR_SPA`).
- **Danger:** importing an existing card replaces it entirely, except fields excluded with WBLinker's "To Exclude". Send only new thirds.

### 1.7 ACF: general accounts, in order [P]
TYPE C1 (3 account, 9 title), NUMBER C8, NAME11 C40, NAME21 C40, NAME12 C40, NAME22 C40, ISINBY1 L, ISINBY2 L, CATEGORY C5, DEBCREDFLT C1, ISTOMATCH L, CENTRALID C7, ISLOCKED L, ISPRINTSUM L, VATCODE C10, CURRENCY C3, CNCYONLY L, TOTDEB1, TOTCRE1, TOTDEBTMP1, TOTCRETMP1, TOTDEB2, TOTCRE2, TOTDEBTMP2, TOTCRETMP2, TOTCUR1, TOTCUR2 (N17.3), MEMOTYPE C1, ISDOC L, ISANALYT C10, ACCBILDB C8, ACCBILCD C8, ACCBNBDB C8, ACCBNBCD C8, F28150 C1, SECRET L, TAX N6.2, TAXCODE C3, ISVATFIN L, then zones and stamps. NAME11 and NAME12 mandatory. The agent should never create general accounts.

### 1.8 ANT: analytical entries, in order [P]
DBKCODE C6, DBKTYPE C1 (9 = analytical OD), DOCNUMBER C8, BOOKYEAR C2, PERIOD C2, ACCOUNTGL C8, DATE D8, COMMENT C40, AMOUNT N17.3, AMOUNTEUR N17.3, MATCHNO C8, OLDDATE D8, ISMATCHED L, ISLOCKED L, ISIMPORTED L, ISPOSITIVE L, ISTEMP L, MEMO C1, ISDOC L, LINEORDER N3, AMOUNTGL N17.3, DOCORDER, ZONANA1 C10.... The key fields must equal the ACT line. Order of the last fields is dossier-dependent [S].

### 1.9 EXPMATCH.DBF: matching (DBF only) [P]
MATCHNO C8, DBKCODE C6, BOOKYEAR C1, PERIOD C2, DOCNUMBER C8, DOCTYPE C1, DOCORDER C3, OPCODE C5, AMOUNTEUR N17.3.

### 1.10 COM call sequence [P]
```
Wb = CreateObject("WinbooksObject...")        ' take the exact ProgID from the VB example, W/spaces/DEV/pages/3211436
Wb.Init()                                     ' 0 = OK
Wb.Login(user, pwd, "F")
Wb.OpenDossier(shortname)
Wb.OpenBookYear("Ex. 2012")
Imp = Wb.Import
Imp.FileFormat("TXT") : Imp.Directory(path) : Imp.LinkFormat = 0   ' wbWinbooks
Imp.Backup()                                  ' always
Imp.SetDefaultPeriod(Wb.Param.PeriodInternalCode(date))
Imp.Test
' inspect Imp.FatalErrors.Count and Imp.Warnings(i).Code / .Param
' Imp.Warnings(i).SetResolution = n   (only per 1.11)
Imp.Execute                                   ' 0 ok, 1 not tested, 2 unresolved warnings, 3 fatal, 4 resolution not in sync
Wb.CloseDossier
```
`Wb.LastErrorMessage` gives the text. OpenDossier errors: 1 empty name, 2 no init, 3 no login, 4 wrong password, 5 not found, 6 exclusively locked, 7 no API module, 8 evaluation version (PARFILUX only).
`Param.GetVatInternal("21", 1, "F")` returns `211400` (1 = sales, 2 = purchases).

Workflow: write files, `Test`, show errors and score to the human, then `Execute` only after approval. Re-run `Test` on the approved files immediately before `Execute`.
WBLinker warning: its option to delete temporary files on exit deletes ALL files in the work directory. Use a dedicated folder.

### 1.11 Error handling [P codes; policy is my recommendation]
Fatal: ACC_FLD, ACN_MIS (account missing), BAD_DATE, CAR_ERR, CAR_SPA, CID_ERR, DBK_ERR, DBK_MISS, DBK_TYP, DBK_TYP2, DEC_ERR, DOC_BAL (unbalanced), DOC_EXI (number exists in another period), DOC_LCK (validated period), FLD_MISS, LEN_ACCO, LOCKPER, NOT_FILL, TYP_ERR, VAT_BAL, VAT_ERR, VAT_LIN, VAT_NUM, YEA_ERR; analytical: ANT_ST1, ANT_ST2, ANT_ZON, DBK_ANT, DBK_EMP, DBT_ANT, OPE_MIS, ZON_MIS.

Warnings and allowed resolutions: ACC_MISS BlankRecord; ACC_MOD Replace/Ignore; ANA_BAL Accept; ANF_MOD Replace/Ignore; CUR_ERR Replace; DOC_ANA, DOC_NUM Replace/Ignore/EraseAll; DOC_SIM Replace/DontCopy; MEM_DIFF Replace/Ignore; OUT_DAT Accept; PER_CLO Ignore; SEQ_RUPT Accept; TAB_MOD Replace; ZON_GLA Accept. Also non-fatal: BKC_ERR, NAM_ERR. Informational: FILE_REV, LANG_ERR, SAM_FIL.

Enum: 0 ToResolve, 1 Accept, 2 Replace, 3 BlankRecord, 4 Ignore, 5 DontCopy, 6 EraseAll, 7 Information.

Policy: never auto-apply Replace, BlankRecord or EraseAll. Any unresolved warning blocks the batch and goes to the human.

---

## 2. Winbooks on Web REST

### 2.1 Auth [P]
1. Licence admin: Control Panel > Company > External applications > Add. Yields email + exchange token.
2. `POST {host}/OAuth20/Token`, `Authorization: Basic base64(email)`, `Accept: application/json`, form body `grant_type=exchange_token&code=<token>`. Returns `access_token`, `refresh_token`, `expires_in`.
3. Refresh: `grant_type=refresh_token&code=<refresh token>` [S].
4. Calls: `Authorization: Bearer <access_token>`.

Host: `https://rapi.winbooksonweb.be` [P]; the PHP client uses `https://prd.winbooksapis.be/wow/v2/` [S]. Keep it configurable.

### 2.2 URLs [P]
- `GET|DELETE {host}/app/{OM}/{Code|Id}/Folder/{FolderCode}`
- `GET {host}/app/{OMs}/Folder/{FolderCode}` with `maxLevel`, `isShowId`
- `POST {host}/app/{OMs}/Folder/{F}/ExecuteCriteria`, body `EntityType, Conditions[{Operator,PropertyName,OtherPropertyName,Values}], Orders, ProjectionsList, Association, FirstResult, MaxResult`
- `POST {host}/app/{OM}/Folder/{F}` inserts; updates if the Ids exist. `PUT` updates only.
- 100 objects per request, nested included. If the response has header `ContinuePath`, resend the same request with that header.
- Status: 200, 201, 400 invalid, 401, 404, 405, 409 duplicate, 500. Dates `/Date(ms)/`.

### 2.3 Posting an invoice [P]
`POST /app/GLTransHeader/Folder/{F}`. Shape (values from the official sale example; placeholders in angle brackets):
```json
{
  "$type": "Winbooks.TORM.OM.Accounting.GLTransHeader, Winbooks.TORM.OM",
  "TotalLevel": 2,
  "BookPeriod_Id": "<id>", "Journal_Id": "<id>", "DocNumber": "<n>",
  "BookDate": "/Date(ms)/", "DueDate": "/Date(ms)/",
  "GLTransactions": [
    {"$type":"<...GLTrans, as in page 3211374>","LineOrder":0,"GLAccount_Id":"<400000>","Customer_Id":"<id>","Amount":1210,"VatBaseAmount":1000,"TurnOverAmount":1000,"VatTaxAmount":210},
    {"$type":"<...GLTrans>","LineOrder":1,"GLAccount_Id":"<700000>","Vat_Id":"<21>","Amount":-1000},
    {"$type":"<...GLTrans>","LineOrder":2,"GLAccount_Id":"<451000>","CentralAccountType_Id":"<V03>","Vat_Id":"<21>","Amount":-210,"VatBaseAmount":1000,"IsVatAllocation":true}
  ]
}
```
Other line fields: BookPeriod_Id, Currency_Id, Supplier_Id, ValueDate, OldestMatchedDate, CurrencyAmount, CurrencyRate, CurrencyVatBaseAmount, CurrencyVatTaxAmount, CommentBooking, CommentExternal. Code-based alternatives: JournalCode, GLAccountCode, VatCode, CustomerCode, SupplierCode, CurrencyCode.
LineOrder: 0..N for invoices (third = 0); 1000, 2000... for bank and OD.

### 2.4 Signs (official workbook) [P]

| Type | Third line | Base | VAT line | 0% code line |
|---|---|---|---|---|
| PUR | Amount -, VatBase +, TurnOver +, VatTax + | + | +, VatBase + (V01) | |
| PURCN | Amount +, VatBase -, VatTax - | - | -, VatBase - | |
| SALES | Amount +, VatBase +, VatTax + | - | -, VatBase + (V03) | Amount 0, no account, VatBase + |
| SALESCN | Amount -, VatBase -, VatTax - | + | +, VatBase **-** | VatBase - |

The credit-note VAT-line base sign is the **opposite** of Classic ACT. Partial deduction: base coded BSP21 with dedrate 50, deductible VAT on 411000, non-deductible VAT on the cost account with code BSN21, VatBase 0.

No server-side balance validation is documented. Enforce it locally, post, read back, and compare line by line. Compare first with a document encoded by hand, as Winbooks itself advises.

### 2.5 Reference data [P]
- `GET /app/Vat/21/Folder/{F}`: Code, Rate, IdentificationCode (`211400`), BaseInvoiceField `+03`, TaxInvoiceField `+54`, BaseCreditNoteField `+49`, TaxCreditNoteField `+64`, CentralAccountTypeCode, GLAccountValidPrefix, ValidFrom, ValidTo, TaxType, DeductionType, IntracomStatus.
- BookPeriod (RelatedYear, RelatedMonth, IsClosed, IsPurchaseClosed), Journal, GLAccount, GLAccount_CentralAccountType, Currency.
- Customer / Supplier with nested Third: Code, Name, VatNumber (unformatted), VatCountry, Addresses, BankAccounts {IBAN, CodeBic}. VatApplicable: 0 undefined, 1 subject, 2 exempt, 3 not subject.

### 2.6 WoW CSV import [P]
Header row, comma, quoted text, dates `YYYY/MM/DD`, decimal point, T/F.
Documents: bookyear N4, bookmonth N2 (0 opening, 13 closing), jnltype C3 (SAL, SAC, PUR, PUC, PRI, CAS), jnl C10, number N12, renumber L, accounttyp C1 (G/C/S), accountid C10, date, duedate, cur C3, side C1 (D/C), amountcur N17.3, amount N17.3 (positive), vattype N1 (0 normal, 1 VAT to book but not pay, e.g. EM21, 2 discounted basis), vatid C6, vatpc N5.2, vatamtcur N17.3, vatamt N17.3, dedrate N5.2, ana1..ana9 C20, matchnum N12 (not yet supported), intnote C40, extnote C40, structcom C12, costcom C40. No separate VAT line: VAT sits on the base line.
```
jnltype,jnl,number,renumber,accounttyp,accountid,date,duedate,cur,side,amountcur,amount,vattype,vatid,vatpc,vatamtcur,vatamt,ana1,ana2,ana3,ana4,ana5,ana6,ana7,ana8,ana9,matchjnl,matchnum,extnote,intnote,structcom,group,linked
"SAL","VEN",2159,F,"C","BEBOP",2009/12/01,2009/12/31,"","D",0.000,2153.800,0,"",0.00,0.000,0.000,"","","","","","","","","","",0,"Note d'envoi 10 du 01/12/2009 (1780 EUR)","Note d'envoi 10 du 01/12/2009 (1780 EUR)","",F,T
"SAL","VEN",2159,F,"G","700000",2009/12/01,2009/12/31,"","C",0.000,1780.000,0,"21",21.00,0.000,373.800,"","","","","","","","","","",0,"BE BOP sprl","BE BOP sprl","",F,T
```
Thirds V2 (page 4980786): Type (C/S), Code C10, Name C40 mandatory; LocalizedCodeLanguage, LanguageCode, CurrencyCode, CategoryCode, PayCode, PayMode, VatApplicable, VatNumber (no format, no country code), VatCountryCode, VatCode, GLAccountCode, GLAccount2Code, BankIBAN, BankCodeBic, IsLocked, Address*, Contact*. Take the exact Address/Contact names from that page.

---

## 3. UBL, Peppol, Virtual Invoice, Connect

- **Virtual Invoice [P]:** platform e-invoices arrive in `Ready`. Manual e-invoices (XML + PDF) go in `@Invoices`. Plain PDFs go in `Scans` for OCR. Without the XML an e-invoice is treated as a scan. A user then encodes into Winbooks.
- **Peppol:** the Classic help page requires 8.07.090 or later, WinBooks ID, licence and onboarding [P]. Structured B2B invoicing is mandatory in Belgium since 1 January 2026.
- **Design consequence:** for UBL input, parse the XML deterministically and do not use an LLM for amounts. Reserve OCR/LLM for scans and for account suggestions.
- **Connect API [P]:** `https://api.winbooksconnect.be/api/`, staging `https://stg-api.winbooksconnect.be/api/`.
  - `POST /v1/auth/token` (password grant with vendor-issued client_id/client_secret), then `POST /v1/auth/company/{id}`.
  - `POST /v1/files` (multipart), then `POST /v1/documents`:
```json
{"name":"Invoice","file_uuid":"<uuid>","status":0,"type":0,"source":0,
 "journal":{"id":957},
 "invoice":{"date":"2019-01-28","due_date":null,"reference":"FAC-1577896","payment_reference":"string","third_name":"string","fiscal_year":"2019","currency":"EUR","amount":1999,"type":0,"payment_status":0},
 "accounting":{"third_code":"WINBOOKS","doc_nr":2340924,"journal":"2019","period":"Q1-2019"}}
```
  - invoice.type: 0 purchase, 1 purchase CN, 2 sale, 3 sale CN. source: 0 upload, 1 email, 2 accountant, 3 scanner, 4 Zoomit, 5 Peppol, 6 Basware, 7 WinBooks Scan. status: 0 invoice, 1 sent to accountant, 2 archive, 3 document, 4 document sent, 5 accountant document.
  - A "submit to accountant" endpoint sends document ids to Virtual Invoice. 409 on invalid status/type/folder combination, 429 on rate limit.
  - Useful to **fetch** Peppol documents (`source=5`); it does not post to the ledger.

---

## 4. Belgian VAT codes

**Rule: load the table from each dossier** (Classic `CODEVAT.DBF`, WoW `Vat` objects) and reject any code not in it. The lists below are for tests and mapping hints only.

CODEVAT fields, as read by an open-source wrapper [S]: CODE, USRCODE1 (FR), USRCODE2 (NL), RATE, TREELEVEL, DATE_BEG, DATE_END, DESC1, DESC2, TAX, TYPDED (0 deductible, 1 non-deductible, 2 partial), TOVER, ICOM, ISTAT, BASE_INV, TAX_INV, BASE_CN, TAX_CN, ACCINV1, ACCINV2, ACCCN1, ACCCN2, BASFORM, TAXFORM, ISFIN.

### 4.1 Internal codes present in the official sample [P for existence; meaning read from amounts and comments, so confirm]

| Code | Meaning | Lines |
|---|---|---|
| 211100 | Sale 0% | type 4 |
| 211200 | Sale 6% | VAT |
| 211400 | Sale 21% (boxes 03/54, CN 49/64) | VAT |
| 212000 | Sale cocontractant | type 4 |
| 221000 | Intra-EU sale of goods | type 4 |
| 222000 | Sale to UK company in 2010, label unknown | type 4 |
| 231000 | Export outside EU | type 4 |
| 244100 / 244200 | Returnable packaging / cash discount (sales) | type 4 |
| 111100 | Goods, VAT-only invoice | VAT |
| 111102 / 111104 | Goods 6% / 21% | VAT |
| 112101 / 112104 | Services 0% / 21% (BS21) | type 4 / VAT |
| 112204 | Services 21% non-deductible | to cost, 640120 |
| 112304 | Services cocontractant 21% | two VAT lines |
| 112404 | Services cocontractant 21% non-deductible | 640120 / 451300 |
| 112504 | Services 21% partially deductible | see 1.4 |
| 113101 / 113104 | Investment 0% / 21% | |
| 113204 / 113304 / 113404 / 113504 | Investment non-deductible / cocontractant / cocontractant non-deductible / partial | |
| 121102 | Intra-EU goods purchase 6% | two VAT lines, 411100 / 451810 |
| 131000 | Import outside EU, no deferral | type 4 |
| 144100 / 144200 / 144300 | Packaging / cash discount / other exempt or private (purchases) | type 4 |

Used only by third-party exporters [S]: 244600, 214000.

Apparent digit pattern [U, **do not generate codes from it**]: 1st 1 purchase, 2 sale; 2nd 1 national, 2 intra-EU, 3 extra-EU, 4 other; purchases 3rd 1 goods, 2 services, 3 investment; 4th 1 deductible, 2 non-deductible, 3 cocontractant, 4 cocontractant non-deductible, 5 partial; last two 01=0%, 02=6%, 03=12%, 04=21%.

### 4.2 User codes (FR) seen in the help [P]
- Sales national: 0, 6, 12, 21, C (cocontractant), VA (other exempt), VE (packaging), SC (discount), A, AXCA, AXCT, R0/R6/R12/R21, FMV, FMV0, FMV6, FMV12.
- Sales intra-EU (feed the intra-EU listing): E goods, ETB transfers, EP services, ETRI triangular, ET work on goods, EL delivery/installation.
- Purchases: M, M0, M6, M12, M21 (invoice base +81, tax +59; CN base -81 +85, tax +63), BS6, BS21, BSP6/BSP21 partial, BSN6/BSN21 non-deductible, VEC, SC PT, AX, AXC. EM21 = intra-EU goods 21% (WoW CSV page).
- Purchase cocontractant user codes: **not found**.

---

## 5. Deterministic checks before a human sees a document (recommended)
1. Sum of AMOUNTEUR = 0.00 using decimals, never floats; at most 2 significant decimals.
2. Per VAT code: sum of base lines = VATBASE of the VAT/type 4 line. VAT = base x rate within a configured rounding tolerance; on a supplier invoice keep the invoice's own VAT figure.
3. Reverse charge: exactly two VAT lines summing to 0, and payable total = net.
4. Code exists in the dossier, is valid on the document date, and matches the journal side (sale/purchase).
5. Journal, accounts, third and period exist and are open.
6. Belgian VAT number modulo-97 check; IBAN checksum; structured communication modulo-97 check.
7. Duplicates: same third + supplier invoice number + amount, and same journal + DOCNUMBER.
8. Third lookup by VAT number first; a new third or a changed IBAN always goes to human review.
9. Text lengths and cp1252 encodability.
10. Winbooks `Import.Test` returns zero fatal errors and no unresolved warnings (Classic), or read-back equals what was sent (WoW).

## 6. Acceptance plan for the integration itself
1. Round-trip the official ACT.TXT: parse, regenerate, compare byte for byte.
2. On PARFILUX (demo), run `Import.Test` then `Execute` for: purchase 21%, purchase CN, mixed rates, 0%, cocontractant, intra-EU, partial deduction, sale, sale CN, foreign currency, bank, OD.
3. Encode the same documents by hand, export `_ACT.DBF`, and diff. This settles the open points on VATTAX sign, ISPOSITIVE, bank counterpart and column count.
4. Only then connect a copy of a real dossier, never the live one first.


## Sourced facts
- [primary-source] Winbooks Classic accepts external entries through TXT or DBF files integrated by WbLinkInterface.exe (available free from the reseller) or through the WinBooksOfficeAPI.dll for local apps. The DLL ships in the Winbooks update zip. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211266)
- [primary-source] The ACT entry file has 38 base fields in fixed physical order, DOCTYPE to CODAKEY. Extra trailing fields depend on dossier options. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211429/Annex+2+WinBooks+files+structure)
- [primary-source] The official sample ACT.TXT confirms: no header row, comma separator, CRLF, quoted character fields, unquoted numeric/date/logical fields, dates YYYYMMDD, decimal point, 3 decimals, empty date as 4 spaces. (https://help-winbooks.atlassian.net/wiki/download/attachments/3211402/ACT.TXT)
- [primary-source] WBLinker supports DBF, TXT, CSV, SDF and Cubic CPTLINK formats, text files must be ANSI, and the flow is connect, set period/format/directory, test, resolve warnings, import. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211399/FR+Wblinker)
- [primary-source] AMOUNTEUR is the booking amount: debit positive, credit negative. The sum per document must be zero, otherwise the fatal error DOC_BAL occurs. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211429/Annex+2+WinBooks+files+structure)
- [primary-source] The DLL offers Import.Test (dry run) then Import.Execute. Execute returns 0 OK, 1 not tested, 2 unresolved warnings, 3 fatal errors, 4 resolution not in sync. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211425)
- [primary-source] OpenDossier returns error 7 when the API module is not licensed for the folder. Evaluation versions can only open the PARFILUX demo folder. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211425)
- [primary-source] Import errors are documented as fatal (ACC_FLD, DOC_BAL, VAT_BAL, VAT_ERR, VAT_LIN, DOC_LCK, etc.) or as warnings with limited allowed resolutions (ACC_MISS, DOC_NUM, DOC_SIM, etc.). (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211431)
- [primary-source] In the official sample, a 21% Belgian cocontractant purchase uses internal code 112304 with two VAT lines: +VAT on 411100 carrying the code and base, and -VAT on 451300 with no code and base 0. (https://help-winbooks.atlassian.net/wiki/download/attachments/3211402/ACT.TXT)
- [primary-source] In the official sample, an intra-EU purchase of goods at 6% uses code 121102 with +VAT on 411100 and -VAT on 451810. (https://help-winbooks.atlassian.net/wiki/download/attachments/3211402/ACT.TXT)
- [primary-source] Internal VAT code 211400 is the 21% domestic sale (user code 21); the Winbooks on Web VAT object exposes it as IdentificationCode with boxes +03 and +54 (credit notes +49 and +64). (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211374)
- [primary-source] The Classic VAT nomenclature screen maps each VAT code to its return boxes and central accounts. User codes include C (cocontractant sale), E/EP/ETRI etc. (intra-EU sales) and M21/BS21 (purchases). (https://help-winbooks.atlassian.net/wiki/spaces/HelpWBC/pages/5376203)
- [primary-source] Classic's native Excel import does not handle purchase or sales invoices; its miscellaneous-operations import is limited to 999 lines and excludes VAT fields. (https://help-winbooks.atlassian.net/wiki/spaces/HelpWBC/pages/5376767)
- [secondary] A newer WblinkinterfaceNet8.exe shipped with Winbooks 8.07.060 injects into both DBF and SQL dossiers. (https://www.polynome.be/mise-a-jour-winbooks-8-07-060-logistics-7-0-23-peppol/)
- [secondary] Classic and On Web integrations are not interchangeable, and direct writes to Winbooks tables are advised against. (https://www.gdp-informatique.be/outils/winbooks/)
- [primary-source] Winbooks on Web has a REST API with OAuth 2.0: an administrator creates an exchange token, which is swapped at POST {host}/OAuth20/Token for an access token and a refresh token. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211277)
- [primary-source] Winbooks on Web entries are posted as GLTransHeader objects with nested GLTransactions. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211374)
- [primary-source] REST returns 400 for invalid data, 401 for unauthorised, 409 for duplicates. POST inserts or updates when supplied Ids exist; PUT fails when Ids do not exist. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211272/Basics+of+the+WinBooks+on+Web+Rest+API)
- [primary-source] A REST request processes at most 100 objects, nested objects included; continuation uses the ContinuePath header. (https://help-winbooks.atlassian.net/wiki/spaces/DEV/pages/3211292)
- [primary-source] Winbooks publishes a sign table for WoW purchases, sales and credit notes. The credit-note VAT line has a negative VatBaseAmount, unlike the positive VATBASE in the Classic sample file. (https://help-winbooks.atlassian.net/wiki/download/attachments/3211320/Booking%20sales%20and%20purchases.xlsx)
- [secondary] An open-source PHP client now targets https://prd.winbooksapis.be/wow/v2/ instead of the documented rapi.winbooksonweb.be. (https://github.com/whitecube/winbooks-on-web-php-client)
- [primary-source] Winbooks on Web imports accounting documents from CSV with a header row, positive amounts plus a D/C side field, and VAT carried on the base line. (https://help-winbooks.atlassian.net/wiki/spaces/HelpWowEn/pages/4980747)
- [primary-source] Virtual Invoice processes UBL e-invoices (e-FFF and Peppol). A user then encodes the recognised invoice into Winbooks. (https://help-winbooks.atlassian.net/wiki/spaces/VIHelpFR/pages/984448)
- [primary-source] Winbooks Classic Peppol use requires a recent version, a WinBooks ID, the Peppol licence and onboarding. (https://help-winbooks.atlassian.net/wiki/spaces/HelpWBC/pages/5379870)
- [primary-source] The Winbooks Connect API manages files and documents and can submit documents to the accountant's Virtual Invoice. No ledger-posting endpoint was found in its documentation. (https://documentation.winbooksconnect.be/)
- [unverified] A generic digit pattern for internal VAT codes (purchase/sale, territory, nature, deductibility, rate) can be inferred from the sample, but no official page read confirms it. (https://help-winbooks.atlassian.net/wiki/download/attachments/3211402/ACT.TXT)
- [unverified] Third-party exporters emit 19, 27 or 38 ACT columns, suggesting trailing fields may be omitted. This conflicts with the documented fatal error ACC_FLD and was not tested. (https://github.com/marclebrun/ml_winbooks_export)

## Open questions
- Which product and version does the user have: Winbooks Classic DBF, Classic SQL, or Winbooks on Web? The routes are not interchangeable.
- Is the Office API module licensed for the target dossiers (OpenDossier error 7 otherwise), and is WBLinkInterface installed? Can the NET8 tool or the COM DLL run unattended on SQL dossiers, and is the DLL 32-bit or 64-bit?
- Full VAT table (internal code, user code, boxes, accounts, validity dates) was not obtained. Export CODEVAT.DBF or the WoW Vat objects from the real dossier. Especially missing: intra-EU services purchases, 12% codes, import with VAT deferral, the exact meaning of 222000, and user codes for cocontractant purchases.
- What are the exact columns and order of the target <DOSSIER>_ACT.DBF and _CSF.DBF? Is a 38-column (or shorter) text file accepted when the dossier has extra optional fields?
- Must bank documents omit the 55xxxx counterpart? The official text samples omit it, while a documentation screenshot of stored data shows 550xxx lines. Validate with Import.Test on the PARFILUX demo dossier.
- Does the VATTAX sign on supplier lines matter? The official ACT.TXT shows negative VATTAX on purchases, but an Annex 2 minimal row shows it positive. Same question for ISPOSITIVE (documented as always False, sample shows T). Both are documented as auto-filled, so leaving them blank appears safest, but this is untested.
- No documented route was found for attaching the source PDF to an entry through the ACT import or REST.
- Which Winbooks on Web production host is current (rapi.winbooksonweb.be or prd.winbooksapis.be/wow/v2), what are the rate limits, and does the server reject unbalanced GLTransHeaders?
- Access-token lifetime is inconsistent in the docs (sample expires_in 900, text says one day). Use the returned expires_in.
- The official sample dates from 2010. Are its VAT codes and accounts still current in the user's dossier? Central accounts differ even between official examples (411000/411100, 451000/451100).
- Winbooks Connect client_id and client_secret must come from the vendor: terms and cost unknown.
- Odoo's account_winbooks_import source is proprietary and was not consulted.
