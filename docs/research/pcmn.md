# Research: pcmn (2026-12-02)

# Belgian account coding, deduction flags, bookkeeping and confidentiality rules (state of law: 2 Dec 2026)

## 0. Corrections to the brief (read first)
1. **VAT retention is 7 years, not 10.** The 10-year rule (law 20/11/2022) was undone by the law of 18/12/2025 (MB 30/12/2025), art. 97 and 101, for VAT that became due from 1/1/2023. Circular 2026/C/31 confirms it. Income tax (art. 315 and 315bis CIR 92) is also back to 7 years (secondary source).
2. **The PCMN does not define 610-616.** Annex 1 lists only `61`, `617` and `618`. Every "6100 = rent, 6132 = fees" scheme is a convention, not law. The client's own chart in WinBooks always wins.
3. **No free general-purpose LLM is on OpenRouter's zero-data-retention list** (API checked 2/12/2026). NVIDIA's free vision endpoint asks users not to upload confidential information or personal data. Real client documents must not go there. Use synthetic test data only.
4. **All public-authority fines are 0% deductible since 1/1/2020**, including proportional VAT fines.
5. **The 2026 car rules differ between companies (ISOC) and natural persons (IPP).** The order/purchase date decides.

## 1. Account table
Source codes:
- `P` = number and FR/NL names from annex 1 of AR/KB 21/10/2018 (CNC/CBN coordinated text).
- `I` = number and FR name from the IPCF/BIBF "Plan comptable", Nov 2016 (predecessor institute of ITAA), subdivision by nature. **The NL name is our own translation, not an official one.**
- `X` = our proposed sub-account, no published source.

Keywords are heuristics written for this project. They are not legal rules. They are candidates for scoring and never sufficient on their own.

Tax flags are defined in section 3.

### Class 2 - fixed assets (candidate if the capitalisation test in section 4 is met)
| No | FR | NL | Src | Typical suppliers / keywords | Flag |
|---|---|---|---|---|---|
| 200 | Frais de constitution et d'augmentation de capital | Kosten van oprichting, kapitaalverhoging of verhoging van de inbreng | P | notaire acte constitutif, oprichtingsakte, publication des statuts | REVIEW |
| 211 | Concessions, brevets, licences, savoir-faire, marques et droits similaires | Concessies, octrooien, licenties, know-how, merken en soortgelijke rechten | P | perpetual software licence, trademark BOIP, custom development | CAPEX |
| 213 | Acomptes versés (incorporelles) | Vooruitbetalingen | P | deposit on intangible | CAPEX |
| 220 | Terrains | Terreinen | P | notary deed, land | CAPEX REVIEW |
| 221 | Constructions | Gebouwen | P | building works that increase value | CAPEX REVIEW |
| 230 | Installations techniques et machines | Technische installaties en machines | I (PCMN: 23) | machine, compressor, HVAC, oven | CAPEX |
| 232 | Outillage | Uitrusting/gereedschap | I (PCMN: 23) | professional tooling above threshold | CAPEX |
| 240 | Mobilier et matériel de bureau | Meubilair en kantoormateriaal | I (PCMN: 24) | desk, chair, laptop, server, printer, smartphone | CAPEX, IT_PRIVATE |
| 241 | Matériel roulant | Rollend materieel | I (PCMN: 24) | car, van, truck, dealer invoice; split car / light commercial | CAPEX, CAR |
| 252 | Mobilier et matériel roulant (location-financement) | Meubilair en rollend materieel (leasing) | P | leasing financier contract only, not operational lease | REVIEW, CAR |
| 26 | Autres immobilisations corporelles | Overige materiële vaste activa | P | fitting-out of rented premises (convention) | CAPEX REVIEW |
| 27 | Immobilisations corporelles en cours et acomptes versés | Vaste activa in aanbouw en vooruitbetalingen | P | deposit invoice on asset, work in progress | CAPEX |
| 288 | Cautionnements versés en numéraire | Borgtochten betaald in contanten | P | rental guarantee, waarborg | NOT_COST |

### Class 4/5 - counterpart and VAT accounts
| No | FR | NL | Src | Use |
|---|---|---|---|---|
| 400 | Clients | Handelsdebiteuren | P | sales invoices (control account) |
| 404 | Produits à recevoir | Te innen opbrengsten | P | cut-off |
| 406 | Acomptes versés | Vooruitbetalingen | P | advance invoice from supplier (goods/services) |
| 407 | Créances douteuses | Dubieuze debiteuren | P | manual only |
| 411 | TVA à récupérer | Terug te vorderen btw | P | purchases; sub 4110 invoices (I), 4112 VAT current account (I), 4114 regularisations grid 62 (I) |
| 412 | Impôts et versements fiscaux à récupérer | Terug te vorderen belastingen en voorheffingen | P | corporate-tax prepayments if booked on the balance sheet |
| 416 | Créances diverses | Diverse vorderingen | P | private expense to recharge to the manager; sub 4160 current account of managers (I) |
| 440 | Fournisseurs | Leveranciers | P | purchase invoices (control account) |
| 444 | Factures à recevoir | Te ontvangen facturen | P | cut-off |
| 451 | TVA à payer | Te betalen btw | P | sub 4510 sales, 4511 intra-EU, 4512 current account, 4513 co-contractor, 4514 regularisation grid 61, 4515 import deferral (all I) |
| 453 | Précomptes retenus | Ingehouden voorheffingen | P | payroll |
| 454 | Office national de la Sécurité sociale | Rijksdienst voor Sociale Zekerheid | P | ONSS/RSZ |
| 455 | Rémunérations | Bezoldigingen | P | payroll |
| 46 | Acomptes sur commandes | Vooruitbetalingen op bestellingen | P | customer deposits invoiced |
| 489 | Autres dettes diverses | Andere diverse schulden | P | manager current account (credit) |
| 490 | Charges à reporter | Over te dragen kosten | P | invoice covering next year (insurance, subscriptions) |
| 492 | Charges à imputer | Toe te rekenen kosten | P | cut-off |
| 493 | Produits à reporter | Over te dragen opbrengsten | P | sales billed in advance |
| 499 | Comptes d'attente | Wachtrekeningen | P | **agent default when unsure; must be cleared before closing** |
| 55 | Établissements de crédit | Kredietinstellingen | P | bank |
| 57 | Caisses | Kassen | P | cash |
| 58 | Virements internes | Interne overboekingen | P | between own accounts |

