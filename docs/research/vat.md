# Research: vat (2026-12-02)

# Belgian VAT rules for the agent, as in force on 2026-12-02

Status tags: [P] read in an official text, [S] secondary source, [I] inferred, [D] engineering design choice (not law).
Principle: the model extracts, deterministic code decides and computes. Anything not matched by a rule below goes to the human, never to a guess.

## 1. Rates (store with valid_from / valid_to, select on the chargeability date)

| rate | scope | valid_from | valid_to | tag |
|---|---|---|---|---|
| 21 | everything not in Tables A, B, C | - | - | P |
| 6 | Table A: food (A X, excluding beer >0.5% vol and other drinks >1.2% vol), piped water, medicines and listed medical devices, transport of persons, admission to and use of cultural/sports/leisure facilities, copyright (not software), small repairs (bicycles, shoes, clothing) | - | - | P |
| 6 | Electricity and natural gas under a NON-professional contract; heat by heat network | 2023-04-01 | - | P |
| 21 | Electricity and natural gas under a professional contract (the usual company case) | - | - | P (by exclusion from A XIV) |
| 6 | Takeaway and delivered food (drinks under their own rules) | - | - | S; increase withdrawn |
| 12 | Restaurant and catering services, excluding drinks | 2010-01-01 | - | P |
| 21 | All drinks served in horeca | - | - | P (excluded from B I) |
| 6 | Furnished accommodation, camping pitches | - | 2026-02-28 | P |
| 12 | Furnished accommodation with or without breakfast, camping pitches (B IV) | 2026-03-01 | - | P |
| 12 | Phytopharmaceutical products | - | 2026-02-28 | P |
| 21 | Phytopharmaceutical products, also fertilizer mixed with them | 2026-03-01 | - | P |
| 12 | Coal, lignite, coke | - | 2025-07-28 | P |
| 21 | Coal, lignite, coke | 2025-07-29 | - | P |
| 12 | Margarine; tyres/tubes for agricultural machines (with customer declaration); social housing (B X, B XI) | - | - | P |
| 6 | Renovation/repair of private dwelling first occupied at least 10 calendar years before, invoiced to final consumer, mandatory mention (A XXXI) | - | - | P |
| 21 | Fossil-fuel boilers, including hybrids, even in dwellings over 10 years old (boiler, burner, controls, pump, fuel pipes, flue). Radiators, thermostats, maintenance stay 6 | 2025-07-29 | - | P exclusion, S details; contract transition ended 2026-06-30 |
| 6 | Heat pump supplied WITH installation in dwelling under 10 years old (art. 1quater/1) | 2026-01-01 | 2030-12-31 | P |
| 21 | Solar panels in dwelling under 10 years old | - | - | S |
| 6 | Demolition-reconstruction (A XXXVII): owner-builder sole own dwelling max 200 m2; developer sales max 175 m2 (since 2025-07-01); declaration required | 2024-01-01 / 2025-07-01 | - | P heading, S details |
| 0 | Periodical publications meeting Table C | 2019-04-01 | - | P |

Transition now over: accommodation at 6% needed booking by 2026-02-28 AND chargeability by 2026-06-30 [S]. A hotel invoice at 6% chargeable from 2026-07-01 is an anomaly.

**Never entered into force (do not implement):** 12% on takeaway, 12% on culture/sport/leisure, 12% on non-alcoholic horeca drinks. Several websites still present them as enacted. The 2027 VAT reform was dropped on 2026-10-15 [S]. Re-check on 2027-01-01.

## 2. Grid definitions (AR n°1 Annex II, current) [P]

| Grid | Meaning |
|---|---|
| 00 | Sales under a special regime where neither party pays the VAT; sales between VAT-group members; art. 44 exempt sales WITHOUT deduction right by mixed/partial taxpayers; also the 0% periodicals and tobacco cases per the notice |
| 01 / 02 / 03 | Base of sales at 6 / 12 / 21 where the declarant owes the VAT |
| 44 | Services located in another Member State by the B2B general rule, VAT due there by the customer, not exempt there |
| 45 | Sales in Belgium where the customer owes the VAT (art. 51 §2; AR1 art. 20, 20bis, 20ter) |
| 46 | Exempt intra-EU supplies of goods (art. 39bis) and ABC sales |
| 47 | Other exempt sales with deduction right (exports, arts. 39-42, 44bis) and operations abroad giving deduction right other than 44 |
| 48 | Credit notes issued relating to 44 and 46 |
| 49 | Credit notes issued, excl. VAT, relating to the other sales grids |
| 81 | Purchases of goods, raw and auxiliary materials |
| 82 | Purchases of services and miscellaneous goods |
| 83 | Purchases of investment goods |
| 84 | Credit notes received relating to 86 and 88 |
| 85 | Credit notes received, excl. VAT, relating to other purchases (including 87) |
| 86 | Base of intra-EU acquisitions of goods and ABC purchases |
| 87 | Base of other purchases where declarant owes the VAT: co-contractor, non-EU services, goods from non-established suppliers, ET14000 imports, farmer regime |
| 88 | Base of intra-EU services under the general B2B rule |
| 54 | VAT on 01+02+03 |
| 55 | VAT on 86+88 |
| 56 | VAT on 87 except imports in 57 |
| 57 | VAT on imports with postponed accounting (ET14000) |
| 61 | Regularisations in favour of the State |
| 63 | VAT to repay, shown on credit notes RECEIVED |
| XX | 54+55+56+57+61+63 |
| 59 | Deductible VAT |
| 62 | Regularisations in favour of the declarant |
| 64 | VAT to recover, shown on credit notes ISSUED |
| YY | 59+62+64 |
| 71 | XX-YY when due to the State (0.00 if nil) |
| 72 | YY-XX when due by the State |
| 65, 66, 91 | Reserve: NEVER complete. The December advance is gone |

