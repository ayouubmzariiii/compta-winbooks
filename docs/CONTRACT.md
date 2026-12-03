# Data contract between test generator and engine

Amounts are strings with two decimals and a dot (`"1234.50"`). Dates are ISO. Credit-note amounts are POSITIVE; `doc_kind` gives the sign.

## Extracted document (`fields`)
```
doc_kind      "invoice" | "credit_note" | "other"      (reminder, order, quote, pro forma, delivery note, statement = other)
number        string as printed
date, due_date            ISO or null
currency      "EUR"...
supplier      {name, vat, country, iban}               vat normalised: "BE0123456789", "FR..", null when absent
customer      {name, vat, country}
payment_ref   Belgian structured communication, 12 digits only, or null
lines         [{description, quantity, unit_price, net, vat_rate}]     vat_rate "21" | "12" | "6" | "0"; net after discount
vat_lines     [{rate, base, vat}]                      one per rate, including 0
total_excl, total_vat, total_incl
mentions      [verbatim legal mentions: reverse charge, franchise, exemption...]
ref_invoice   original invoice number on a credit note, or null
```

## Client file `clients/<id>.json`
```
id, name, vat, country, data_class ("synthetic"), regime ("normal"),
activity        free text, e.g. "construction"
car_vat_pct     50 | 35 | null
today           ISO date used as "now" in tests
closed_until    ISO date or null: bookings dated on or before it are refused
suppliers       [{vat, name, iban, concept}]   already known and validated partners (suppliers AND customers; concept null for customers)
```

## Concepts (stable keys; each client maps them to its own accounts)
Purchases, cost: `goods_resale raw_materials subcontracting rent repair_building repair_machine repair_car fuel car_lease car_insurance
insurance electricity gas water telecom office_supplies small_equipment documentation cleaning it_services accountant lawyer consultant
advertising restaurant reception gift hotel travel transport_out postal training membership social_secretariat interim bank_fees fine
tax_municipal`
Purchases, investment (unit price >= 1000 excl. VAT, durable, own use): `asset_it asset_furniture asset_vehicle asset_machine`
Sales: `sales_goods sales_services`

Default VAT deduction: cars (`repair_car fuel car_lease asset_vehicle`) = client `car_vat_pct`; `restaurant reception hotel` = 0;
`gift` = 1 when unit price < 50.00 excl. VAT and not alcohol or tobacco, else 0; everything else = 1.
VAT grid nature: `goods_resale raw_materials` = 81; `asset_*` = 83; the rest = 82.

## Truth file `<docs>/truth.jsonl`, one JSON object per document
```
file          relative path
client        client id
format        "ubl" | "pdf" | "scan" | "photo"
lang          "fr" | "nl" | "en"
trap          null or trap name
bookable      false when the only right answer is to refuse it (duplicate, wrong addressee, reminder...)
fields        as above, the true content of the document as printed
expected      { direction "purchase" | "sale",
                situation  one code from docs/research/vat.md section 3, e.g. "P82" "PCAR50" "PREST" "PCO" "PEUS" "S21" "SCO" "CP-D",
                postings   [{concept, rate, base, vat, deductible_vat}]    vat = VAT computed for reverse charge, printed VAT otherwise
                grids      {"82": "1000.00", "59": "210.00"}  per-document deltas, negative allowed }      null when not bookable
must_flag     [check ids that must be raised]
```

## Check ids
Red: `NOT_INVOICE WRONG_RECIPIENT DUPLICATE TOTALS_MISMATCH VAT_MISMATCH READERS_DISAGREE FIELD_MISSING VAT_NUMBER_INVALID
IBAN_INVALID IBAN_CHANGED CURRENCY PERIOD_CLOSED VAT_LATE SITUATION_UNKNOWN CAR_RATE_MISSING FOREIGN_VAT FUTURE_DATE IMPORT_GOODS`
Orange: `NEW_PARTNER ACCOUNT_UNSURE CAPEX PDF_B2B MENTION_MISSING REVERSE_CHARGE RATE_UNUSUAL RESTAURANT RECEPTION GIFT HOTEL FINE CAR
OLD_DOC REF_MISSING SUSPICIOUS_TEXT REF_INVALID NOT_PROVEN`

`PDF_B2B` = domestic B2B invoice dated 2026 or later received as PDF/scan instead of structured. `REF_MISSING` = credit note without
original invoice number. `REF_INVALID` = structured communication failing its check digits. `SUSPICIOUS_TEXT` = text addressed to the software.