### Class 60 - purchases
| No | FR | NL | Src | Keywords | Flag |
|---|---|---|---|---|---|
| 600 | Achats de matières premières | Aankopen van grondstoffen | P | wood, steel, flour (activity-dependent) | - |
| 601 | Achats de fournitures | Aankopen van hulpstoffen | P | consumables used in production, packaging | - |
| 602 | Achats de services, travaux et études | Aankopen van diensten, werk en studies | P | services bought to be resold or built into an order | - |
| 603 | Sous-traitances générales | Algemene onderaannemingen | P | onderaannemer, sous-traitant, "autoliquidation", "btw verlegd", chantier | RC, ART30BIS |
| 604 | Achats de marchandises | Aankopen van handelsgoederen | P | goods for resale, wholesaler | - |
| 605 | Achats d'immeubles destinés à la vente | Aankopen van onroerende goederen bestemd voor verkoop | P | property developer only | REVIEW |
| 6061 | Frais accessoires sur achats - transports | Bijkomende kosten aankopen - vervoer | I | inbound freight | - |
| 6063 | Frais accessoires - droits de douane | Bijkomende kosten - douanerechten | I | customs broker, import duty, SAD/DAU/MRN | - |
| 608 | Remises, ristournes et rabais obtenus (-) | Ontvangen kortingen, ristorno's en rabatten (-) | P | year-end bonus, credit note without return of goods | - |

### Class 61 - services and other goods
| No | FR | NL | Src | Keywords | Flag |
|---|---|---|---|---|---|
| 6111 | Charges locatives constructions | Huurlasten gebouwen | I | loyer, huur, bail, coworking, charges communes, syndic | REVIEW if landlord is the manager |
| 6112 | Charges locatives machines, matériel, outillage | Huurlasten machines, materieel, uitrusting | I | copier lease, tool hire, container | - |
| 6113 | Charges locatives matériel roulant (voitures) | Huurlasten rollend materieel (personenwagens) | I | Ayvens, Arval, Athlon, KBC Autolease, operational/renting | CAR |
| 6114 | Charges locatives matériel roulant (utilitaires) | Huurlasten rollend materieel (bedrijfsvoertuigen) | I | van/truck lease | LCV_CHECK |
| 6116 | Entretien et réparations - constructions | Onderhoud en herstellingen - gebouwen | I | nettoyage, schoonmaak, plumber, electrician, boiler | RC |
| 6117 | Entretien et réparations - machines, matériel, outillage | Onderhoud - machines, materieel, uitrusting | I | maintenance contract | - |
| 6118 | Entretien et réparations - voitures | Onderhoud - personenwagens | I | garage, tyres, carwash, keuring if no separate account | CAR |
| 6119 | Entretien et réparations - utilitaires | Onderhoud - bedrijfsvoertuigen | I | truck/van garage | LCV_CHECK |
| 6120 | Fournitures de bureau et imprimés | Kantoorbenodigdheden en drukwerk | I | paper, toner, Lyreco, Staples | - |
| 6121 | Livres, prospectus et documentation | Boeken en documentatie | I | Wolters Kluwer, newspaper, books (check 0%/6% VAT) | - |
| 6122 | Petit matériel | Klein materieel | I | small equipment under threshold, Brico, Hubo | CAPEX check |
| 6123 | Produits d'entretien | Onderhoudsproducten | I | cleaning products | - |
| 6124 | Produits de consommation non repris en 60 | Verbruiksproducten niet opgenomen in 60 | I | coffee, water for staff | SOCIAL |
| 6125 | Consommation eau | Waterverbruik | I | VIVAQUA, SWDE, De Watergroep, Farys, CILE | PRIVATE_SHARE |
| 6126 | Consommation gaz | Gasverbruik | I | ENGIE, Luminus, TotalEnergies, Eneco (look at EAN/commodity) | PRIVATE_SHARE |
| 6127 | Consommation électricité | Elektriciteitsverbruik | I | same suppliers, kWh; split out EV charging to 6165x | PRIVATE_SHARE |
| 6128 | Consommation mazout | Stookolieverbruik | I | heating oil, stookolie. **Not diesel for cars** | PRIVATE_SHARE |
| 6130 | Commissions sur ventes | Commissies op verkopen | I | agents, Stripe/marketplace commission | F28150 |
| 61320 | Honoraires comptables ou experts-comptables | Erelonen accountants | I | expert-comptable, boekhouder, ITAA no., fiduciaire | F28150? |
| 61321 | Honoraires architectes | Erelonen architecten | I | architecte | CAPEX if linked to building |
| 61324 | Honoraires experts | Erelonen experten | I | consultant, reviseur | F28150? |
| 61325 | Honoraires avocats | Erelonen advocaten | I | avocat, advocaat, provision, dossier | F28150? |
| 61326 | Honoraires notaires | Erelonen notarissen | I | split invoice: fee / registration duty / disbursements | REVIEW |
| 61327 | Honoraires huissiers | Erelonen gerechtsdeurwaarders | I | huissier, deurwaarder | REVIEW (may contain fines/debt) |
| 61330 | Secrétariats sociaux | Sociale secretariaten | I | SD Worx, Securex, Partena, Acerta, Liantis. **Only the service fee**; wages/ONSS go to 62/45 | SPLIT |
| 61331 | Prestations informatiques | Informaticadiensten | I | SaaS, hosting, Microsoft, Google, AWS, Adobe, WinBooks | RC (foreign supplier) |
| 61333 | Bureaux d'études | Studiebureaus | I | engineering | - |
| 61334 | Organismes financiers | Financiële instellingen | I | credit file or guarantee costs | - |
| 61335 | Contrôle technique (voitures) | Technische keuring (personenwagens) | I | autocontrole, autokeuring | CAR |
| 61338 | Redevances et royalties sur licences | Royalty's op licenties | I | royalties, possible withholding tax; SABAM/Unisono | REVIEW |
| 6140 | Assurance incendie | Brandverzekering | I | AG, AXA, Ethias, Allianz, Baloise: incendie/brand. Insurance is VAT-exempt and carries premium tax, not VAT | - |
| 6144 | Assurance matériel roulant (voitures) | Verzekering rollend materieel (personenwagens) | I | RC auto, BA auto, omnium, number plate | CAR |
| 6145 | Assurance matériel roulant (utilitaires) | Verzekering rollend materieel (bedrijfsvoertuigen) | I | van/truck | LCV_CHECK |
| 6146 | Assurance responsabilité civile | BA-verzekering | I | RC exploitation, BA uitbating | - |
| 6147 | Assurance resp. risques professionnels | Beroepsaansprakelijkheid | I | RC professionnelle | - |
| 6150 | Transport sur vente | Vervoer op verkopen | I | DHL, GLS, DPD, carrier for outgoing goods | - |
| 6160 | Frais postaux | Portkosten | I | bpost stamps (VAT-exempt universal service) vs parcels (VAT) | - |
| 61620 | Téléphone, GSM | Telefoon, gsm | I | Proximus, Orange, Telenet, VOO, Scarlet, BASE | IT_PRIVATE |
| 61621 | Télex, fax, Internet | Internet | I | internet line | IT_PRIVATE |
| 61650 | Frais de déplacement (carburant et financement) | Verplaatsingskosten (brandstof en financiering) | I | Q8, Shell, TotalEnergies station, Esso, Lukoil, DATS 24, fuel card; add sub-accounts per plate, and petrol/diesel vs electricity | CAR_FUEL |
| 61651 | Frais de déplacement (autres frais) | Verplaatsingskosten (andere) | I | SNCB/NMBS, taxi, parking (car-linked), toll, km allowance | CAR for parking |
| 61652 | Publicité, annonces | Publiciteit, advertenties | I | Google Ads, Meta, printer, sponsoring with advertising in return | RC |
| 61653 | Participation aux foires, expositions | Beurzen en tentoonstellingen | I | stand, salon, beurs | split catering |
| 61654 | Cadeaux professionnels | Relatiegeschenken | I | wine, chocolate, hamper, gift voucher | GIFT |
| 61655 | Cotisations | Bijdragen, lidgelden | I | UCM, UNIZO, VOKA, professional body, sector federation | - |
| 61656 | Dons, libéralités | Giften, liberaliteiten | I | don, gift to association without advertising | DONATION |
| 61657 | Frais de déplacement à l'étranger | Verplaatsingskosten buitenland | I | hotel, airline, Booking | SPLIT meals 69% |
| 61658 | Frais de réception (déductibilité limitée) | Receptiekosten (beperkt aftrekbaar) | I | traiteur, catering, cocktail, flowers, drinks for clients | RECEPTION |
| 61659 | Frais de réception (déductibilité illimitée) | Receptiekosten (volledig aftrekbaar) | I | only by human decision | REVIEW |
| 6166 | Frais de restaurant | Restaurantkosten | X (no separate IPCF account in 616) | restaurant, brasserie, ticket TVA, addition, couverts | RESTAURANT |
| 6170 | Personnel intérimaire | Uitzendkrachten | I (617=P) | Randstad, Adecco, Manpower, Tempo-Team | - |
| 618 | Rémunérations... des administrateurs, gérants et associés actifs non attribuées en vertu d'un contrat de travail | Bezoldigingen... van bestuurders, zaakvoerders en werkende vennoten, niet uit hoofde van een arbeidsovereenkomst | P | manager pay, EIP/IPT pension premium, social contributions paid for the manager | REVIEW |