Filling rules (notice 2014):
1. 81/82/83 = base + NON-deductible VAT. They are net of credit notes received. The private share of a natural person is excluded.
2. 86/87/88 = full base, never including non-deductible VAT, net of credit notes received.
3. 00-47 are GROSS: sales credit notes go only in 48/49 (+64), never subtracted.
4. 84/85 carry the full credit-note amount excl. VAT.
5. No negative grid. If 81-83 or 86-88 would be negative, enter 0 and carry the remainder to later returns.
6. Only one of 71 and 72. Two decimals. Empty grids stay blank.
7. 81 = accounts 60 (600-605, 608); 82 = account 61 and some 62/64/65; 83 = accounts 20-27. Small equipment under 1,000 EUR per unit is not an investment good for VAT.

## 3. Situation matrix with worked examples (base 1,000.00, 21% unless stated)

Formulas: B = base, r = rate, V = round(B*r,2), d = deductible fraction, D = round(V*d,2), N = V-D. PG = 81, 82 or 83 by nature.

### 3.1 Sales
| code | situation | grids | example |
|---|---|---|---|
| S06 | sale 6% | 01=B, 54=V | 01=1000.00; 54=60.00 |
| S12 | sale 12% | 02=B, 54=V | 02=1000.00; 54=120.00 |
| S21 | sale 21% | 03=B, 54=V | 03=1000.00; 54=210.00 |
| S00 | 0% periodicals, tobacco regime, art. 44 exempt by mixed taxpayer | 00=B | 00=1000.00 |
| SCO | co-contractor sale in Belgium | 45=B | 45=1000.00 |
| SEUS | B2B service to EU taxpayer, general rule | 44=B | 44=1000.00; intra-EU listing code S |
| SEUG | intra-EU supply of goods | 46=B | 46=1000.00; listing code L |
| SABC | ABC sale as party B | purchase: PG+86; sale: 46; no 55 | 81=1000.00; 86=1000.00; 46=1200.00; listing code T |
| SEXP | export of goods; B2B service outside EU | 47=B | 47=1000.00 |
| CS-T | credit note on S06/S12/S21 | 49=B, 64=V | 49=1000.00; 64=210.00 |
| CS-0 | credit note on 00, 45 or 47 | 49=B | 49=1000.00 |
| CS-E | credit note on 44 or 46 | 48=B | 48=1000.00 |
| CS-NV | credit note without VAT, agreed, customer deducts fully | 49=B, no 64 | 49=1000.00 |

### 3.2 Purchases
| code | situation | grids | example |
|---|---|---|---|
| P81 | domestic goods | 81=B+N, 59=D | 81=1000.00; 59=210.00 |
| P82 | domestic services | 82=B+N, 59=D | 82=1000.00; 59=210.00 |
| P83 | domestic investment | 83=B+N, 59=D | 83=1000.00; 59=210.00 |
| P06/P12 | same at 6 / 12 | same | 81=1000.00; 59=60.00 / 59=120.00 |
| PCAR50 | car cost, d=0.50 | 82=B+N, 59=D | 82=1105.00; 59=105.00 |
| PCAR35 | car cost, d=0.35 | 82=B+N, 59=D | 82=1136.50; 59=73.50 |
| PREST | restaurant, d=0, 100 at 12% | 82=B+V | 82=112.00; no 59 |
| PHOT | hotel, d=0, 100 at 12% (from 2026-03-01) | 82=B+V | 82=112.00; no 59 |
| PREC | reception, d=0 | 82=B+V | 82=1210.00; no 59 |
| PGIFT | gift, unit price 50 EUR or more excl. VAT, d=0 | 82=B+V | 82=1210.00 |
| PEX | exempt supplier (insurance, bank, art. 44) | PG=B | 82=1000.00 |
| PFR | Belgian franchise supplier, no VAT | PG=B | 82=1000.00 |
| PCO | co-contractor (immovable work) | PG=B+N, 87=B, 56=V, 59=D | 82=1000.00; 87=1000.00; 56=210.00; 59=210.00 |
| PEUG | intra-EU goods | PG=B+N, 86=B, 55=V, 59=D | 81=1000.00; 86=1000.00; 55=210.00; 59=210.00 |
| PEUS | EU service, general rule | 82=B+N, 88=B, 55=V, 59=D | 82=1000.00; 88=1000.00; 55=210.00; 59=210.00 |
| PEUS50 | EU service, car related, d=0.5 | same | 82=1105.00; 88=1000.00; 55=210.00; 59=105.00 |
| PNEU | non-EU service | 82=B+N, 87=B, 56=V, 59=D | 82=1000.00; 87=1000.00; 56=210.00; 59=210.00 |
| PEUI | EU supplier, special place rule (work on Belgian immovable) | 82=B+N, 87=B, 56=V, 59=D | same as PNEU |
| PIMPL | import WITH ET14000 (B = customs value incl. duties) | PG=B+N, 87=B, 57=V, 59=D | 81=1000.00; 87=1000.00; 57=210.00; 59=210.00 |
| PIMP | import WITHOUT ET14000, VAT paid at customs | PG=B+N, 59=D on import document in the declarant's name | 81=1000.00; 59=210.00 |
| PFV | foreign VAT charged abroad | 82=B+foreign VAT [I]; never 59; refund procedure | French hotel 100+10: 82=110.00 |
| PEUF | EU supplier under small-business franchise, or EU private seller | PG=B only, no 86/55 | 81=1000.00 |

The rate for reverse charge is the BELGIAN rate of the good or service, never the supplier's.

### 3.3 Credit notes received
| code | on | grids | example |
|---|---|---|---|
| CP-D | domestic, VAT shown | PG-=(B+N), 85=B, 63=D | 81 -1000.00; 85=1000.00; 63=210.00 |
| CP-50 | 50% car cost | same | 82 -1105.00; 85=1000.00; 63=105.00 |
| CP-0 | non-deductible cost (restaurant 100 at 12%) | same, D=0 | 82 -112.00; 85=100.00; no 63 |
| CP-86 | intra-EU goods | PG-=(B+N), 86-=B, 84=B, 62=V, 61=D | 81 -1000.00; 86 -1000.00; 84=1000.00; 62=210.00; 61=210.00 |
| CP-88 | EU service | PG-=(B+N), 88-=B, 84=B, 62=V, 61=D | 82 -1000.00; 88 -1000.00; 84=1000.00; 62=210.00; 61=210.00 |
| CP-87 | co-contractor, non-EU | PG-=(B+N), 87-=B, 85=B, 62=V, 61=D | 82 -1000.00; 87 -1000.00; 85=1000.00; 62=210.00; 61=210.00 |
| CP-NV | no VAT shown, fully deducting customer | PG-=B, 85=B | 82 -1000.00; 85=1000.00 |

For CP-86/87/88, 61 and 62 MAY both be omitted when the VAT was fully and rightly deducted and it is not an investment good. Never use 63 there. Choose one policy per client file [D: always fill both].

### 3.4 Official regression examples (notice)
- IC acquisition 2,500, 21%, d=0.70: 81=2657.50; 86=2500.00; 55=525.00; 59=367.50. Credit note 250: 81 -265.75; 84=250.00; 86 -250.00; 61=36.75; 62=52.50.
- Car 25,000, 20% private, natural person: 83=21575.00; 59=2625.00. Credit note 2,500: 83 -2157.50; 85=2000.00; 63=262.50. (Note: here 85 follows the professional part, unlike a company.)
- Car 25,000, 30% private, natural person: 83=18550.00; 59=2625.00. If intra-EU also 86=25000.00; 55=5250.00.
- Goods 25,000 at 6% and credit note 2,500: 81=22500.00; 85=2500.00; 59=1500.00; 63=150.00.
- Sale 25,000 at 6% and credit note 2,500: 01=25000.00; 54=1500.00; 49=2500.00; 64=150.00.

### 3.5 Full return test
Sales 10,000 at 21%; co-contractor sale 5,000; credit note issued 1,000 at 21%; goods 4,000 at 21%; co-contractor purchase 1,000; car cost 1,000 at 50%.
Expected: 03=10000.00; 45=5000.00; 49=1000.00; 81=4000.00; 82=2105.00; 87=1000.00; 54=2100.00; 56=210.00; XX=2310.00; 59=1155.00; 64=210.00; YY=1365.00; **71=945.00**; 72 blank.

## 4. Deduction rules
Conditions [P, AR3 art. 3]: compliant invoice addressed to the declarant; import document for imports; for reverse charge, the document plus the VAT declared due in the return.

| category | max d | notes |
|---|---|---|
| car and ALL related costs (fuel, charging, lease, maintenance, tyres, parts) | 0.50 cap [P] | real d = client parameter: logbook, formula ((km commute x2x200+6000) private), or 35% flat [S] |
| not capped: MMA >3500 kg, >8 passenger seats, ambulance, campers, light vans (technical definition), mopeds/motorcycles, dealer stock, rental fleet, paid passenger transport, vehicles not registrable | business use [P] | vehicle flag in client master data |
| restaurant, hotel, food and drink consumed on the spot | 0 [P] | exceptions: staff performing a supply or service outside the enterprise; taxpayers reselling the same service |
| reception costs | 0 [P] | advertising case law: human decision |
| manufactured tobacco | 0 [P] | always |
| spirits | 0 [P] | except resale, use in a service, samples/tastings |
| gifts | full if unit price < 50.00 excl. VAT and not resaleable [P] | otherwise 0; tobacco and spirits always 0 |
| mixed-use investment goods | business % only [P] | |
| mixed/partial taxpayer | client pro rata | human sets it |
| franchise taxpayer | 0 [P] | no periodic return |