### Class 62 - staff (mostly from payroll, not invoices)
| No | FR | NL | Src | Keywords | Flag |
|---|---|---|---|---|---|
| 6202 / 6203 | Employés / Ouvriers | Bedienden / Arbeiders | P | payroll journal | payroll |
| 621 | Cotisations patronales pour assurances sociales | Werkgeversbijdragen voor sociale verzekeringen | P | ONSS/RSZ | payroll |
| 622 | Primes patronales pour assurances extra-légales | Werkgeverspremies voor bovenwettelijke verzekeringen | P | group insurance, hospitalisation | REVIEW |
| 6230 | Assurance légale accidents du travail | Arbeidsongevallenverzekering | I | accident du travail, arbeidsongevallen | - |
| 6231 | Service médical | Medische dienst | I | Mensura, Cohezio, Liantis prevention | - |
| 6235 | Vêtements de travail | Werkkledij | I | safety shoes, uniform; city clothes are 0% | CLOTHING |
| 6236 | Frais de formation | Opleidingskosten | I | course, seminar (split meals) | SPLIT |
| 6237 | Titres-repas (quote-part patronale) | Maaltijdcheques (werkgeversbijdrage) | I | Pluxee, Edenred, Monizze: split face value from service fee | MEALVOUCHER |
| 6239 | Autres avantages sociaux | Andere sociale voordelen | I | staff gifts, eco-cheques | SOCIAL |