Company car private use: human sets the parameter; the agent must refuse to post a car cost if no d is configured.

**Time limit** [P, AR3 art. 4]: usable only in a return filed by 31 December of year(chargeability)+3. 2023 VAT: filed by 2026-12-31, i.e. monthly Nov 2026 or quarterly Q3 2026 at the latest. Rule: block deduction if today > limit; warn if under 90 days [D].

## 5. Filing [P]
- Monthly: 20th of next month. Quarterly: 25th of month after the quarter, if turnover <= 2,500,000 EUR and no monthly intra-EU listing.
- Error before deadline: file a replacement. After deadline: correct in the first following return (61/62, or the base grids).
- Non-filing: substitute return proposal, minimum 2,100 EUR.
- Annual client listing by 31 March; box "nil listing" in the last return of the year.
- Payment since 2026-05-01: VAT provisions account BE41 6792 0036 4210 [S]. The agent never pays.

## 6. Invoice checks (AR n°1 art. 5 §1) [P]
Required: issue date; unique sequential number; supplier name, address, VAT number; customer name, address, VAT number; customer EU VAT number for EU services/supplies; date of taxable event or payment if different from issue date; usual description and quantity/object; vehicle data and plate when relevant; per rate or exemption: base, unit price excl. VAT, discounts; rates and total VAT in EUR; exemption reference; reference to earlier documents.

Exact mentions:
- Reverse charge: `Autoliquidation`
- Self-billing: `Autofacturation`
- Franchise: `Régime particulier de la franchise de taxe`
- Margin: `Régime particulier - Biens d'occasion` / `Régime particulier - Objets d'art` / `Régime particulier - Objets de collection et d'antiquité`
- Travel: `Régime particulier - Agences de voyages`
- Credit note (AR4): `T.V.A. à reverser à l'Etat dans la mesure où elle a été initialement déduite`
- Co-contractor art. 20: `Autoliquidation : En l'absence de contestation par écrit, dans un délai d'un mois à compter de la réception de la facture, le client est présumé reconnaître qu'il est un assujetti tenu au dépôt de déclarations périodiques. Si cette condition n'est pas remplie, le client endossera, par rapport à cette condition, la responsabilité quant au paiement de la taxe, des intérêts et des amendes dus.`
- 6% renovation (>= 10 years): `Taux de T.V.A.: En l'absence de contestation par écrit, dans un délai d'un mois à compter de la réception de la facture, le client est présumé reconnaître que (1) les travaux sont effectués à un bâtiment d'habitation dont la première occupation a eu lieu au cours d'une année civile qui précède d'au moins dix ans la date de la première facture relative à ces travaux, (2) qu'après l'exécution de ces travaux, l'habitation est utilisée, soit exclusivement soit à titre principal comme logement privé et (3) que ces travaux sont fournis et facturés à un consommateur final. Si au moins une de ces conditions n'est pas remplie, le taux normal de T.V.A. de 21 p.c. sera applicable et le client endossera, par rapport à ces conditions, la responsabilité quant au paiement de la taxe, des intérêts et des amendes dus.`
- Heat pump 6% (< 10 years): analogous text in AR20 art. 1quater/1 §2 5°.

Match mentions in FR, NL, DE and EN after accent and case folding [D]; e.g. NL `Btw verlegd`, EN `Reverse charge` (equivalents not re-read in this research).

Co-contractor scope (art. 20): immovable work (construction, conversion, maintenance, cleaning, demolition) and supply-and-fix of heating/AC, sanitary, electrical (not lamps), alarm, telephone, kitchen/bathroom cabinets and hoods, external shutters, wall/floor coverings, plus staff provided for these. Conditions: supplier established in Belgium, customer files periodic returns. Supply WITHOUT fixing is a normal sale.

Issue deadline: 15th of the month after the taxable event or payment.
Simplified invoice (art. 13): allowed if <= 100 EUR excl. VAT, or sector case, corrective document, franchise. Minimum: date and number; supplier name, address, VAT number; customer VAT number or name and address; type of goods/services; base per rate and VAT total. Not for intra-EU supplies or reverse charge. A till receipt that does not identify the customer is not enough to deduct.

E-invoicing: since 2026-01-01 domestic B2B invoices are structured (Peppol BIS UBL, or other EN 16931 format by agreement). A PDF with all mentions does not in principle block deduction (circular 2026/C/65), but flag it.

## 7. Check-digit algorithms
```python
import re

def be_vat(s):
    n = re.sub(r'\D', '', s)
    if len(n) == 9: n = '0' + n
    return len(n) == 10 and n[0] in '01' and (int(n[:8]) + int(n[8:])) % 97 == 0

def ogm(s):
    n = re.sub(r'\D', '', s)
    return len(n) == 12 and int(n[10:]) == (int(n[:10]) % 97 or 97)

def iban(s):
    s = re.sub(r'\s', '', s).upper()
    if not re.fullmatch(r'[A-Z]{2}\d{2}[A-Z0-9]{11,30}', s): return False
    if int(''.join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 != 1: return False
    if s[:2] != 'BE': return True
    b = s[4:]
    return len(s) == 16 and b.isdigit() and int(b[10:]) == (int(b[:10]) % 97 or 97)

assert be_vat('BE 0403.019.261') and be_vat('0428759497') and not be_vat('0431150351')
assert be_vat('1000000120')  # synthetic, leading 1
assert ogm('+++010/8068/17183+++') and ogm('+++000/0000/00097+++')
assert iban('BE68 5390 0754 7034') and iban('BE41 6792 0036 4210')
```
A valid check digit does not prove the number is active: confirm by VIES/KBO lookup. Enterprise number display: 0403.019.261; VAT number: BE0403019261; OGM display: +++010/8068/17183+++.
If the supplier IBAN differs from the one stored in the master data, block automatic posting and raise a fraud alert [D].

## 8. Rounding
- Law [P, AR8]: round to the cent, half up (third decimal 5 or more goes up). Use Decimal with ROUND_HALF_UP, never float.
- Structured e-invoice: per VAT category, VAT = round(sum of bases x rate, 2).
- Other invoices: rounding per document in principle, per line/rate optionally.
- Tolerance [D, to be approved by the accountant]: structured 0.01 per rate; PDF/scan max(0.02, 0.01 x number of lines). Beyond that: human review.
- Always book the VAT printed on the document, not the recomputed one. VAT charged above the correct legal rate is not safely deductible: flag.
- Reverse charge: VAT is computed by us, V = round(B*r,2).

## 9. Franchise regime (small business)
- Threshold 25,000 EUR Belgian annual turnover in 2026, prorated by days in the starting year [P]. 2027: 26,000, then +1,000 a year to 30,000 in 2031 [S; law published M.B. 2026-10-07].
- Overrun up to 10% (25,000.01 to 27,500.00 in 2026): normal regime from 1 January next year, notify by 15 December. Over 10%: normal regime at once, from the operation that crosses, in full [P].
- Excluded: VAT groups, habitual immovable work, operations needing the registered cash register receipt, listed scrap/waste [P].
- No VAT on invoices, mention required, no deduction, no periodic return. Annual turnover report by 31 March, "0" if nil [P].
- Cross-border franchise numbers carry the suffix "EX" [P]: such a supplier charges no VAT; do not self-assess as a normal intra-EU acquisition without review.

## 10. Decision order for a purchase
1. Document type: invoice, credit note, or other. Non-invoices (pro forma, reminder, order, statement) are never posted.
2. Is the declarant the addressee (VAT number match)? If not, stop.
3. Duplicate check: supplier + number + date + total.
4. Supplier country from VAT number:
   - BE, VAT charged: domestic.
   - BE, no VAT: reverse-charge mention => PCO; franchise mention => PFR; art. 44 => PEX; otherwise human.
   - EU, no VAT: goods => PEUG; service => PEUS; immovable in Belgium => PEUI.
   - EU, foreign VAT charged: PFV and flag.
   - Non-EU: service => PNEU; goods => wait for the import document (ET14000 => PIMPL, otherwise PIMP). Never post import VAT from the supplier's commercial invoice.
5. Nature => 81/82/83 and deduction category => d (section 4).
6. Rate validity on chargeability date (section 1).
7. Arithmetic: sum bases + VAT = total, VAT per rate in tolerance.
8. Compute grids by formulas. Verify invariants.

## 11. Invariants (hard stop if false)
- 54 = 6%x01 + 12%x02 + 21%x03 within the accumulated rounding tolerance; 54 is blank if 01-03 are blank.
- 55 > 0 implies 86 or 88 > 0 (or a carry-over or rounding note); 56 or 57 > 0 implies 87 > 0.
- 63 <= 21% x 85; 64 <= 21% x 49.
- 59 <= input VAT on documents + 55 + 56 + 57 of the same documents.
- XX, YY, and 71/72 recomputed exactly; never both 71 and 72; 65, 66, 91 blank; no negative grid.
- 44+46-48 reconciles with the intra-EU listing for the period (timing differences explained).
- Every grid amount traces to document ids; the VAT accounts in the ledger equal the grids.

## 12. Always send to the human, whatever the confidence
Advertising meals/receptions; car without configured d; first invoice of a supplier; IBAN change; mixed taxpayer; investment goods and revisions; immovable rate claims (6%/12%, demolition); ABC chains; foreign VAT; import documents; margin/travel/farmer regimes; VAT groups; invoice older than the deduction limit; rate inconsistent with section 1; missing mandatory mention; corrections in 61/62.

Review note fields [D]: situation code, grids with amounts, rate and d used with the legal reference, failed and passed checks, score, and the one question the human must answer.