### Class 64-67
| No | FR | NL | Src | Keywords | Flag |
|---|---|---|---|---|---|
| 6400 | Précompte immobilier | Onroerende voorheffing | I (640=P Charges fiscales d'exploitation / Bedrijfsbelastingen) | avertissement-extrait de rôle, aanslagbiljet | deductible |
| 6402 | Taxe de circulation - voitures | Verkeersbelasting - personenwagens | I | taxe de circulation, BIV/TMC | CAR or REGIONAL: REVIEW |
| 6404 | Taxes régionales | Gewestbelastingen | I | regional tax | REGIONAL 0% |
| 6405 | Droits d'enregistrement et publication légale | Registratierechten en wettelijke publicatie | I | Moniteur belge, NBB annual-accounts filing, BCE/KBO | - |
| 6406 | Taxes provinciales et communales | Provincie- en gemeentebelastingen | I | commune, gemeente, enseignes | deductible |
| 6407 | TVA non déductible | Niet-aftrekbare btw | I | see section 2 | - |
| 6408 | Droits de douane et accises | Douanerechten en accijnzen | I | duties | deductible |
| 6450 | Pénalités et amendes non déductibles | Niet-aftrekbare boetes | I (643-648=P Charges d'exploitation diverses / Diverse bedrijfskosten) | amende, boete, PV, GAS/SAC, VAT fine | FINE 0% |
| 6470 | Pertes sur créances | Verliezen op vorderingen | I | manual; PCMN 642 for realised losses on trade receivables | REVIEW |
| 6500 | Intérêts, commissions et frais afférents aux dettes | Rente, commissies en kosten verbonden aan schulden | P | loan interest, credit fee; car financing has its own rule | - |
| 654 | Différences de change | Wisselresultaten | P | FX at payment | - |
| 657 | Charges financières diverses (657 à 658) | Diverse financiële kosten (657 tot 658) | P | bank account fees, card fees, transfer fees, discounts granted. Choice of account is our convention | - |
| 664 | Autres charges d'exploitation non récurrentes (664 à 667) | Andere niet-recurrente bedrijfskosten | P | exceptional claim | REVIEW |
| 6700 | Impôts et précomptes dus ou versés | Verschuldigde of gestorte belastingen en voorheffingen | P | ISOC/VenB prepayments (VA) | INCOMETAX 0% |
| 6710 | Suppléments d'impôts dus ou versés | Verschuldigde of gestorte belastingsupplementen | P | assessment of prior year | INCOMETAX 0% |

### Class 70-75 - sales
| No | FR | NL | Src |
|---|---|---|---|
| 700 à 707 | Ventes et prestations de services | Verkopen en dienstprestaties | P |
| 7000/7001/7002/7003 | Ventes TVA 0/6/12/21 % | Verkopen btw 0/6/12/21 % | I |
| 7005 | Ventes co-contractant | Verkopen medecontractant | I |
| 70060 / 70061 | Ventes / services intracommunautaires | Intracommunautaire leveringen / diensten | I |
| 7007 | Ventes hors Union européenne | Verkopen buiten de EU | I |
| 708 | Remises, ristournes et rabais accordés (-) | Toegekende kortingen, ristorno's en rabatten (-) | P |
| 740 | Subsides d'exploitation et montants compensatoires | Bedrijfssubsidies en compenserende bedragen | P |
| 741 | Plus-values sur réalisations courantes d'immobilisations corporelles | Meerwaarden op de courante realisatie van materiële vaste activa | P |
| 743 à 749 | Produits d'exploitation divers (recharged costs, ATN/VAA contributions) | Diverse bedrijfsopbrengsten | P |
| 756 à 759 | Produits financiers divers (discounts received) | Diverse financiële opbrengsten | P |

## 2. Account-selection algorithm (deterministic first)
1. Load the client's real chart from WinBooks. Never emit an account that is absent from it. Keep one mapping table per client: `concept -> client account`. The table above only provides defaults.
2. Order of evidence: (a) supplier history: same VAT number, same line type, human-validated; (b) client-specific rule; (c) keyword and supplier table; (d) LLM suggestion, restricted to an enumerated list of valid accounts.
3. If (d) is the only evidence, or (a) to (c) disagree, set status `REVIEW`. If no candidate exists, use `499`, which blocks posting until a human decides.
4. Split a document per line when lines carry different accounts, VAT regimes or deduction flags. Typical cases: hotel with meals, social secretariat, notary, meal vouchers, energy with EV charging, seminar with lunch.
5. Non-deductible VAT: for a fixed asset it is part of acquisition value (art. 3:14 AR 29/4/2019, restated in CNC draft update of advice 2013/9). For costs, default to the same cost account as the net amount, because the 69%/50% limits apply to cost including non-deductible VAT. Account 6407 is the alternative convention. Set once per client.
6. A later VAT revision on an asset goes to 640, or to 743-749 if positive. It does not adjust asset value.
7. Credit notes use the same accounts as the original, with the sign reversed, and must reference the original invoice.

## 3. Income-tax flags to show the reviewer (book the full cost; the limit is applied in the tax return, not the ledger)
Disallowed-expense (DNA/VU) codes are from a secondary source.

| Flag | Income tax | VAT (note only) | DNA code | Reviewer text must ask |
|---|---|---|---|---|
| RESTAURANT | 69% deductible, 31% disallowed, incl. non-deductible VAT | normally 0% | 1208 | Guests, purpose, link with activity? A till receipt alone does not prove business character. Weekend? |
| RECEPTION | 50%, incl. non-deductible VAT | 0%, except costs that directly promote specific products | 1207 | Was it consumed in a restaurant (then 69%)? Publicity event? Staff party? |
| GIFT | 50% if value < EUR 125; > EUR 125: 100% only with form 281.50 (BDO, AY 2027) | deductible for one gift/relation/year under EUR 50 excl. VAT; never tobacco or spirits | 1207 | Beneficiary, unit value, number this year? Promotional item with a permanent logo = 100% |
| FINE | 0% | none | 1203 | Who committed the offence? Recharge to the driver or treat as taxable benefit? |
| INCOMETAX | 0% | none | 1201 | - |
| REGIONAL | 0% as a rule; property tax, municipal/provincial taxes, excise and customs 100% | none | 1202 | Which authority levies it? |
| DONATION | 0% as a cost | none | 1216 | Recognised institution? Advertising in return (then 100%)? |
| CLOTHING | 0% for non-specific clothes, 100% for specific workwear | follows use | 1209 | Can it be worn privately? |
| SOCIAL | generally 0%; listed exceptions (coffee, soup, fruit at work 100%; collective gifts max EUR 40/employee/yr) | collective yes, individual no | 1214 | Given to ALL staff? |
| MEALVOUCHER | EUR 2/voucher deductible, or EUR 4 if employer share is EUR 8.91 (vouchers from 1/1/2026) | only on issuer's service fee | 1215 | - |
| IT_PRIVATE | company 100%, with taxable benefit if private use; self-employed usually 75% | professional share | - | Private use? |
| CAR / CAR_FUEL | see 3.1 | professional use, max 50% | 1205 (and 1206 for 17%/40% of the benefit in kind) | Plate, order date, CO2, fuel, WLTP/Euro norm |
| F28150 | commissions/fees may need form 281.50 | - | 1225 if missing | See open questions |
| ART30BIS | check contractor's social/tax debts before paying | - | - | Not researched here |

### 3.1 Car deduction, FY 2026 = assessment year (AY) 2027
Required master data per vehicle: `plate, category(car|light commercial), order_date, fuel(petrol|diesel|cng|phev|ev|h2), co2_g_km, fiscal_hp, battery_kwh, weight_kg, euro_norm, taxpayer(company|natural_person)`. **If any needed field is missing: do not compute; flag `CAR_DATA_MISSING`.**

General formula: `rate = 120% - 0.5% x coef x CO2`, with coef diesel 1, petrol 0.95, CNG under 12 fiscal HP 0.90. The resulting percentage is rounded to a whole percent.

**Company (ISOC/VenB)**
| Order/purchase/lease date | Emits CO2 (petrol, diesel, hybrid, PHEV) | Zero emission |
|---|---|---|
| before 1/7/2023 | formula, min 50% max 100%; 40% if CO2 >= 200 g or unknown | 100% |
| 1/7/2023 - 31/12/2025 | formula, **max 50% in AY 2027** (75% AY 2026, 25% AY 2028, 0% from AY 2029), no minimum | 100% |
| from 1/1/2026 | **0%** | 100% (bought 2026), 95% (2027), 90% (2028), 82.5% (2029), 75% (2030), 67.5% (2031+) |

- The zero-emission rate is set by the year of acquisition and kept for the life of the car.
- PHEV petrol/diesel fuel, bought 1/1-30/6/2023: max 50%. Bought 1/7/2023-31/12/2025: max 50% up to AY 2027, 25% AY 2028, then 0%.
- "Fake hybrid" PHEV: use the CO2 of the matching combustion model, or CO2 x 2.5 if none exists. Criteria: battery < 0.5 kWh/100 kg, or CO2 > 50 g/km (75 g/km when measured under Euro 6e-bis or later; this point applies to companies too).
- Additional disallowed amount: 17% of the car benefit in kind, or 40% if the employer also pays private fuel.

**Natural person (IPP/PB): PHEV special regime (circular 2026/C/11)**
| Acquisition | Electricity | Petrol/diesel | Other costs |
|---|---|---|---|
| 1/7/2023-31/12/2025 | 100% | 50% (AY 2026-2027), 25% (AY 2028), 0% after | general formula, max 75%; may exceed 75% up to 100% if CO2 <= 50 g |
| 2026 | 100% | 0% | 120% - 0.5% x g, max 75% (up to 100% if <= 50 g) |
| 2027 | 95% | 0% | max 75% (up to 95% if <= 50 g) |
| 2028 | 90% | 0% | max 65% |
| 2029 | 82.5% | 0% | max 57.5% |
| 2030 | 75% | 0% | 0% |
| 2031+ | 67.5% | 0% | 0% |

- Cars bought before 1/1/2018 (IPP only): minimum 70% in AY 2027, then 65/60/55/50%. Excluded: CO2 >= 200 g or unknown.
- Non-plug-in combustion cars acquired from 1/1/2026: 0%.
- Paid parking including a chosen day rate is a car cost, not a fine.
- Light commercial vehicles fall outside the car limits (secondary source). Confirm the fiscal category from the registration document; a "van" look is not proof.

## 4. Capitalisation
- There is **no legal accounting or general income-tax threshold** for expensing low-value assets. The policy must be written in the valuation rules and applied consistently.
- VAT: small equipment, small tools and office supplies **under EUR 1,000 per usual commercial unit (normally excl. VAT)** are not capital goods (ministerial order no. 1, art. 1). Practitioners commonly align the accounting threshold on EUR 1,000.
- Default config: `capitalisation_threshold_excl_vat = 1000` per client, editable.
- Rule:
  - `unit_price >= threshold` and durable and own use -> propose class 2, status REVIEW always.
  - `500 <= unit_price < threshold`, or several identical units, or items forming one set -> propose cost plus note `CAPEX_CHECK`.
  - EUR 500 is our own alert level, not a rule.
- The VAT return grid (83 for capital goods) must follow the VAT definition, not the accounting account. Keep the two decisions separate.
- Depreciation: companies are limited to straight-line for assets acquired from 1/1/2020. The agent does not choose the duration; it proposes the client's table value.

## 5. Bookkeeping rules to enforce in code
| Rule | Legal basis | Implementation |
|---|---|---|
| Entries without delay, faithful, complete, by date order | CDE/WER III.84 | per-journal date monotonic check; warn on back-dating |
| At least monthly recap in the central book (quarterly for small entities of III.85 keeping full books) | III.84 | WinBooks centralisation; agent never writes to closed periods |
| Each entry rests on a dated voucher and carries a reference to it | III.86 | reject posting without document hash, document date and journal/number |
| Books are numbered and form a continuous series per function | III.87 §1 | one unbroken counter per journal and year; no gaps, no reuse |
| Material continuity, regularity, irreversibility of entries | III.87 §2; AR 21/10/2018 art. 4 (explicitly covers computerised systems) | append-only log; no update or delete after posting |
| No blanks or gaps; original entry stays legible when corrected | III.88 | correct by reversal plus new entry, linked to each other |
| Sales invoice: date and sequential number based on one or more series, recorded under that number in the outgoing-invoice register | AR no. 1 VAT | gap/duplicate check per series |
| Incoming-invoice register and outgoing-invoice register mandatory | AR no. 1 VAT, art. 14 §2 | purchase and sales journals map 1:1 |
| Chart follows PCMN content, presentation, numbering; labels may be adapted; useless accounts omitted | AR 21/10/2018 art. 10-11 | sub-accounts must keep the PCMN prefix |

**Scope exceptions:**
- Natural persons, SNC/VOF and SComm with turnover up to EUR 500,000 excl. VAT (EUR 620,000 for fuel retailers) may keep simplified books and are not bound by the PCMN.
- Associations use annex 3 (different plan).

**Numbering in practice:** AI proposals get an internal draft id. The legal journal number is assigned only at human validation and posting, so that rejected drafts never create gaps.

### Retention
| What | Period | Basis |
|---|---|---|
| Accounting books | 7 years from 1 January after closing | III.88; AR 21/10/2018 art. 8 |
| Vouchers | 7 years (3 years if not evidence towards third parties) | III.86 |
| VAT invoices, books, documents | 7 years, from 1 January after the invoice date (VAT due from 1/1/2023) | VAT Code art. 60 §3-4, as amended |
| Income-tax documents | 7 years | CIR art. 315, 315bis (secondary) |
| Immovable capital goods | longer: 15 or 25 years | secondary, verify |
| Evidence for carried-forward losses | until the losses are used | secondary |

Config: `retention_years = 7` as a minimum, per document class. Offer 10 as an optional prudential setting, **not as a legal rule**; GDPR storage limitation argues against keeping data longer than needed. Storage medium must guarantee that data stay unaltered and accessible for the whole period. Store SHA-256 of each original; never store only the OCR text.

## 6. Professional secrecy and GDPR gate
**Law**
- Art. 120 of the law of 28/2/2019 applies criminal-law professional secrecy to external accountants, tax advisers, trainees and the people they are responsible for.
- The reference was art. 458 of the old Penal Code; it is now art. 352 of the new Code, in force since 1/9/2026 (article mapping from secondary sources).
- According to OECCBB, ledgers and supporting documents are not themselves covered by secrecy. However, passing them to a third party without client agreement is still an ethical and contractual fault. Internal notes, client correspondence and engagement letters are confidential.
- A client's release does not automatically free the professional from secrecy.

**GDPR**
- Art. 28: only processors with sufficient guarantees, a binding contract, and authorised sub-processors.
- Art. 44: transfers to third countries only under chapter V (adequacy or appropriate safeguards).
- The EU-US Data Privacy Framework still stands as far as found; an appeal is pending (C-703/25 P).
- OpenRouter publishes a DPA with SCC module 2. It says no sensitive data is intended, and its definition of "Sensitive Data" **includes financial information**.

**OpenRouter facts on 2/12/2026**
- 10 `:free` models listed; 4 accept images: `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`.
- Free entries on the ZDR endpoint list are only ScaleDown tool-call and Perplexity decider models. None of the 4 vision models appears.
- EU in-region routing (`https://eu.openrouter.ai`) needs a Business or Enterprise plan.

**Mandatory gate in code**
```
data_class = synthetic | anonymised | client_real
if data_class == client_real:
    require client.ai_processing_consent (written, dated)
    require provider.dpa_signed and provider.training == false
    require request.provider = {zdr: true, data_collection: "deny"}
    require not model.endswith(":free")      # no free LLM satisfies ZDR today
    else -> refuse; route to local OCR/rules/local model
if data_class == synthetic: free models allowed
```
- Parse Peppol UBL/XML, CODA and text PDFs locally. No LLM is needed for those fields.
- If text goes out, first remove or tokenise: names of natural persons, addresses, IBAN, national register number, phone, email. Amounts, dates and goods descriptions can remain. Images cannot be reliably pseudonymised this way, so they stay local.
- Never send payroll, medical or court documents.
- Log per call: model, provider, document hash, data class, time, fields sent. Do not log raw content.
- EFAA guidance translated by ITAA recommends removing or encrypting identifying data before it enters AI systems, and full audit trails.
- Professional responsibility stays with the human: the AI output is a draft, validated by a named user with timestamp.

## 7. Reviewer note format (sample rows)
```json
[
 {"doc":"ACH-draft-0012","supplier":"Brasserie X","account":"6166","pcmn_parent":"61","net":107.14,"vat":12.86,"vat_deductible":0.00,"cost_booked":120.00,"flag":"RESTAURANT","tax_deductible_pct":69,"disallowed_amount":37.20,"dna_code":"1208","needs":["guests","business purpose"],"status":"REVIEW"},
 {"doc":"ACH-draft-0013","supplier":"Commune de Y","account":"6450","pcmn_parent":"64","net":58.00,"vat":0.00,"vat_deductible":0.00,"cost_booked":58.00,"flag":"FINE","tax_deductible_pct":0,"disallowed_amount":58.00,"dna_code":"1203","needs":["driver","recharge?"],"status":"REVIEW"},
 {"doc":"ACH-draft-0014","supplier":"Fuel station","account":"61650","flag":"CAR_FUEL","tax_deductible_pct":null,"needs":["plate","order_date","co2","fuel"],"status":"CAR_DATA_MISSING"}
]
```
The rates and codes above are the sourced values. The amounts are invented test data (restaurant VAT shown at 12%).

## 8. Check cases for the rules engine (pure arithmetic on the rules above)
| Case | Expected |
|---|---|
| Company, diesel 110 g, ordered 15/3/2022, AY 2027 | 120 - 55 = 65% |
| Company, petrol 120 g, ordered 10/10/2024, AY 2027 | formula 63%, capped to 50% |
| Same car, AY 2028 | capped to 25% |
| Company, PHEV 30 g, ordered 2/2/2026 | 0% |
| Company, EV bought 20/12/2026, any AY | 100% |
| Company, EV bought 5/1/2027 | 95% |
| Company, diesel 210 g, ordered 2021 | 40% |
| Natural person, PHEV 60 g (Euro 6e-bis, battery OK), bought 2026, other costs | formula 90%, capped to 75% |
| Natural person, PHEV 40 g, bought 2026, other costs / fuel / electricity | 100% / 0% / 100% |
| Restaurant EUR 120 incl. non-deductible VAT | 82.80 deductible, 37.20 disallowed |
| Proportional VAT fine | 0% |


## Sourced facts
- [primary-source] Annex 1 of the Royal Decree of 21 October 2018 fixes the minimum chart of accounts for companies; in class 61 it lists only 61, 617 and 618, so 610-616 are free for the company to define. (https://www.cnc-cbn.be/fr/node/1635)
- [primary-source] Official Dutch account names (annex 1, KB 21 October 2018) were read on the CBN Dutch page; note that the CNC/CBN text is marked as an unofficial coordination dated 20 August 2020. (https://www.cbn-cnc.be/nl/node/1635)
- [primary-source] The chart must conform to the PCMN in content, presentation and numbering (art. 10); account labels may be adapted and irrelevant accounts must not appear (art. 11). (https://www.cnc-cbn.be/fr/node/1635)
- [primary-source] Simplified bookkeeping is allowed for natural persons, general and limited partnerships with turnover up to EUR 500,000 excl. VAT (EUR 620,000 for fuel retail); these are not bound by the PCMN. (https://www.cnc-cbn.be/fr/node/1635)
- [primary-source] Computerised accounting systems must be designed so that material continuity, regularity and irreversibility are ensured (art. 4); books are kept 7 years from 1 January after closing on a medium that guarantees unaltered and accessible data (art. 8). (https://www.cnc-cbn.be/fr/node/1635)
- [primary-source] Code of Economic Law III.84, III.86, III.87 and III.88: entries without delay and in date order, each entry based on a dated voucher with a reference, numbered continuous series, no blanks or gaps, the original entry must stay legible after correction; vouchers kept 7 years (3 years if not evidence towards third parties). (https://www.cnc-cbn.be/fr/node/724)
- [secondary] The detailed 4-5 digit sub-accounts (6111 rent of buildings, 6127 electricity, 61320 accountant fees, 61325 lawyers, 61654 gifts, 61658 receptions, 6450 non-deductible fines, 6407 non-deductible VAT, etc.) come from the IPCF Plan comptable of November 2016, a professional institute's suggested plan, not law. (https://lists.gnu.org/archive/html/noalyss-generale/2018-07/pdfEusZA8mNCv.pdf)
- [secondary] Odoo's Belgian localisation also leaves class 61 undivided apart from 617 and 618, confirming there is no statutory subdivision. (https://raw.githubusercontent.com/odoo/odoo/18.0/addons/l10n_be/data/template/account.account-be.csv)
- [primary-source] The 10-year VAT retention rule no longer applies: the law of 18 December 2025 (art. 97 and 101) replaced ten by seven years in art. 60 §3 and §4 of the VAT Code, for VAT that became due from 1 January 2023 (Circular 2026/C/31, reproduced text). (https://blog.forumforthefuture.be/fr/article/circulaire-2026c31-relative-aux-modifications-apportees-au-delai-de-conservation-au-delai-de-prescription-en-cas-de-fraude-et-a-lobligation-de-notification-prealable-en-cas-dapplication-du-delai-de-prescription-en-cas-de-fraude/30286)
- [secondary] RSM Belgium independently reports that the seven-year framework is restored for VAT due from 1 January 2023. (https://www.rsm.global/belgium/fr/node/534)
- [secondary] Income-tax document retention (art. 315 al. 3 and 315bis al. 5 CIR 92) was also reduced from ten to seven years; evidence for carried-forward losses should be kept until the losses are used. (https://blog.forumforthefuture.be/fr/article/delais-fiscaux-2026-une-complexite-ajusteevraiment-/30806)
- [secondary] Restaurant costs are 69% deductible including non-deductible VAT; reception costs 50%; VAT is generally not deductible on either (BDO key figures, assessment year 2027). (https://www.bdo.be/en-gb/insights/news-alerts/2026/key-figures-corporate-income-tax-disallowed-expenses-assessment-year-2027)
- [secondary] Business gifts: 50% deductible if below EUR 125; above EUR 125 100% deductible subject to form 281.50; VAT deductible only for one gift per relation per year below EUR 50 excl. VAT, excluding tobacco and spirits. (https://www.bdo.be/en-gb/insights/news-alerts/2026/key-figures-corporate-income-tax-disallowed-expenses-assessment-year-2027)
- [secondary] An older BDO document (AY 2026) and other sites give EUR 250 instead of EUR 125 as the gift threshold, so sources conflict. (https://www.bdo.be/getmedia/7e5c06ec-dfba-46c4-ac5b-eb852a398a04/2024_01_Deductible-expenses-AY-2026-FR_1.pdf)
- [secondary] The restaurant criterion is the place of consumption: meals eaten in a restaurant are 69%, catering delivered elsewhere is a reception cost at 50%; a till receipt alone does not prove business character (Antwerp Court of Appeal, 17 December 2024). (https://blog.degandpartners.com/fr/article/frais-de-representation-en-2026-maitriser-les-regles-de-deduction-pour-eviter-les-mauvaises-surprises/30804)
- [secondary] Art. 53, 6° CIR 92 as applicable since 1 January 2020 excludes all fines including administrative fines by public authorities, even when computed on the basis of a deductible tax, so proportional VAT fines are not deductible; fines are booked in 643-648 or 664-667. (https://www.ibr-ire.be/fr/reglementation-et-publications/doctrine/notes-techniques/note-technique-detail-page/les-aspects-comptables-et-fiscaux-des-amendes-administratives-du-coll-ge)
- [secondary] Paid parking, including the chosen daily rate, is a general car expense and not a fine; property tax, municipal and provincial taxes, excise and customs are deductible, while regional taxes are a disallowed expense as a rule. (https://www.bdo.be/en-gb/insights/news-alerts/2026/key-figures-corporate-income-tax-disallowed-expenses-assessment-year-2027)
- [secondary] Company cars with CO2 emissions acquired from 1 January 2026 are 0% deductible; acquired between 1 July 2023 and 31 December 2025 the formula is capped at 50% for AY 2027 and 25% for AY 2028, then 0%; before 1 July 2023 the formula applies with min 50% and max 100% (40% if at least 200 g or CO2 unknown). (https://www.bdo.be/en-gb/insights/news-alerts/2026/key-figures-corporate-income-tax-disallowed-expenses-assessment-year-2027)
- [secondary] Zero-emission cars: 100% if acquired before 1 January 2027, then 95%, 90%, 82.5%, 75% and 67.5% for acquisitions in 2027, 2028, 2029, 2030 and from 2031. (https://www.kbc.be/entreprendre/fr/produits/credits/fiscalite-voitures-de-societe.html)
- [primary-source] Circular 2026/C/11: the softer plug-in hybrid regime (75% cap for 2026-2027 acquisitions, 65% in 2028, 57.5% in 2029, 0% from 2030; fuel 0% from 2026; electricity at zero-emission rate) applies only to personal income tax; only the raised fake-hybrid threshold of 75 g/km under Euro 6e-bis applies more widely. (https://blog.forumforthefuture.be/fr/article/circulaire-2026c11-relative-a-la-deduction-des-frais-professionnels-des-vehicules-hybrides-rechargeables/29833)
- [primary-source] For cars bought before 1 January 2018 (personal income tax) the minimum deduction falls to 70% in AY 2027 and by 5 points per year to 50% from AY 2031. (https://blog.forumforthefuture.be/fr/article/circulaire-2026c11-relative-a-la-deduction-des-frais-professionnels-des-vehicules-hybrides-rechargeables/29833)
- [secondary] VAT on passenger cars and related costs is deductible according to professional use with a maximum of 50% (art. 45 §2 VAT Code). (https://hocedez.be/deductibilite-frais-voiture.html)
- [secondary] Light commercial vehicles escape the passenger-car deduction limits. (https://blog.oeccbb.be/fr/article/la-chronique.-salon-de-lauto-2026-bienvenue-dans-le-labyrinthe-fiscal-belge-/29752)
- [secondary] Codes for disallowed expenses in the corporate tax return: 1201 taxes, 1202 regional taxes, 1203 fines, 1205 cars, 1206 car benefit share, 1207 reception and gifts, 1208 restaurant, 1209 clothing, 1214 social benefits, 1215 vouchers, 1216 donations, 1225 unjustified expenses. (https://www.myfid.be/ressources/comptabilite/depenses-non-admises/)
- [secondary] Meal vouchers: EUR 2 per voucher deductible, or EUR 4 if the employer contribution is EUR 8.91 for vouchers granted from 1 January 2026. (https://www.bdo.be/en-gb/insights/news-alerts/2026/key-figures-corporate-income-tax-disallowed-expenses-assessment-year-2027)
- [secondary] There is no general tax threshold to expense low-value assets; immediate expensing must be provided for in the valuation rules and applied consistently. (https://blog.forumforthefuture.be/fr/article/lamortissement-en-droit-fiscal-et-comptable-belge-fondements-methodes-et-guide-pratique-pour-independants-et-societes/30566)
- [primary-source] For VAT, small equipment, small tools and office supplies with a price below EUR 1,000 per usual commercial unit are not capital goods (Ministerial Order no. 1, as amended from 1 January 2014; unofficial coordination). (https://www.ccnamur.be/Files/am.pdf)
- [secondary] Practitioners use EUR 1,000 excl. VAT as the depreciation threshold. (https://www.accountable.eu/blog/calcul-amortissement-belgique/)
- [primary-source] Non-recoverable taxes are part of the acquisition price of a tangible fixed asset; a later VAT revision is booked on 640 or on 743-749 and does not adjust acquisition value (CNC draft update of advice 2013/9). (https://www.cnc-cbn.be/sites/default/files/2025/draft/ED_FR_Update-2013-9.pdf)
- [primary-source] Royal Decree no. 1 on VAT requires a date and a sequential number based on one or more series that uniquely identifies the invoice, and the keeping of an incoming-invoice register and an outgoing-invoice register (coordinated copy of unknown date). (https://www.ccnamur.be/Files/ar.pdf)
- [secondary] Art. 120 of the law of 28 February 2019 (text as cited by the source) makes criminal professional secrecy applicable to external accountants and tax advisers, trainees and the persons they are responsible for; ledgers and vouchers are not covered as such, but disclosing them to a third party without client agreement is an ethical and contractual fault. (https://blog.oeccbb.be/fr/article/deontologie.-et-si-nous-parlions-de-secret-professionnel/30260)
- [primary-source] The new Belgian Penal Code entered into force on 1 September 2026. (https://www.justice.belgium.be/fr/nouvelles/autres_communiques/1er_septembre_historique_entree_en_vigueur_du_nouveau_code_penal)
- [unverified] Professional secrecy moved from art. 458 of the old Penal Code to art. 352 of the new one without change of substance (seen in search results only, page not opened). (https://uvcw.be/aide-sociale/actus/art-10379)
- [primary-source] GDPR art. 28 requires processors with sufficient guarantees, a binding contract and authorisation of sub-processors. (https://gdpr-info.eu/art-28-gdpr/)
- [primary-source] GDPR art. 44 allows transfers to third countries, including onward transfers, only under the conditions of chapter V. (https://gdpr-info.eu/art-44-gdpr/)
- [secondary] The EU-US Data Privacy Framework was upheld by the General Court on 3 September 2025; appeal C-703/25 P was brought on 31 October 2025 and no ruling was found (search results only). (https://eur-lex.europa.eu/eli/C/2025/6610/oj/eng)
- [primary-source] The free NVIDIA Nemotron 3.5 Super VL endpoint on OpenRouter tells users not to upload confidential information or personal data, and states that use is logged to improve NVIDIA products. (https://openrouter.ai/nvidia/nemotron-3.5-super-vl:free)
- [primary-source] On 2 December 2026 the OpenRouter ZDR endpoint list contains no free general-purpose or vision LLM; its zero-price entries are tool-call, decider, rerank and image-generation models. (https://openrouter.ai/api/v1/endpoints/zdr)
- [primary-source] On 2 December 2026 OpenRouter lists 10 models with the :free suffix, 4 of which accept image input (two NVIDIA Nemotron, two Google Gemma 4). (https://openrouter.ai/api/v1/models)
- [primary-source] OpenRouter has separate settings for free and paid models on routing to providers that may train on data; EU in-region routing is available on Business and Enterprise plans. (https://openrouter.ai/docs/guides/privacy/provider-logging.md)
- [primary-source] OpenRouter's DPA incorporates SCC module 2 for EEA transfers, defines Sensitive Data to include financial information and states that no processing of Sensitive Data is intended. (https://openrouter.ai/assets/data-processing-agreement.pdf)
- [primary-source] The EFAA guide translated by ITAA recommends removing or encrypting personally identifiable information before it enters AI systems and keeping complete audit trails. (https://efaa.com/wp-content/uploads/2025/06/20250505_-AI-in-Accounting-fr.pdf)

## Open questions
- Which chart of accounts does the user's WinBooks file really contain (number length, class 61 subdivision)? No source confirmed a WinBooks default chart. The IPCF numbers are only defaults and must be mapped to each client.
- Dutch names for all IPCF sub-accounts are our own translations. No Dutch edition of the IPCF/BIBF plan was found.
- Restaurant sub-account 6166 is our proposal; the IPCF nature-based plan shows no dedicated restaurant account in 616 (only 6234 Repas en mission in class 62).
- Business-gift threshold for form 281.50: EUR 125 (BDO AY 2027 and others) or EUR 250 (BDO AY 2026, MyFid). The official text was not found; an accountant must confirm, including whether it is measured with or without VAT.
- Should bank account charges go to 657/658, 6500 or 61334? No CNC advice was found; this is a firm convention.
- Road tax and registration tax on cars (6402): follow the car percentage or 0% as a regional tax? Not settled by the sources read.
- Scope of form 281.50 for fees paid to Belgian suppliers who issue VAT invoices, and the art. 30bis/30ter withholding check for construction, were not researched here.
- Ejustice/Moniteur belge blocked automated access. The law of 18 December 2025, CIR 92 art. 53, 66, 315, 550 and VAT Code art. 60 were read only through reproduced circulars or secondary sources and should be checked on Fisconetplus.
- Circular 2026/C/59 of 5 May 2026 was mentioned by one source in connection with car costs but was not read. A bill DOC 56 1580 (May 2026) may change electric-car deductibility for 2027 orders; its current status is unknown.
- No ITAA guideline specific to generative AI, cloud LLMs or OpenRouter was found, and the ITAA code of ethics itself was not read. Ask ITAA directly before sending client data out.
- Exact retention settings applied by Google AI Studio's free Gemma endpoints through OpenRouter were not confirmed (55 days reported by a secondary mirror). The models are not on the ZDR list.
- Who is the user: an ITAA-registered firm, an employee, a software vendor or a company doing its own books? Professional secrecy duties and the GDPR role (controller or processor) depend on it.
- Retention of anti-money-laundering files by accountants (law of 18 September 2017) was not confirmed and should be kept separate from bookkeeping retention.
- The 15/25-year retention for immovable capital goods comes from search results only and needs verification.
- Is the user willing to use a paid ZDR model or a local model for real client documents? Without that, free models can only be used on synthetic data.
- Security note: the OpenRouter API key was pasted in plain text in the request; the user should revoke it and store a new one in an environment variable.