## 13. Sample test rows (CSV; amounts in EUR)
```
id,code,doc_type,supplier_country,base,rate,vat_doc,d,expected_grids
1,P82,invoice,BE,1000.00,21,210.00,1,"82=1000.00;59=210.00"
2,PCAR50,invoice,BE,1000.00,21,210.00,0.5,"82=1105.00;59=105.00"
3,PREST,invoice,BE,100.00,12,12.00,0,"82=112.00"
4,PCO,invoice,BE,1000.00,21,0.00,1,"82=1000.00;87=1000.00;56=210.00;59=210.00"
5,PEUG,invoice,DE,1000.00,21,0.00,1,"81=1000.00;86=1000.00;55=210.00;59=210.00"
6,PEUS,invoice,IE,1000.00,21,0.00,1,"82=1000.00;88=1000.00;55=210.00;59=210.00"
7,PNEU,invoice,US,1000.00,21,0.00,1,"82=1000.00;87=1000.00;56=210.00;59=210.00"
8,PIMPL,import_doc,CN,1000.00,21,0.00,1,"81=1000.00;87=1000.00;57=210.00;59=210.00"
9,PFR,invoice,BE,1000.00,0,0.00,0,"82=1000.00"
10,CP-D,credit_note,BE,1000.00,21,210.00,1,"81=-1000.00;85=1000.00;63=210.00"
11,CP-50,credit_note,BE,1000.00,21,210.00,0.5,"82=-1105.00;85=1000.00;63=105.00"
12,CP-88,credit_note,IE,1000.00,21,0.00,1,"82=-1000.00;88=-1000.00;84=1000.00;62=210.00;61=210.00"
13,S21,sale,,1000.00,21,210.00,,"03=1000.00;54=210.00"
14,SCO,sale,,1000.00,0,0.00,,"45=1000.00"
15,CS-T,sale_credit_note,,1000.00,21,210.00,,"49=1000.00;64=210.00"
```
Negative values are per-document deltas; only period totals must be non-negative.
Scale by generating rows from the section 3 formulas with random bases, rates and d, using synthetic VAT numbers that pass mod 97.

## 14. Sources
Fisconetplus documents: https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/{guid}
- AR1 f40fcdb4-bda5-4900-a0a8-32e863f92a8f; AR1 Annex II 94a6c817-7ded-4678-986f-9886d0345a94
- AR3 317cf0ee-0755-455e-9c1c-4c3292b07ca7; AR4 406bba99-9861-449e-8c4e-64083081ae50; AR8 bd33b8ee-9239-45ae-b4c3-7a8a68b24793
- AR19 2273622f-bc8c-45a9-b936-aa36d7fbed21; AR20 b38e1cae-8676-4324-9ef8-2ef04ffee07d; AR59 86df0dc5-10de-487d-a810-6e63439cb618
- CTVA 45 fd4293cf-8044-44f3-bd88-6972bebd5952; 53 3295c43b-f632-4c76-af1c-21d249b36cf3; 56bis afb76406-fec7-413f-8e3b-c2716e413a3b; 56ter 2df474a0-20a4-48cc-911b-298afbc32486
- Circular 2026/C/65 a84756de-acd8-4d59-8f5f-863c4dc33ee0


## Sourced facts
- [primary-source] Official description of all VAT return grids (00,01,02,03,44-49,54-57,59,61-64,71,72,81-88) is AR n°1 Annex II, text in force since 10.04.2021 and still the version attached to AR n°1 as coordinated to 10.01.2026. Grids 65 and 66 are reserve grids, not to be completed. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/94a6c817-7ded-4678-986f-9886d0345a94)
- [primary-source] Grid 91 (December advance) is now a reserve grid that must not be completed; AR n°1 art. 19 (the December advance) was repealed from 10.04.2021. Pages that still describe a December advance in grid 91 are outdated. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/94a6c817-7ded-4678-986f-9886d0345a94)
- [primary-source] Grids 81/82/83 are declared excluding DEDUCTIBLE VAT only, net of credit notes received; non-deductible VAT is therefore part of the amount. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/94a6c817-7ded-4678-986f-9886d0345a94)
- [primary-source] Detailed filling rules and official worked examples (credit notes, 61/62 for reverse-charge credit notes, private use, ABC, ET14000) come from the SPF explanatory notice of January 2014; the grid list was confirmed unchanged in 2026, the notice itself has not been re-issued in the version found. (https://download.noalyss.eu/Documentation/notice-d%c3%a9taill%c3%a9e-declaration-tva-belgique.pdf)
- [secondary] The same grids are still implemented for Belgium in current software documentation (page dated 2026-11-27). (https://learn.microsoft.com/en-us/dynamics365/finance/localizations/emea-bel-vat-declaration-belgium)
- [primary-source] Belgian rates are 21% (standard), 6% (Table A), 12% (Table B) and 0% (Table C), AR n°20 art. 1. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [primary-source] In force from 01.03.2026: furnished accommodation (with or without breakfast) and camping pitches are in Table B IV (12%); Table A XXX (6%) is repealed. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [secondary] The accommodation transition (6% if booked by 28.02.2026 and VAT chargeable by 30.06.2026) has expired. (https://blog.forumforthefuture.be/fr/article/circulaire-2026c58-relative-au-taux-reduit-de-tva-applicable-a-la-fourniture-de-logements-meubles-et-a-la-mise-a-disposition-demplacements-pour-le-camping/31152)
- [primary-source] In force from 01.03.2026: phytopharmaceutical products moved from 12% to 21% (Table B III repealed); fertilizers mixed with phytopharmaceutical products are excluded from 6%. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [secondary] Announced increases for takeaway/prepared meals, culture/sport/leisure admission (6 to 12%) and the cut for non-alcoholic drinks in horeca (21 to 12%) were withdrawn until further notice and never entered into force. (https://www.ey.com/en_be/technical/tax/tax-alerts/2026/belgian-vat-rates-changes-coming-up-recent-clarifications-and-updates)
- [primary-source] The AR n°20 text itself still lists, at 6%, food products (A X) and admission to cultural, sports and entertainment facilities (A XXVIII), and at 12% restaurant and catering services excluding drinks (B I). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [secondary] The federal government dropped its 2027 VAT reform on 15.10.2026; no further rate change was found for 2026. (https://www.vrt.be/vrtnws/fr/2026/10/15/budget-federal-de-wever-abandonne-la-reforme-de-la-tva-et-se-c/)
- [primary-source] Coal, lignite and coke: 21% since 29.07.2025 (Table B VIII repealed by law of 18.07.2025 art. 54). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [secondary] Fossil-fuel boilers (gas, oil, coal, hybrids; specific part) are excluded from the 6% renovation rate since 29.07.2025; the transition for contracts signed before that date ended 30.06.2026. (https://blog.forumforthefuture.be/fr/article/tva-renovation-2026-chaudiere-a-21-pompe-a-chaleur-a-6-oui-les-taux-applicables-a-votre-habitation-sont-multiples-et-varies/32299)
- [primary-source] Heat pumps supplied with installation in dwellings under 10 years old: 6% from 01.01.2026 to 31.12.2030, with conditions and a mandatory invoice mention (AR n°20 art. 1quater/1). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [secondary] Demolition-reconstruction at 6% also covers sales by developers since 01.07.2025 (max 175 m2, owner-occupier or long-term rental) with prior declaration. (https://www.bakermckenzie.com/en/insight/publications/alerts/2025/08/belgium-vat-on-the-sale-of-newly-reconstructed-buildings)
- [primary-source] Electricity and natural gas: 6% only under a non-professional (residential) contract; professional contracts are outside the reduced rate and fall at 21% (AR n°20 Table A XIV). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/b38e1cae-8676-4324-9ef8-2ef04ffee07d)
- [primary-source] CTVA art. 45 §2: for motor vehicles for transport of persons and/or goods, including related goods and services, deduction can never exceed 50%, subject to listed vehicle exceptions. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/fd4293cf-8044-44f3-bd88-6972bebd5952)
- [primary-source] CTVA art. 45 §3: no deduction for manufactured tobacco, spirits (with exceptions), lodging/food/drink (with two exceptions) and reception costs. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/fd4293cf-8044-44f3-bd88-6972bebd5952)
- [secondary] Car deduction methods: logbook, commuting formula (distance x 2 x 200 + 6,000 private km), or 35% flat rate, always capped at 50%. (https://www.myfid.be/ressources/comptabilite/tva-voitures-societe/)
- [primary-source] Low-value business gifts: purchase price under 50 EUR excluding VAT and not resaleable by the recipient (AR n°59 art. 1). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/86df0dc5-10de-487d-a810-6e63439cb618)
- [secondary] Supreme Court 15.06.2012 allowed deduction of food/drink and reception costs in an advertising context, which the administration disputed for food and drink. (https://www.lexgo.be/fr/actualites-et-articles/1251-tva-supportee-sur-les-frais-de-restauration-dans-un-cadre-publicitaire-deductibilite-confirmee)
- [primary-source] Late deduction must be claimed in a return FILED before the end of the third calendar year following the year in which the VAT became chargeable (AR n°3 art. 4). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/317cf0ee-0755-455e-9c1c-4c3292b07ca7)
- [primary-source] Since 2026 the invoice supporting the deduction must comply with art. 53 §2 or §2bis; the administration accepts in principle that a PDF/paper invoice with all mandatory mentions does not by itself block deduction, fines remaining possible. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/a84756de-acd8-4d59-8f5f-863c4dc33ee0)
- [primary-source] Mandatory invoice mentions are listed in AR n°1 art. 5 §1 (1° to 12°), simplified invoice in art. 13, co-contractor scope and wording in art. 20, structured e-invoice in art. 13ter (from 01.01.2026), issue deadline in art. 4 (15th of following month). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/f40fcdb4-bda5-4900-a0a8-32e863f92a8f)
- [primary-source] Credit notes must carry the mention 'T.V.A. à reverser à l'Etat dans la mesure où elle a été initialement déduite' (AR n°4 art. 4). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/406bba99-9861-449e-8c4e-64083081ae50)
- [primary-source] Filing deadlines (AR n°1 art. 17, text from 10.01.2026): monthly by the 20th of the following month; quarterly by the 25th of the month after the quarter if annual turnover is at most 2,500,000 EUR excl. VAT and no monthly intra-EU listing is due. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/f40fcdb4-bda5-4900-a0a8-32e863f92a8f)
- [primary-source] A material error found after the filing deadline is corrected in the first following return; before the deadline a replacement return for the same period is filed (AR n°1 art. 17 §4). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/f40fcdb4-bda5-4900-a0a8-32e863f92a8f)
- [primary-source] VAT is rounded to the cent (half up); structured e-invoices follow EN 16931 rounding (AR n°8 as in force 01.01.2026). No numeric euro tolerance for invoice VAT differences was found in law. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/bd33b8ee-9239-45ae-b4c3-7a8a68b24793)
- [primary-source] Small-business exemption threshold is 25,000 EUR annual Belgian turnover in 2026 (CTVA art. 56ter, text from 01.03.2026), modified from 01.01.2027 by art. 26 of the law of 23.09.2026, M.B. 07.10.2026. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/2df474a0-20a4-48cc-911b-298afbc32486)
- [secondary] The franchise threshold rises by 1,000 EUR a year from 26,000 in 2027 to 30,000 in 2031. (https://blog.forumforthefuture.be/fr/article/regime-petite-entreprise-le-seuil-passera-progressivement-a-30.000-eur/32554)
- [primary-source] Franchise overrun (AR n°19 art. 5): up to 10% over the threshold, normal regime from 1 January of the next year; more than 10% over, normal regime immediately from the first operation that crosses, taken in full. (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/2273622f-bc8c-45a9-b936-aa36d7fbed21)
- [primary-source] Excluded from the franchise: VAT groups, habitual immovable work, habitual operations subject to the registered cash register receipt, habitual supplies of listed scrap/waste; franchise taxpayers cannot deduct input VAT (CTVA art. 56bis, from 02.03.2026). (https://www.minfin.fgov.be/myminfin-web/pages/public/fisconet/document/afb76406-fec7-413f-8e3b-c2716e413a3b)
- [secondary] Belgian VAT number check: the last two digits equal 97 minus (first eight digits mod 97). (https://sources.debian.org/data/main/p/python-stdnum/1.5-1/stdnum/be/vat.py)
- [primary-source] Structured communication OGM-VCS: 10 digits plus 2 check digits = first ten mod 97, with 97 when the remainder is 0. (https://febelfin.be/media/pages/publicaties/2023/febelfin-standaarden-voor-online-bankieren/c4626c3d5a-1738925080/febelfin-aos-ogmvcs_0.pdf)
- [secondary] Belgian IBAN has 16 characters, with the ISO mod-97 check plus the national check digits (first ten BBAN digits mod 97, 0 replaced by 97). (https://sources.debian.org/data/main/p/python-stdnum/2.2-1/stdnum/be/iban.py)
- [secondary] ET14000 licence: conditions are a Belgian VAT number, periodic returns and a linked EORI; import VAT is moved to the return. (https://www.eurofiscalis.com/licence-et-14000-autoliquidation-tva-a-limportation/)
- [secondary] Since 1 May 2026 the VAT provisions account replaces the VAT current account (payment account BE41 6792 0036 4210). (https://blog.oeccbb.be/fr/article/le-compte-provisions-tva-remplace-le-compte-courant.-guide-pratique-pour-la-mise-en-route-au-1er-mai-2026/31047)

## Open questions
- No statutory numeric tolerance for a VAT difference between an invoice and base x rate was found. The tolerances in the spec are engineering choices that a Belgian accountant must approve.
- The detailed filling rules (credit notes on reverse charge, 61/62, negative grids, private share) come from the January 2014 SPF notice. The grid definitions themselves were confirmed in current AR n°1 Annex II, but no newer notice was found.
- Foreign VAT on a purchase (e.g. French hotel): including it in grid 82 is inferred from 'deductible VAT excluded', not read in an explicit official rule.
- Current administrative position on meals and receptions in an advertising context (Cass. 15.06.2012) was not confirmed. Default to 0% deduction and let the human decide.
- The 35% flat rate and the commuting formula for cars were confirmed only in secondary sources; the original circulars were not read.
- One gift per relation per calendar year, and treatment of wine/beer/champagne gifts, are from secondary sources only.
- Year-by-year franchise thresholds 2027-2031 come from a secondary article. The amending law (23.09.2026, M.B. 07.10.2026, art. 26) was seen referenced on Fisconetplus but its text was not read.
- No final 2027 federal budget was found by 2026-12-02. Rates must be re-checked before 01.01.2027, so store rates with validity dates.
- Law of 25.10.2026 (ViDA) changes the Code from 01.01.2027 and 01.07.2029; its effect on grids or invoice mentions was not analysed.
- Filing deadline falling on a weekend or public holiday: the current postponement rule was not confirmed.
- Application of the special farmer regime, margin scheme, travel agents, VAT groups, partial/mixed deduction (general pro rata or actual use) and investment-good revisions was not detailed with examples; route these to the human.
- Physical file format of the return (Intervat XML) was not part of this research.
