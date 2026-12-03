"""Belgian VAT and bookkeeping rules. Pure functions: same input, same output, no AI, no I/O.

evaluate(client, fields, ctx) -> {"direction", "situation", "postings", "grids", "entry", "checks", "score", "colour"}
Rule numbers (R..) refer to docs/PLAN.md, legal sources to docs/research/vat.md.
"""
import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal

from .ids import iban_ok, iso_date, ogm_ok, q, vat_ok
from .read import INJECT

D0, CENT = Decimal(0), Decimal("0.01")
EU = set("AT BG CY CZ DE DK EE EL GR ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK XI".split())

# concept: (label, default account, grid, goods?, allowed VAT rates for a Belgian company customer)
C = {
    "goods_resale": ("Marchandises", "604000", "81", True, "0 6 12 21"),
    "raw_materials": ("Matières premières", "600000", "81", True, "0 6 12 21"),
    "subcontracting": ("Sous-traitance", "603000", "82", False, "21"),
    "rent": ("Loyer et charges locatives", "611100", "82", False, "21"),
    "repair_building": ("Entretien bâtiment", "611600", "82", False, "21"),
    "repair_machine": ("Entretien machines", "611700", "82", False, "21"),
    "repair_car": ("Entretien voitures", "611800", "82", False, "21"),
    "car_lease": ("Location voitures", "611300", "82", False, "21"),
    "fuel": ("Carburant", "616500", "82", True, "21"),
    "car_insurance": ("Assurance voitures", "614400", "82", False, "0"),
    "insurance": ("Assurances", "614600", "82", False, "0"),
    "electricity": ("Électricité", "612700", "82", True, "21"),
    "gas": ("Gaz", "612600", "82", True, "21"),
    "water": ("Eau", "612500", "82", True, "6"),
    "telecom": ("Téléphone et internet", "616200", "82", False, "21"),
    "office_supplies": ("Fournitures de bureau", "612000", "82", True, "21"),
    "small_equipment": ("Petit matériel", "612200", "82", True, "21"),
    "documentation": ("Documentation", "612100", "82", True, "0 6 21"),
    "cleaning": ("Nettoyage", "612300", "82", False, "21"),
    "it_services": ("Services informatiques", "613310", "82", False, "21"),
    "accountant": ("Honoraires comptables", "613200", "82", False, "21"),
    "lawyer": ("Honoraires avocats", "613250", "82", False, "21"),
    "consultant": ("Honoraires consultants", "613240", "82", False, "21"),
    "advertising": ("Publicité", "616520", "82", False, "21"),
    "restaurant": ("Frais de restaurant", "616600", "82", False, "6 12 21"),
    "reception": ("Frais de réception", "616580", "82", False, "6 12 21"),
    "gift": ("Cadeaux d'affaires", "616540", "82", True, "6 12 21"),
    "hotel": ("Hôtel", "616570", "82", False, "12"),
    "travel": ("Déplacements", "616510", "82", False, "0 6 21"),
    "car_other": ("Parking, péage et autres frais de voiture", "616510", "82", False, "0 6 21"),
    "transport_out": ("Transport sur ventes", "615000", "82", False, "21"),
    "postal": ("Frais postaux", "616000", "82", False, "0 21"),
    "training": ("Formation", "623600", "82", False, "0 21"),
    "membership": ("Cotisations professionnelles", "616550", "82", False, "0 21"),
    "social_secretariat": ("Secrétariat social", "613300", "82", False, "21"),
    "interim": ("Personnel intérimaire", "617000", "82", False, "21"),
    "bank_fees": ("Frais bancaires", "657000", "82", False, "0 21"),
    "fine": ("Amendes", "645000", "82", False, "0"),
    "tax_municipal": ("Taxes communales et provinciales", "640600", "82", False, "0"),
    "asset_it": ("Matériel informatique (investissement)", "240000", "83", True, "21"),
    "asset_furniture": ("Mobilier (investissement)", "240100", "83", True, "21"),
    "asset_vehicle": ("Matériel roulant (investissement)", "241000", "83", True, "21"),
    "asset_machine": ("Machines et outillage (investissement)", "230000", "83", True, "21"),
    "sales_goods": ("Ventes de marchandises", "700000", "", True, "0 6 12 21"),
    "sales_services": ("Prestations de services", "705000", "", False, "0 6 12 21"),
}
PURCHASE = [k for k in C if not k.startswith("sales_")]
CAR = {"repair_car", "fuel", "car_lease", "asset_vehicle", "car_other"}  # every car cost: VAT capped at 50 %
NO_DEDUCTION = {"restaurant", "reception", "hotel"}
EXEMPT_BY_NATURE = {"insurance", "car_insurance", "bank_fees", "fine", "tax_municipal"}
CENTRAL = {"supplier": "440000", "customer": "400000", "vat_in": "411100", "vat_out": "451100", "vat_rc": "451300",
           "vat_ic": "451810", "vat_report": "451500", "vat_nonded": "640120"}

# Keyword evidence, French / Dutch / English. First match in this order wins a tie; longer matches win overall.
KW = {
    "fine": r"amende|proc[èe]s.verbal|boete|\bfine\b|p[ée]nalit|overtreding|infraction",
    "tax_municipal": r"taxe (communale|provinciale|sur les (bureaux|enseignes|surfaces|d[ée]chets))|gemeentebelasting|provinciebelasting|belasting op|municipal tax|taxe .{0,20}(enseigne|bureau)",
    "car_insurance": r"(assurance|verzekering|insurance|prime|premie).{0,40}(auto|v[ée]hicule|voiture|wagen|voertuig|omnium|\bcar\b|vehicle)|(auto|voertuig|wagen|car|v[ée]hicule|motor).{0,3}(verzekering|insurance)|\bomnium\b|\b(RC|BA).?auto",
    "insurance": r"assurance|verzekering|insurance|\bpolice n|polisnummer|\bRC (exploitation|professionnelle)|prime annuelle|jaarpremie",
    "car_lease": r"(leasing|renting|location longue dur[ée]e|operationele? lease|\blease\b|locatie|huur|location|rental|loyer).{0,40}(voiture|auto|wagen|v[ée]hicule|voertuig|\bcar\b|vehicle)|(wagen|auto|voertuig|car|vehicle).{0,12}(lease|leasing|verhuur|huur|rental)|autolease",
    "repair_car": r"(remise en ([ée]tat|ordre)|entretien|r[ée]paration|onderhoud|herstelling|service|repair|vidange|contr[ôo]le technique).{0,40}(v[ée]hicule|voiture|auto\b|wagen|voertuig|\bcar\b|vehicle)|(wagen|auto|voertuig|car|vehicle).{0,12}(onderhoud|herstelling|repair|maintenance|service)|vidange|pneus?\b|banden|tyres?|olieverversing|oil change|plaquettes de frein|remblokken|brake pads|car.?wash|autokeuring|technische keuring|balais d.essuie|ruitenwisser|carrosserie|garage",
    "fuel": r"(?<!suppl[ée]ment )(?<!surcharge )carburant|brandstof(?!.?toeslag)|diesel(?!.?toeslag)|essence|benzine|euro ?95|super ?9[58]|\bfuel\b(?! surcharge)|petrol|recharge.{0,20}(v[ée]hicule|[ée]lectrique|kwh)|laadbeurt|laadpas|charging session|adblue",
    "asset_vehicle": r"(achat|aankoop|purchase|livraison|levering|neuve?|nieuwe?|new).{0,30}(voiture|v[ée]hicule|wagen|voertuig|\bcar\b|vehicle|camionnette|bestelwagen)|(voiture|v[ée]hicule|wagen|bedrijfswagen|personenwagen|company car).{0,25}(neuf|neuve|nieuw|new|ch[âa]ssis|VIN)|ch[âa]ssis|chassisnummer",
    "electricity": r"[ée]lectricit[ée]|elektriciteit|electricity|\bstroom\b",
    "gas": r"gaz naturel|aardgas|natural gas|\bgaz\b|\bgas\b|gasverbruik",
    "water": r"consommation d.eau|distribution d.eau|eau potable|drinkwater|waterverbruik|waterfactuur|water (supply|consumption)|leidingwater|\beau\b.{0,20}m[³3]",
    "telecom": r"t[ée]l[ée]phon|telefon|\bgsm\b|mobile (subscription|plan)|abonnement (mobile|internet)|internet|t[ée]l[ée]com|telecom|fibre|glasvezel|data.?bundel|appels|\bcalls\b|roaming|mobiel abonnement",
    "social_secretariat": r"secr[ée]tariat social|sociaal secretariaat|payroll|gestion (des )?(salaires|paies?)|loonadministratie|loonberekening|calcul des? (salaires?|paies?)|fiches? de paie|loonfiche",
    "interim": r"int[ée]rim|uitzend|temporary (staff|worker)|temp agency|agency worker",
    "accountant": r"comptab|boekhoud|accountan|expert.comptable|comptes annuels|jaarrekening|d[ée]claration (tva|fiscale|isoc)|btw.aangifte|annual accounts|bookkeeping|tax return|fiscaal advies|fiscalist",
    "lawyer": r"avocat|advocaat|lawyer|juridi|legal (advice|services|fees)|plaidoirie|pleidooi|conclusions|law firm|contentieux|dagvaarding",
    "consultant": r"consult|conseil (strat|en|de gestion|organisation)|advies(verlening)?|advisory|coaching|audit|accompagnement|managementadvies|[ée]tude de march[ée]",
    "it_services": r"licen[cs]e|licentie|software|logiciel|h[ée]bergement|hosting|\bsaas\b|\bcloud\b|serveur virtuel|maintenance informatique|helpdesk|nom de domaine|domein(naam)?|domain name|d[ée]veloppement web|website|site web|webdevelopment|sauvegarde en ligne|back.?up|it.support|it.ondersteuning|informatica|cybers[ée]curit|abonnement (logiciel|crm|erp)|\b(crm|erp)\b|antivirus",
    "advertising": r"publicit|reclame|advert|campagne|campaign|annonce|advertentie|flyers?|folder|banner|bâche|spandoek|brochures?|sponsor|marketing|impression.{0,20}(affiche|d[ée]pliant)|affiche|r[ée]seaux sociaux|social media|google ads|\bseo\b|\bstand\b.{0,20}(salon|foire|beurs)|beursstand|drukwerk",
    "hotel": r"h[ée]bergement (M\.|Mme|Mr)|h[ôo]tel|nuit[ée]e|overnachting|\bnights?\b|chambre (simple|double|single|standard)|kamer|room (rate|night)|logement|h[ée]bergement.{0,15}(nuit|chambre)|accommodation",
    "reception": r"r[ée]ception|receptie|traiteur|catering|cocktail|buffet|walking dinner|champagne|zakouski|drink .{0,20}(client|klant)|vin d.honneur|canap[ée]s",
    "restaurant": r"restaurant|brasserie|menu|couverts?\b|lunch|d[îi]ner|diner|repas|maaltijd|plat du jour|dagschotel|business meal|boissons|dranken|\bmeals?\b|entr[ée]e.{0,10}plat|souper|eetcaf",
    "gift": r"cadeau|\bgifts?\b|geschenk|panier (garni|gourmand)|hamper|relatiegeschenk|coffret|ballotin|chocolats?.{0,20}client|pralines?",
    "training": r"formation|opleiding|training|s[ée]minaire|seminarie|seminar|workshop|\bcours\b|cursus|course|bijscholing|certification",
    "documentation": r"livres?\b|boek(en)?\b|\bbooks?\b|abonnement.{0,25}(revue|journal|magazine|presse)|tijdschrift|vakblad|\bkrant|newspaper|documentation|documentatie|vakliteratuur|ouvrage|codex|revue|journal subscription|magazine",
    "membership": r"cotisation|lidgeld|lidmaatschap|membership|f[ée]d[ée]ration|federatie|adh[ée]sion|bijdrage .{0,20}(leden|federatie|beroeps)|chambre de commerce|beroepsvereniging",
    "postal": r"timbres?|postzegel|postal|affranchiss|frankering|\bpost(e|age)?\b|envoi recommand|aangetekend|registered mail|colis postal|stamps",
    "transport_out": r"brandstof.?toeslag|fuel surcharge|(suppl[ée]ment|surcharge) carburant|transport|livraison (de )?(colis|marchandises)|exp[ée]dition|verzending|vracht|koerier|coursier|courier|freight|shipping|palette.{0,15}(livr|transp|exp)|messagerie|bezorging|pakket|parcel",
    "travel": r"billet|treinticket|train|vliegticket|flight|\bvol\b|avion|taxi|d[ée]placement|verplaatsing|m[ée]tro|\bticket\b.{0,15}(bus|tram)|travel",
    "car_other": r"parking|p[ée]age|\btol\b|\btoll\b|parkeer",
    "bank_fees": r"frais de banque|frais (bancaires?|de (tenue de )?compte|de gestion du compte|de carte)|bankkosten|bank (charges|fees)|rekeningkosten|kosten (zicht|bank)|commission bancaire|terminal de paiement|betaalterminal",
    "cleaning": r"nettoyage|schoonmaak|cleaning|poets|produits? d.entretien|onderhoudsproduct|vitres|ramen wassen|ruitenreiniging|d[ée]tergent|reinigings",
    "repair_machine": r"(remise en ([ée]tat|ordre)|entretien|r[ée]paration|onderhoud|herstelling|maintenance|repair|service|d[ée]pannage|r[ée]vision).{0,50}(machine|compresseur|compressor|[ée]quipement|apparatuur|copieur|kopieer|imprimante|printer|outil|presse|chariot|heftruck|forklift|installation de production|four\b|oven)|(machine|compressor|printer|heftruck|forklift)\w*.{0,15}(onderhoud|herstelling|maintenance|repair|service)",
    "repair_building": r"(remise en ([ée]tat|ordre)|entretien|r[ée]paration|onderhoud|herstelling|maintenance|repair|r[ée]novation|renovatie|peinture|travaux|werken).{0,50}(b[âa]timent|gebouw|toit|toiture|dak|chauffage|verwarming|chaudi[èe]re|cv.ketel|sanitaire?|sanitair|bureaux|kantoor|fa[çc]ade|gevel|building|roof|heating|boiler|[ée]lectrique|elektrisch|ascenseur|lift|local|locaux|entrep[ôo]t|magazijn|climatisation|airco)|plomberie|loodgieter|plumbing|schilderwerken|toiture|dakwerken|dakherstelling|d[ée]bouchage",
    "subcontracting": r"sous.?trait|onderaannem|subcontract|main.d.[œo]+e?uvre|travaux (de )?(ma[çc]onnerie|terrassement|plafonnage|carrelage|gros|chape|coffrage|ferraillage|parach)|metselwerk|grondwerk|pleisterwerk|tegelwerk|ruwbouw|chantier|\bwerf\b|r[ée]gie|construction site|bekisting|chape",
    "rent": r"\bloyer|\bhuur|\brent\b|bail|location (de )?(bureau|entrep[ôo]t|local|salle|espace|surface|immeuble|b[âa]timent)|coworking|charges locatives|huurlasten|service charges|lease of (office|warehouse)|kantoorruimte|office space|emplacement",
    "asset_it": r"laptop|ordinateur|\bpc\b|notebook|computer|serveur|\bserver\b|workstation|imprimante|printer|smartphone|[ée]cran|monitor|beeldscherm|tablet|\bnas\b|switch|routeur|router",
    "asset_furniture": r"bureau (assis|r[ée]glable|direction|en ch[êe]ne|\d)|\bdesk\b|armoire|\bkast\b|chaise|stoel|fauteuil|mobilier|meubilair|meubel|furniture|table de r[ée]union|vergadertafel|conference table|[ée]tag[èe]re|rayonnage|zit.?sta|zetel",
    "asset_machine": r"machine|compresseur|compressor|perceuse|boormachine|fraiseuse|freesmachine|\btour\b.{0,15}(num|m[ée]tal|cnc)|\bcnc\b|\bpresse\b|chariot [ée]l[ée]vateur|heftruck|forklift|g[ée]n[ée]ratrice|generator|\bscie\b|zaag(machine)?|soudure|lasapparaat|welding|b[ée]tonni[èe]re|\bfour\b|outillage|grue|kraan|excavat|mini.?pelle",
    "small_equipment": r"petit (mat[ée]riel|outillage)|klein (materiaal|gereedschap)|small (tools|equipment)|visseuse|schroef|screwdriver|foreuse|[ée]chelle|ladder|tournevis|marteau|hamer|c[âa]ble|kabel|\bcable|rallonge|verlengsnoer|clavier|toetsenbord|keyboard|souris|\bmuis\b|mouse|casque|headset|gereedschap|lampe de bureau|bureaulamp|multiprise|hand tools|bouilloire|\bdrill\b|docking|chargeur|oplader|sacoche|caisse [àa] outils",
    "office_supplies": r"papier|paper|toner|cartouche|inktcartridge|ink cartridge|stylo|balpen|\bpens?\b|classeur|ringmap|ordner|binder|enveloppe|envelop|bloc.?notes?|notitie|notebooks a|post.?it|agrafe|nietjes|staples|fournitures? de bureau|kantoorbenodigd|kantoormateriaal|office supplies|stationery|[ée]tiquettes|chemises? (carton|[àa])|surligneur|markeerstift|highlighter|farde|stempel|whiteboard",
    "raw_materials": r"mati[èe]res? premi[èe]res?|grondstof|raw material|ciment|cement|\bsable\b|\bzand\b|\bsand\b|gravier|grind|gravel|briques?|baksteen|bakstenen|bricks?|b[ée]ton|beton|concrete|\bacier\b|\bstaal|steel|aluminium|\bbois\b|\bhout\b|timber|planche|plank|farine|bloem|flour|\bsucre\b|suiker|\bsugar\b|poutre|balk|profil[ée]|granulat|pl[âa]tre|gyproc|isolation|isolatie|insulation|contreplaqu|multiplex|plywood|t[ôo]les?\b|r[ée]sine|hars|resin|levure|beurre|boter|butter|tissu|\bstof\b",
    "goods_resale": r"marchandise|handelsgoed|koopwaar|revente|doorverkoop|wederverkoop|resale|merchandise|carton de \d+|doos van \d+|box of \d+|lot de \d+|assortiment|collection|collectie|stock|articles? |artikel",
}
_KW = {k: re.compile(v, re.I) for k, v in KW.items()}
SITUATIONS = {"purchase": ["DOM", "CO", "CO/6", "CO/12", "EUG", "EUG/6", "EUG/12", "EUS", "EUI", "NEU", "EX", "FR", "FV", "HB"], "sale": ["T", "CO", "EUS", "EUG", "EXP", "0", "HB"]}
RC = {"CO", "EUI", "EUG", "EUS", "NEU"}  # reverse charge
DURABLE = {"asset_it": "small_equipment", "asset_furniture": "small_equipment", "asset_machine": "small_equipment"}

RX_COCO = re.compile(r"autoliquid|btw verlegd|verlegging|reverse.?charge|co.?contractant|medecontractant|vatex-eu-ae|art(\.|icle|ikel)?\s*20\b.{0,20}\b(AR|A\.R|KB|K\.B|royal decree)\b"
                     r"|art(\.|icle|ikel)?\s*51\b.{0,20}(code de la tva|CTVA|W\.?\s?btw|btw.?wetboek|belgian vat)", re.I)
RX_TRIANGLE = re.compile(r"triangul|driehoek|\bABC.?(contract|verkoop|vente|sale)|art(\.|icle|ikel)?\s*141\b", re.I)
RX_OUT = re.compile(r"d[ée]bours|escompte|korting (voor )?contant|cash discount|consign(?!es? (de s[ée]curit|incendie|d.[ée]vacuation|d.urgence))|vidanges?\b|leeggoed|statiegeld|returnable|voorgeschoten|art(\.|icle|ikel)?\s*28\b", re.I)
RX_47 = re.compile(r"art(\.|icle|ikel)?\s*(39|4[0-2])\b(?!\s*bis)|44\s*bis|\bexport|uitvoer", re.I)
RX_00 = re.compile(r"art(\.|icle|ikel)?\s*44\b(?!\s*bis)|(tableau|tabel|table) C\b|p[ée]riodique|periodi(ek|cal)|tabac|tabak", re.I)
RX_FRANCHISE = re.compile(r"franchise|vrijstellingsregeling|small (business|enterprise)|kleine onderneming(en)?|petites? entreprises?|art(\.|icle|ikel)?\s*56\s*bis", re.I)
RX_EXEMPT = re.compile(r"exempt|exon[ée]r|vrijgesteld|vrijstelling|vrij van btw|non (soumis|assujetti)|niet onderworpen|hors (champ|tva)|outside (the )?scope|art(\.|icle|ikel)?\s*44\b|buiten (toepassing|het)", re.I)
RX_SPECIAL = re.compile(r"biens d.occasion|gebruikte goederen|second.hand goods|r[ée]gime.{0,25}marge|margeregeling|margin scheme|agences? de voyages?|reisbureaus?|travel agents", re.I)
RX_PRESS = re.compile(r"quotidien|journa(l|ux)\b|hebdo|p[ée]riodique|magazine|revue|krant|dagblad|weekblad|tijdschrift|newspaper|zeitung|zeitschrift", re.I)  # newspapers and periodicals: 0 %
RX_GOODS = re.compile(r"\b39\s*bis\b|vatex-eu-ic|livraison intra|intracommunautaire lever|intra.?community supply|art(\.|icle|ikel)?\s*138\b", re.I)
RX_SERVICE = re.compile(r"21,?\s*(§|par)|\b196\b|\b44 .{0,10}directi|services?|prestation|dienst|consult|heures?\b|uren\b|hours?\b|honoraire|erelo|maintenance|onderhoud|installation|installatie|formation|opleiding|advies|study|[ée]tude|abonnement|main.d|travaux|werken", re.I)
RX_ALCOHOL = re.compile(r"\bvins?\b|wijn|\bwine|champagne|cava|whisky|\bgin\b|cognac|rhum|\brum\b|spirit|alcool|sterke drank|liqueur|likeur|cigare|sigaren|cigar|tabac|tabak|tobacco|bi[èe]res?\b|\bbier|\bbeer", re.I)

# check id: (colour, points lost, can a human confirm it without changing data)
CHECKS = {
    "NOT_INVOICE": ("red", 100, False), "WRONG_RECIPIENT": ("red", 100, False), "DUPLICATE": ("red", 100, True), "TOTALS_MISMATCH": ("red", 100, False),
    "VAT_MISMATCH": ("red", 70, True), "READERS_DISAGREE": ("red", 70, True), "FIELD_MISSING": ("red", 80, False), "VAT_NUMBER_INVALID": ("red", 70, True),
    "IBAN_INVALID": ("red", 70, True), "IBAN_CHANGED": ("red", 90, True), "CURRENCY": ("red", 100, False), "PERIOD_CLOSED": ("red", 65, True),
    "VAT_LATE": ("red", 80, False), "SITUATION_UNKNOWN": ("red", 80, False), "CAR_RATE_MISSING": ("red", 80, False), "FOREIGN_VAT": ("red", 65, True),
    "FUTURE_DATE": ("red", 70, True), "IMPORT_GOODS": ("red", 100, False), "IMPORT_POSSIBLE": ("red", 65, True), "LINES_MISMATCH": ("red", 65, True), "NEGATIVE": ("red", 80, False),
    "ACCOUNT_MISSING": ("red", 80, False), "CLIENT_REGIME": ("red", 100, False), "LOCAL_ONLY": ("orange", 45, True),
    "NEW_PARTNER": ("orange", 20, True), "ACCOUNT_UNSURE": ("orange", 20, True), "CAPEX": ("orange", 20, True), "PDF_B2B": ("orange", 16, True),
    "MENTION_MISSING": ("orange", 20, True), "REVERSE_CHARGE": ("orange", 18, True), "RATE_UNUSUAL": ("orange", 25, True), "RESTAURANT": ("orange", 16, True),
    "RECEPTION": ("orange", 16, True), "GIFT": ("orange", 16, True), "HOTEL": ("orange", 16, True), "FINE": ("orange", 16, True), "CAR": ("orange", 16, True),
    "OLD_DOC": ("orange", 16, True), "REF_MISSING": ("orange", 16, True), "SUSPICIOUS_TEXT": ("orange", 40, True), "REF_INVALID": ("orange", 16, True),
    "NOT_PROVEN": ("orange", 20, True), "PREPAID": ("orange", 16, True), "SINGLE_READER": ("orange", 30, True), "DUPLICATE_POSSIBLE": ("orange", 30, True),
    "ROUNDING": ("orange", 16, True), "TRIANGULAR": ("orange", 30, True), "OUT_OF_BASE": ("orange", 20, True), "DOC_TYPE": ("orange", 30, True), "VAT_LATE_SOON": ("orange", 16, True), "OVERRIDE": ("orange", 16, True),
}


FIELD_FR = {"number": "numéro", "date": "date", "total_incl": "total TVAC", "total_excl": "total HTVA", "total_vat": "montant de la TVA",
            "vat_lines": "TVA par taux", "partner.name": "nom du fournisseur ou du client"}


def dec(v):
    return None if v in (None, "") else Decimal(str(v))


def canon_number(n) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(n or "").upper())


def partner_key(p: dict) -> str:
    return p.get("vat") or "N:" + "".join(c for c in unicodedata.normalize("NFKC", p.get("name") or "").casefold() if c.isalnum())[:40]


def account(client: dict, concept: str) -> str | None:
    """R18: a client file names its own accounts; defaults serve only synthetic clients without any (a demo dossier in Winbooks has its own chart)."""
    if client.get("accounts") or client.get("data_class") != "synthetic":
        return (client.get("accounts") or {}).get(concept)
    return C[concept][1] if concept in C else CENTRAL.get(concept)


RX_PLATE = re.compile(r"\b[12]-?[A-Z]{3}-?\d{3}\b")
CAR_KW = ("fine", "fuel", "car_insurance", "car_lease", "repair_car", "asset_vehicle")


def keyword_concepts(text: str) -> list[str]:
    hits = [(len(m[0]), -i, k) for i, (k, rx) in enumerate(_KW.items()) if (m := rx.search(text or ""))]
    out = [k for _, _, k in sorted(hits, reverse=True)]
    if RX_PLATE.search(text or ""):  # a Belgian number plate: car costs have their own VAT limit, they must never pass for something else
        return [k for k in out if k in CAR_KW] or ["car_lease" if re.search(r"leas|loyer|huur|location|rent", text, re.I) else "repair_car"]
    return out


def bucket(rate, cat) -> str:
    """"21", or "0 AE", "0 E"... : amounts without VAT are kept apart by legal category."""
    return f"0 {cat}" if rate == "0" and cat else rate or ""


def line_key(desc) -> str:
    """Description without numbers, accents or punctuation: "Abonnement 10/2026" and "Abonnement 11/2026" are the same line."""
    t = unicodedata.normalize("NFKD", str(desc or "").lower()).encode("ascii", "ignore").decode()
    k = " ".join(re.findall(r"[a-z]{2,}", t))[:120]
    return k if len(k) >= 5 else ""


RX_EXTRA = re.compile(r"\W*(frais (d.|de )?(envoi|administratifs?|livraison|exp[ée]dition|port)|verzendkosten|leveringskosten|administratiekost(en)?|delivery (costs?|charges?)|shipping (costs?|charges?)|port et emballage|arrondi|afronding)\W*", re.I)
RX_DISCOUNT = re.compile(r"\W*(?:(?:commerci[eë]le|commercial|extra|trade|volume|quantity|kaufm[äa]nnischer) )?(\w+(korting|rabatt)\b|remise(?! en\b)|rabais|ristourne|r[ée]duction|escompte|korting|discount|rebate|rabatt|skonto)", re.I)


def is_extra(line: dict) -> bool:
    """Pure discounts and delivery charges only: they follow the main line. "Laptop, frais d'envoi inclus" is a laptop."""
    d = line["description"]
    return bool(line.get("adjustment") and (Decimal(line["net"]) < 0 or d == "Supplément" or RX_DISCOUNT.match(d)) or RX_EXTRA.fullmatch(d) or Decimal(line["net"]) < 0 and RX_DISCOUNT.match(d))


def classify_line(line: dict, partner: dict | None, supplier_name: str, ai: str | None, memory: list) -> tuple[str | None, bool]:
    """(concept, sure). Evidence order: same line already validated by a human, AI suggestion (when allowed), history + keywords, supplier name.
    Only the first one is ever "sure": anything else is a proposal the human confirms once."""
    hist = [c for c in (partner or {}).get("concepts", []) if c in C]
    price = dec_safe(line.get("unit_price"))
    if price is None and line.get("net"):
        price = abs(Decimal(line["net"]))

    def size(c):
        if c in DURABLE and price is not None and price < 1000:
            return DURABLE[c]
        if c == "small_equipment" and price is not None and price >= 1000:
            return "asset_machine"
        return c
    if memory:
        return size(memory[0]), len(memory) == 1 and size(memory[0]) == memory[0]
    if ai:
        return size(ai), False
    kws = list(dict.fromkeys(size(k) for k in keyword_concepts(line["description"])))
    if not kws:
        if hist:
            return size(hist[0]), False
        name = keyword_concepts(supplier_name)
        return (size(name[0]) if name else None), False
    if kws[0] in hist:
        return kws[0], False
    if hist:  # keywords and history disagree: propose the better fit for the VAT rate, ask the human
        both = [k for k in kws if k in hist]
        fits = [k for k in both + kws + hist if line.get("vat_rate") in C[k][4].split()]
        return (fits or kws)[0], False
    name = [size(k) for k in keyword_concepts(supplier_name)]
    agree = next((k for k in kws if k in name), None)
    return agree or kws[0], False


def dec_safe(v):
    try:
        return Decimal(str(v).replace(",", ".").strip()) if v not in (None, "") else None
    except ArithmeticError:
        return None


def deduction(client, concept, line_price, text) -> Decimal | None:
    if client.get("regime") == "franchise" or concept in NO_DEDUCTION:
        return D0
    if concept in CAR:
        p = client.get("car_vat_pct")
        return None if p is None else Decimal(str(min(p, 50))) / 100
    if concept == "gift":
        return Decimal(1) if line_price is not None and line_price < 50 and not RX_ALCOHOL.search(text) else D0
    return Decimal(1)


def rate_issue(concept, rate, d: date) -> str | None:
    if rate not in ("0", "6", "12", "21"):
        return f"Taux de TVA {rate} % inconnu en Belgique."
    if concept == "hotel" and rate in ("6", "12"):
        ok = rate == "6" if d < date(2026, 3, 1) else rate == "12" or d <= date(2026, 6, 30)
        return None if ok else f"Hébergement facturé à {rate} % : le taux est de 12 % depuis le 1er mars 2026 (transition terminée le 30 juin 2026)." if rate == "6" \
            else "Hébergement facturé à 12 % avant le 1er mars 2026 : le taux était de 6 %."
    if concept in C and rate not in C[concept][4].split() and rate != "0":
        return f"Taux de {rate} % inhabituel pour « {C[concept][0]} »."
    return None


def split_vat(total: Decimal, bases: list[Decimal]) -> list[Decimal]:
    """Share a printed VAT amount over several bases, to the cent, remainder on the largest."""
    s = sum(bases)
    if len(bases) == 1 or s == 0:
        return [total] + [D0] * (len(bases) - 1)
    out = [q(total * b / s) for b in bases]
    out[max(range(len(bases)), key=lambda i: abs(bases[i]))] += total - sum(out)
    return out


def evaluate(client: dict, f: dict, ctx: dict) -> dict:
    """ctx: format, issues, partner, duplicate, duplicate_possible, ai_concepts, concepts (human choice per line),
    situation (human choice), confirmed (check ids accepted by the human), text."""
    checks, confirmed = [], set(ctx.get("confirmed") or [])

    def flag(i, msg, field=None):
        colour, pts, can = CHECKS[i]
        if not any(c["id"] == i and c["msg"] == msg for c in checks):
            checks.append({"id": i, "colour": colour, "points": pts, "confirmable": can, "key": f"{i}|{msg}", "confirmed": can and f"{i}|{msg}" in confirmed, "msg": msg, "field": field})

    res = {"direction": None, "situation": None, "postings": [], "grids": {}, "entry": None, "line_concepts": []}

    def done():
        active = [c for c in checks if not c["confirmed"]]
        reds = [c for c in active if c["colour"] == "red"]
        seen, lost = set(), 0
        for c in checks:
            if c["id"] not in seen:
                seen.add(c["id"])
                lost += c["points"]
        score = max(0, 100 - lost)
        any_red, any_orange = any(c["colour"] == "red" for c in checks), any(c["colour"] == "orange" for c in checks)
        score = min(score, 39) if any_red else max(40, min(score, 84)) if any_orange else score
        res.update(checks=sorted(checks, key=lambda c: (c["colour"] != "red", -c["points"])), score=score,
                   colour="red" if any_red else "orange" if any_orange else "green",
                   can_approve=not reds and res["entry"] is not None)
        return res

    for i in ctx.get("issues") or []:
        flag(i["id"], i["msg"], i.get("field"))
    sup, cus, me = f["supplier"], f["customer"], client["vat"]

    # --- R4 / R5: is it bookable at all
    if f["doc_kind"] not in ("invoice", "credit_note"):
        flag("NOT_INVOICE", "Ce document n'est ni une facture ni une note de crédit. Il ne peut pas être comptabilisé.")
        return done()
    cn = f["doc_kind"] == "credit_note"
    if cus.get("vat") == me and sup.get("vat") != me:
        direction, partner = "purchase", sup
    elif sup.get("vat") == me and cus.get("vat") != me:
        direction, partner = "sale", cus
    else:
        flag("WRONG_RECIPIENT", f"Le numéro de TVA du dossier ({me}) n'est ni celui du fournisseur ({sup.get('vat') or 'absent'}) ni celui du client ({cus.get('vat') or 'absent'}) imprimé sur le document.")
        return done()
    res["direction"] = direction
    known = ctx.get("partner")

    # --- mandatory fields, identifiers, dates
    d, today = iso_date(f["date"]), iso_date(client.get("today")) or date.today()
    for k, v in (("number", f["number"]), ("date", d), ("total_incl", f["total_incl"]), ("total_excl", f["total_excl"]), ("total_vat", f["total_vat"]),
                 ("vat_lines", f["vat_lines"]), ("partner.name", partner_key(partner) != "N:" and (partner.get("name") or (known or {}).get("name")))):
        if not v:
            flag("FIELD_MISSING", f"Information obligatoire absente ou illisible : {FIELD_FR[k]}.", k)
    if direction == "purchase" and not sup.get("vat") and sup.get("country") in (None, "BE") and dec_safe(f["total_vat"]):
        flag("FIELD_MISSING", "Numéro de TVA du fournisseur absent : mention obligatoire, la TVA ne serait pas déductible.", "partner.vat")
    if known and len(str(known.get("ref") or "")) > 10:
        flag("ACCOUNT_MISSING", f"Référence Winbooks trop longue (10 caractères maximum) : {known['ref']}.")
    if partner.get("vat") and not vat_ok(partner["vat"]) and not (partner.get("country") and partner["country"] not in EU | {"BE"}):
        flag("VAT_NUMBER_INVALID", f"Numéro de TVA {partner['vat']} : chiffre de contrôle ou format incorrect.", "partner.vat")
    if direction == "purchase":
        trusted = list(dict.fromkeys([*((known or {}).get("ibans") or []), *(ctx.get("accounts") or [])]))  # known card, then documents already approved
        for acct in dict.fromkeys(filter(None, [sup.get("iban"), sup.get("bank_other"), *(sup.get("accounts") or [])])):  # every account printed, not only the first
            if re.match(r"[A-Z]{2}\d{2}", acct) and not iban_ok(acct):
                flag("IBAN_INVALID", f"IBAN {acct} : clé de contrôle incorrecte.", "supplier.iban")
            if known and not trusted:
                flag("NEW_PARTNER", f"Premier compte bancaire pour ce fournisseur : vérifier {acct}.", "supplier.iban")
            elif trusted and acct not in trusted:
                flag("IBAN_CHANGED", f"Compte {acct} différent de celui connu ({', '.join(trusted)}). Risque de fraude : téléphoner au fournisseur à un numéro déjà connu.", "supplier.iban")
    if f.get("payment_ref") and not ogm_ok(f["payment_ref"]):
        flag("REF_INVALID", f"Communication structurée {f['payment_ref']} : clé de contrôle incorrecte.", "payment_ref")
    if f["currency"] != "EUR":
        flag("CURRENCY", f"Devise {f['currency'] or 'inconnue'} : à encoder manuellement dans Winbooks avec le cours du jour.", "currency")
    if not known:
        flag("NEW_PARTNER", f"{'Premier document de ce fournisseur' if direction == 'purchase' else 'Premier document pour ce client'} : vérifier nom, TVA et IBAN. La fiche sera créée dans Winbooks.")
    if ctx.get("duplicate"):
        flag("DUPLICATE", f"Déjà enregistré : {ctx['duplicate']}")
    elif ctx.get("duplicate_possible"):
        flag("DUPLICATE_POSSIBLE", f"Ressemble à un document existant : {ctx['duplicate_possible']}")
    if INJECT.search(ctx.get("text") or ""):
        flag("SUSPICIOUS_TEXT", "Le document contient un texte qui s'adresse au logiciel. Il a été ignoré.", "mentions")
    book_date = d
    if d:
        closed = iso_date(client.get("closed_until"))
        if d > today:
            flag("FUTURE_DATE", f"Date de facture {d:%d/%m/%Y} dans le futur.", "date")
        if closed and d <= closed:
            book_date = closed + timedelta(days=1)
            flag("PERIOD_CLOSED", f"La période du {d:%d/%m/%Y} est clôturée. Si vous confirmez, l'écriture sera datée du {book_date:%d/%m/%Y}.", "date")
        if direction == "purchase":
            limit = date(d.year + 3, 12, 31)
            if today > limit:
                flag("VAT_LATE", f"Délai de déduction de la TVA dépassé depuis le {limit:%d/%m/%Y} (AR n°3, art. 4).", "date")
            elif (limit - today).days < 90:
                flag("VAT_LATE_SOON", f"La TVA doit figurer dans une déclaration déposée avant le {limit:%d/%m/%Y}.", "date")
        if (today - d).days > 180:
            flag("OLD_DOC", f"Document vieux de {(today - d).days} jours : vérifier qu'il n'a pas déjà été payé ou comptabilisé.", "date")
    if cn and not f.get("ref_invoice"):
        flag("REF_MISSING", "La note de crédit ne mentionne pas la facture d'origine.", "ref_invoice")
    if client.get("vat_codes_checked") is False and client.get("data_class") != "synthetic":
        flag("ACCOUNT_MISSING", f"Dossier pas encore vérifié par le comptable : contrôler comptes et codes TVA, puis cocher « Vérifié par le comptable » dans Réglages.")
    if client.get("regime", "normal") != "normal":
        flag("CLIENT_REGIME", "Régime TVA du dossier non pris en charge automatiquement (franchise, mixte ou partiel).")
    if any(c["id"] in ("FIELD_MISSING", "CURRENCY") for c in checks):
        return done()

    # --- R7: arithmetic
    te, tv, ti = Decimal(f["total_excl"]), Decimal(f["total_vat"]), Decimal(f["total_incl"])
    vl = {bucket(v["rate"], (v.get("categories") or [None])[0]): (Decimal(v["base"]), Decimal(v["vat"])) for v in f["vat_lines"]}
    why = {bucket(v["rate"], (v.get("categories") or [None])[0]): v.get("reason") or "" for v in f["vat_lines"]}
    if len(vl) != len(f["vat_lines"]) or sum(b for b, _ in vl.values()) != te or sum(v for _, v in vl.values()) != tv or te + tv != ti:
        flag("TOTALS_MISMATCH", f"Les montants ne s'additionnent pas : bases {sum(b for b, _ in vl.values())}, HTVA {te}, TVA {tv}, total {ti}.", "total_incl")
        return done()
    if ti <= 0 or te <= 0:
        flag("NEGATIVE", "Total nul ou négatif : à traiter manuellement.", "total_incl")
        return done()
    tol = CENT if ctx["format"] == "ubl" else max(Decimal("0.02"), CENT * len(f["lines"]))
    for k, (b, v) in vl.items():
        r = k.split()[0]
        diff = abs(v - q(b * Decimal(r) / 100))
        if diff > tol:
            flag("VAT_MISMATCH", f"TVA {r} % : {v} imprimé, {q(b * Decimal(r) / 100)} attendu sur une base de {b}.", "vat_lines")
        elif diff:
            flag("ROUNDING", f"TVA {r} % : écart d'arrondi de {diff}. Le montant imprimé est conservé.", "vat_lines")

    # --- accounts, line by line
    only = (next(iter(vl)).split() + [None])[:2] if len(vl) == 1 else (None, None)  # one rate on the document: it is the rate of every line
    lines = [ln if ln.get("vat_rate") else {**ln, "vat_rate": only[0], "vat_cat": only[1]} for ln in f["lines"] if ln.get("net") is not None]
    by_rate = {}
    for n, ln in enumerate(lines):
        by_rate.setdefault(bucket(ln["vat_rate"], ln.get("vat_cat")) if ln.get("vat_rate") else None, []).append(n)
    gross = {r: sum(Decimal(lines[n]["net"]) for n in by_rate[r]) for r in by_rate}
    if set(gross) == set(vl) and tv and all(abs(gross[r] - b - v) <= CENT * len(by_rate[r]) for r, (b, v) in vl.items()):  # receipt: prices include VAT
        for r, (b, _) in vl.items():
            for n, net in zip(by_rate[r], split_vat(b, [Decimal(lines[n]["net"]) for n in by_rate[r]])):
                lines[n] = {**lines[n], "net": str(net), "unit_price": None}
    mism = set(by_rate) != set(vl) or any(abs(sum(Decimal(lines[n]["net"]) for n in by_rate[r]) - vl[r][0]) > CENT for r in vl if r in by_rate)
    def mine(c):  # an account chosen for a purchase means nothing on a sale, and the reverse
        return c in C and (c in PURCHASE) == (direction == "purchase")
    human = {k: c for k, c in (ctx.get("concepts") or {}).items() if mine(c)}
    said = {k: c for k, c in (ctx.get("ai_concepts") or {}).items() if mine(c)}  # numbered over every line read, priced or not
    ai = {str(n): said[str(i)] for n, i in enumerate(i for i, ln in enumerate(f["lines"]) if ln.get("net") is not None) if str(i) in said}
    mem = {k: [c for c in v if mine(c)] for k, v in (ctx.get("memory") or {}).items()}
    chosen = []
    if direction == "purchase":
        for n, ln in enumerate(lines):
            if str(n) in human:
                chosen.append((human[str(n)], True))
            else:
                chosen.append(classify_line(ln, known, sup.get("name") or "", ai.get(str(n)), mem.get(str(n)) or []))
    else:
        text = " ".join(f["mentions"])
        for n, ln in enumerate(lines):
            if str(n) in human:
                chosen.append((human[str(n)], True))
            elif mem.get(str(n)):
                chosen.append((mem[str(n)][0], len(mem[str(n)]) == 1))
            elif ln.get("vat_cat") == "K":
                chosen.append(("sales_goods", True))
            elif ai.get(str(n)):
                chosen.append((ai[str(n)], False))
            else:  # goods or services: a guess, so always confirmed the first time and remembered afterwards
                svc = RX_SERVICE.search(ln["description"]) or ((ln.get("vat_cat") == "AE" or not ln.get("vat_cat") and RX_COCO.search(text)) and (partner.get("vat") or "BE")[:2] != "BE" and not RX_TRIANGLE.search(text))
                chosen.append(("sales_services" if svc else "sales_goods", False))
    main = max((n for n in range(len(lines)) if chosen[n][0]), key=lambda n: abs(Decimal(lines[n]["net"])), default=None)
    for n, ln in enumerate(lines):  # discounts and delivery charges follow the main line of the same rate
        if str(n) not in human and main is not None and n != main and is_extra(ln):
            same = [m for m in by_rate.get(bucket(ln.get("vat_rate"), ln.get("vat_cat")), []) if m != n and not is_extra(lines[m])]
            chosen[n] = chosen[max(same, key=lambda m: Decimal(lines[m]["net"]))] if same else chosen[main]
    for n, ln in enumerate(lines):  # any other negative line ("geste commercial") may belong to something else this time
        if str(n) not in human and Decimal(ln["net"]) < 0 and not is_extra(ln) and any(c != chosen[n][0] for c, _ in chosen):
            chosen[n] = (chosen[n][0], False)
    for n, ln in enumerate(lines):
        if not chosen[n][1]:
            flag("ACCOUNT_UNSURE", ("Vente de biens ou de services ? " if direction == "sale" else "") + f"Compte à confirmer pour « {ln['description'][:60] or 'ligne sans texte'} » : "
                 + (C[chosen[n][0]][0] if chosen[n][0] else "aucune proposition") + ".", f"line{n}")
    if not lines or mism:
        concepts = {c for c, _ in chosen if c}
        if len(concepts) == 1:  # every line goes to the same account: the VAT summary is enough
            only = concepts.pop()
            lines = [{"description": f["lines"][0]["description"] if f["lines"] else "", "net": str(b), "unit_price": None, "vat_rate": r.split()[0], "vat_cat": (r.split() + [None])[1]} for r, (b, _) in vl.items()]
            sure = all(s for _, s in chosen)
            chosen = [(human.get(str(i), only), str(i) in human or sure) for i in range(len(lines))]
            by_rate = {r: [i] for i, r in enumerate(vl)}
            if f["lines"]:
                flag("NOT_PROVEN", "La somme des lignes lues ne correspond pas au total. Sans effet si toutes les lignes vont au même compte.", "lines")
        else:
            c0 = (known or {}).get("concepts", [None])[0] if known and len((known or {}).get("concepts", [])) == 1 else None
            c0 = human.get("0") or (c0 if mine(c0) else None)  # several accounts possible: the human chooses, never the program
            per = {}
            for i, ln in enumerate(f["lines"]) if not lines else ():  # receipt whose prices include VAT: no net per line, but one account per rate may be clear
                per.setdefault(ln.get("vat_rate"), set()).add(said.get(str(i)))
            clear = {r: next(iter(per[r.split()[0]])) for r in vl if len(per.get(r.split()[0], ())) == 1}
            if len(clear) == len(vl) == len(per) and None not in clear.values():
                flag("NOT_PROVEN", "Prix TVA comprise : les montants par taux servent de base, un compte est proposé par taux.", "lines")
            else:
                clear = {}
                flag("LINES_MISMATCH", "La somme des lignes lues ne correspond pas aux bases TVA : la répartition entre comptes doit être vérifiée.", "lines")
            lines = [{"description": "", "net": str(b), "unit_price": None, "vat_rate": r.split()[0], "vat_cat": (r.split() + [None])[1]} for r, (b, _) in vl.items()]
            chosen = [(human.get(str(i)) or clear.get(r) or c0, False) for i, r in enumerate(vl)]
            by_rate = {r: [i] for i, r in enumerate(vl)}
    res["line_concepts"] = [{"description": ln["description"], "net": ln["net"], "vat_rate": ln.get("vat_rate"), "concept": c, "sure": s} for ln, (c, s) in zip(lines, chosen)]
    if any(c is None for c, _ in chosen):
        flag("ACCOUNT_MISSING", "Aucun compte proposé pour au moins une ligne : à choisir.", "lines")
        return done()

    # --- VAT treatment
    mtxt = " ".join(f["mentions"])
    country = (partner.get("vat") or "")[:2] if vat_ok(partner.get("vat")) else partner.get("country")
    if RX_SPECIAL.search(mtxt):
        flag("SITUATION_UNKNOWN", "Régime particulier (marge ou agence de voyages) : à traiter manuellement.", "mentions")
        return done()
    forced = ctx.get("situation") if ctx.get("situation") in SITUATIONS[direction] else None
    if forced:
        flag("OVERRIDE", f"Traitement TVA choisi par l'utilisateur : {forced}.")
    forced, _, rc_rate = (forced or "").partition("/")  # "EUG/6": goods from the EU, 6 % in Belgium
    forced, rc_rate = forced or None, rc_rate or "21"
    triangle = RX_TRIANGLE.search(mtxt)

    def treatment(key, concept, desc):
        """Family: DOM, CO, EUI, EUG, EUS, NEU, EX, FR, FV, HB | sale: T, CO, EUS, EUG, EXP, 0, HB. None = unknown.
        The human's choice solves the amounts without VAT; it never moves amounts on which VAT is printed, and the reverse."""
        goods = C[concept][3]
        rate, cat = (key.split() + [None])[:2]
        if rate != "0":
            return "T" if direction == "sale" else forced if forced in ("DOM", "FV") else "DOM" if country == "BE" else "FV"
        cat = cat if cat in ("AE", "K", "G", "E", "Z", "O") else None  # the printed UBL category wins over any free text
        txt = why[key] + " " + desc + " " + mtxt if why[key] else desc + " " + mtxt
        coco = cat == "AE" or cat is None and bool(RX_COCO.search(txt))
        if cat and cat != "AE" and RX_COCO.search(why[key]):  # category and legal reason contradict each other
            return None
        out = cat in (None, "E", "Z", "O") and not coco and bool(RX_OUT.search(why[key]) or desc)
        if out and not desc and (RX_00.search(why[key]) or RX_47.search(why[key])):  # one Peppol reason for two kinds of amounts: the lines tell them apart
            if not any(k[3] for k in groups if k[0] == key):
                return None
            out = False
        eu = country in EU and (country != "XI" or goods)  # Northern Ireland belongs to the EU VAT area for goods only
        if direction == "sale":
            if country == "BE":
                if cat == "K":
                    return None
                return "CO" if coco else "HB" if out else "EXP" if cat == "G" or RX_47.search(why[key] or mtxt) else "0" if RX_00.search(why[key] or mtxt) else None
            if eu:
                if cat == "G":
                    return "EXP"
                if cat == "K" or triangle and (coco or goods) or cat is None and RX_GOODS.search(txt):
                    return "EUG"
                return ("EUS" if not goods else None) if coco else "HB" if out else None
            return "HB" if out else "EXP" if country and cat != "K" else None
        if country == "BE":
            if coco:
                return "CO"
            if cat in ("K", "G"):
                return None
            if RX_FRANCHISE.search(txt):
                return "FR"
            if out:
                return "HB"
            return "EX" if RX_EXEMPT.search(txt) or concept in EXEMPT_BY_NATURE or (concept == "documentation" and (cat == "Z" or cat is None and RX_PRESS.search(desc or why[key] or texts[key, concept]))) else None
        if not country:
            return None
        if concept in EXEMPT_BY_NATURE and not coco:
            return "EX"
        if cat == "E" and not eu and not goods or cat == "E" and eu and not RX_GOODS.search(txt):
            return None
        if eu:
            if RX_FRANCHISE.search(txt) or (partner.get("vat") or "").endswith("EX"):
                return None
            if concept == "repair_building" and not (cat == "K" or cat is None and RX_GOODS.search(txt)):
                return "EUI"
            return "EUG" if cat == "K" or triangle or (cat != "AE" and (RX_GOODS.search(txt) or goods)) else "EUS"
        return "IMP" if goods else "NEU"

    # --- postings per (rate, concept, deduction)
    groups, texts = {}, {}
    for r, idx in by_rate.items():
        for n in idx:
            c = chosen[n][0]
            texts[r, c] = texts.get((r, c), "") + " " + lines[n]["description"]
            price = dec_safe(lines[n].get("unit_price"))
            if price is None and Decimal(lines[n]["net"]) > 0:
                price = Decimal(lines[n]["net"])
            dd = deduction(client, c, price, lines[n]["description"]) if direction == "purchase" else Decimal(1)
            if dd is None:
                flag("CAR_RATE_MISSING", "Frais de voiture : le pourcentage de TVA déductible n'est pas configuré dans le dossier (car_vat_pct).")
                return done()
            if c == "gift" and Decimal(lines[n]["net"]) < 0:
                dd = next((k[2] for k in groups if k[0] == r and k[1] == c), dd)
            out = RX_OUT.search(lines[n]["description"]) if r.split()[0] == "0" else None  # deposits and cash discounts are kept apart
            g = groups.setdefault((r, c, dd, out[0] if out else ""), [D0])
            g[0] += Decimal(lines[n]["net"])
    postings = []
    choice = forced if forced not in ("T", "DOM", "FV") else None
    undecided = any(k[0].split()[0] == "0" and treatment(k[0], k[1], k[3]) is None for k in groups)
    for r, (b, v) in vl.items():
        keys = [k for k in groups if k[0] == r]
        bases = [groups[k][0] for k in keys]
        bases[max(range(len(bases)), key=lambda i: abs(bases[i]))] += b - sum(bases)  # at most one cent, checked above
        for k, base, vat in zip(keys, bases, split_vat(v, bases)):
            if base == 0 and vat == 0:
                continue
            t = treatment(r, k[1], k[3])
            if choice and r.split()[0] == "0" and (t is None or not undecided):  # solve what is undecided; otherwise correct the proposal
                t = choice
            if t == "IMP":
                flag("IMPORT_GOODS", "Marchandises venant de l'extérieur de l'UE : la TVA se comptabilise sur le document douanier, pas sur cette facture.")
                return done()
            if t is None:
                flag("SITUATION_UNKNOWN", f"Pas de TVA sur {base} EUR et aucune mention légale reconnue : le traitement TVA doit être choisi.", "mentions")
                return done()
            rate = r.split()[0]
            if direction == "purchase" and t in RC:
                rate = rc_rate
                vat = q(base * int(rate) / 100)
            if direction == "purchase" and t in ("EX", "FR", "HB"):
                vat = D0
            ded = D0 if t in ("FV", "EX", "FR", "HB") else q(vat * k[2])
            postings.append({"concept": k[1], "rate": rate, "base": base, "vat": vat, "deductible_vat": ded if direction == "purchase" else D0, "d": k[2], "treatment": t,
                             "hb": ("2" if re.search(r"escompte|contant|cash", (why[r] + k[3]), re.I) else "1" if re.search(r"consign|vidange|leeggoed|statiegeld|returnable", (why[r] + k[3]), re.I) else "3") if t == "HB" else ""})
            if msg := (rate_issue(k[1], r, d) if direction == "purchase" and t == "DOM" else None):
                flag("RATE_UNUSUAL", msg, "vat_lines")
            elif r.split()[0] not in ("0", "6", "12", "21"):
                flag("RATE_UNUSUAL", f"Taux {r} % inconnu en Belgique.", "vat_lines")
    res["postings"] = postings

    # --- notes the reviewer must see whatever the score (PLAN section 5, last paragraph)
    cs, ts = {p["concept"] for p in postings}, {p["treatment"] for p in postings}
    if direction == "purchase":
        if any(c.startswith("asset_") for c in cs):
            flag("CAPEX", "Investissement (grille 83) : confirmer l'activation, la durée d'amortissement et la mise en service.")
        for p in postings:
            c, ttc = p["concept"], p["base"] + p["vat"]
            if c == "restaurant":
                flag("RESTAURANT", f"Restaurant {ttc} TTC : TVA non déductible. Impôt : 69 % déductible, {q(ttc * 31 / 100)} en dépenses non admises (code 1208). Noter convives et motif.")
            elif c == "reception":
                flag("RECEPTION", f"Réception {ttc} TTC : TVA non déductible. Impôt : 50 % déductible, {q(ttc / 2)} en dépenses non admises (code 1207).")
            elif c == "gift":
                flag("GIFT", f"Cadeaux : TVA {'déductible (moins de 50 EUR pièce)' if p['d'] else 'non déductible'}. Impôt : 50 %. Noter les bénéficiaires.")
            elif c == "hotel":
                flag("HOTEL", "Hôtel : TVA non déductible. Les repas doivent être isolés (69 % à l'impôt).")
            elif c == "fine":
                flag("FINE", f"Amende {ttc} : 0 % déductible à l'impôt (code 1203). À charge de l'entreprise ou du conducteur ?")
            elif c in CAR or c == "car_insurance":
                flag("CAR", f"Frais de voiture : TVA déductible à {p['d'] * 100:.0f} %. Impôt selon CO2 et date de commande du véhicule : indiquer la plaque." if c in CAR
                     else "Assurance voiture : déduction à l'impôt selon le CO2 du véhicule.")
        if ts & RC:
            flag("REVERSE_CHARGE", f"Autoliquidation : la TVA belge est calculée à {rc_rate} % sur tout le document. Confirmer le taux et la nature (biens ou services) ; un autre taux se choisit dans « Traitement TVA »."
                 + (" Travaux sur un immeuble en Belgique par une entreprise étrangère : grille 87, pas 88." if "EUI" in ts else "")
                 + (" Si la prestation concerne un immeuble situé en Belgique, choisir « Travaux immobiliers, fournisseur UE »." if "EUS" in ts and cs & {"subcontracting", "rent", "cleaning"} else ""))
        if any(p["treatment"] == "DOM" and p["concept"] in ("repair_building", "subcontracting", "cleaning") for p in postings):
            flag("MENTION_MISSING", "TVA facturée : s'il s'agit de travaux ou de nettoyage sur un immeuble, l'autoliquidation est attendue entre assujettis (AR n°1, art. 20). Vérifier avant de déduire.", "mentions")
        if "FV" in ts:
            flag("FOREIGN_VAT", "TVA étrangère : jamais déductible en grille 59. Si vous confirmez, le TTC passe en charge ; demander le remboursement via Intervat.")
        if "EX" in ts and not (RX_EXEMPT.search(mtxt) or cs <= EXEMPT_BY_NATURE or any(v.get("categories") for v in f["vat_lines"] if v["rate"] == "0")):
            flag("MENTION_MISSING", "Pas de TVA et pas de mention d'exonération.", "mentions")
    if "NEU" in ts and not all(s for _, s in chosen):  # a product mistaken for a service would hide an import
        flag("IMPORT_POSSIBLE", "Fournisseur hors UE : confirmer qu'il s'agit d'un service. Pour des marchandises livrées, la TVA se comptabilise sur le document douanier : rejeter.")
    if "HB" in ts:
        flag("OUT_OF_BASE", "Montant hors base TVA (escompte, emballage consigné ou débours) : il n'entre dans aucune grille. Vérifier la nature et le compte.")
    if triangle and not ts <= {"T", "DOM"}:
        flag("TRIANGULAR", "Opération triangulaire entre trois pays : vérifier votre rôle dans la chaîne. L'acheteur-revendeur intermédiaire ne paie pas la TVA en grille 55.")
    if direction == "sale" and ts & {"CO", "EUG", "EUS"} and not cus.get("vat"):
        flag("FIELD_MISSING", "Numéro de TVA du client absent : obligatoire pour une autoliquidation ou une opération intracommunautaire sans TVA.", "partner.vat")
    domestic = country == "BE" and d >= date(2026, 1, 1) and ctx["format"] != "ubl" and not cs <= EXEMPT_BY_NATURE and not ts <= {"EX", "0", "HB"}
    if domestic:
        flag("PDF_B2B", "Facture belge entre assujettis reçue hors Peppol, alors que le format structuré est obligatoire depuis le 1er janvier 2026. Déduction possible si toutes les mentions y sont ; demander la version Peppol."
             if direction == "purchase" else "Vente à un assujetti belge émise hors Peppol : format structuré obligatoire depuis le 1er janvier 2026.")

    res["grids"] = {k: str(v) for k, v in sorted(grids(direction, cn, postings).items())}
    res["situation"] = situation(direction, cn, postings)
    if "54" in res["grids"] and not {"01", "02", "03"} & set(res["grids"]):  # invariant of the return (vat.md section 11)
        flag("TOTALS_MISMATCH", "TVA due sans chiffre d'affaires correspondant : traitement TVA incohérent.")
        return done()
    res["entry"] = entry(client, f, direction, cn, postings, book_date, flag)
    for p in postings:
        for k in ("base", "vat", "deductible_vat", "d"):
            p[k] = str(p[k])
    return done()


def grids(direction, cn, postings) -> dict:
    """Per-document effect on the periodic VAT return (docs/research/vat.md section 3)."""
    g = {}

    def add(k, v):
        if v:
            g[k] = g.get(k, D0) + v
    for p in postings:
        b, v, dv, t = p["base"], p["vat"], p["deductible_vat"], p["treatment"]
        if t == "HB":  # outside the taxable amount: no grid, as in Winbooks' own sample (codes 144200, 244100...)
            continue
        if direction == "sale":
            if cn:
                add("48" if t in ("EUS", "EUG") else "49", b)
                add("64", v)
            else:
                add({"T": {"6": "01", "12": "02", "21": "03"}.get(p["rate"], "00"), "CO": "45", "EUS": "44", "EUG": "46", "EXP": "47", "0": "00"}[t], b)
                add("54", v)
            continue
        sign = -1 if cn else 1
        add(C[p["concept"]][2], sign * (b + v - dv))
        rc = {"CO": ("87", "56", "85"), "EUI": ("87", "56", "85"), "NEU": ("87", "56", "85"), "EUG": ("86", "55", "84"), "EUS": ("88", "55", "84")}.get(t)
        if rc:
            add(rc[0], sign * b)
            if cn:
                add(rc[2], b)
                add("62", v)
                add("61", dv)
            else:
                add(rc[1], v)
                add("59", dv)
        elif cn:
            add("85", b)
            add("63", dv)
        else:
            add("59", dv)
    return g


def situation(direction, cn, postings) -> str:
    p = max(postings, key=lambda x: (x["treatment"] != "HB", x["base"]))
    t, c, r = p["treatment"], p["concept"], int(Decimal(p["rate"]))
    if direction == "sale":
        if cn:
            return {"T": "CS-T", "EUS": "CS-E", "EUG": "CS-E"}.get(t, "CS-0")
        return {"T": f"S{r:02d}", "CO": "SCO", "EUS": "SEUS", "EUG": "SEUG", "EXP": "SEXP", "0": "S00", "HB": "SHB"}[t]
    if cn:
        return {"EUG": "CP-86", "EUS": "CP-88", "CO": "CP-87", "EUI": "CP-87", "NEU": "CP-87", "EX": "CP-NV", "FR": "CP-NV", "HB": "CP-NV"}.get(t) or ("CP-D" if p["d"] == 1 else "CP-0" if p["d"] == 0 else "CP-50")
    if t != "DOM":
        return {"CO": "PCO", "EUG": "PEUG", "EUS": "PEUS", "NEU": "PNEU", "EUI": "PEUI", "EX": "PEX", "FR": "PFR", "FV": "PFV", "HB": "PHB"}[t]
    if c in CAR:
        return f"PCAR{int(p['d'] * 100)}"
    return {"restaurant": "PREST", "hotel": "PHOT", "reception": "PREC", "gift": "PGIFT"}.get(c) or (f"P{r:02d}" if r in (6, 12) else "P" + C[c][2])


# Winbooks' own VAT table (CODEVAT, read in the demo company): zone, then per nature (81, 82, 83) the digit for fully, partly and not deductible.
BUY = {"DOM": ("1", "152", "152", "152"), "CO": ("1", "4  ", "364", "364"), "EUI": ("1", "4  ", "364", "364"),
       "EUG": ("2", "142", "152", "1 2"), "EUS": ("2", "3  ", "364", "3 4"), "NEU": ("3", "3 4", "354", "3 4")}


def buy_code(t, nature, rate, d) -> str:
    """Standard code of a purchase with VAT; where Winbooks has none, a key the client file can fill in."""
    zone, *kinds = BUY[t]
    kind = kinds[int(nature) - 1][0 if d == 1 else 2 if d == 0 else 1]
    end = {"6": 2, "12": 3, "21": 4}.get(rate)
    if kind == " " or not end:
        return f"{t}/{nature}/{rate}/{d.normalize():f}"
    return f"1{zone}{nature}{kind}{end - (zone + nature + kind == '325'):02d}"  # 132501 is 6 %, where every other series starts at 02


def vat_code(client, side, t, nature, rate, d, hb="") -> tuple[str | None, str | None]:
    """(Winbooks internal VAT code, or None; standard code or key to look for in vat_codes).
    R18: a real client only gets codes its own file gives, or seen in the official import sample."""
    from .winbooks import OFFICIAL_CODES
    if t == "HB":  # 1 packaging, 2 cash discount, 3 other
        key = ("244" if side == "sale" else "144") + hb + "00"
    elif side == "sale":
        key = {"T": {"6": "211200", "12": "211300", "21": "211400"}.get(rate), "0": "211100", "CO": "212000", "EUG": "221000", "EUS": "222000", "EXP": "231000"}.get(t)
    else:
        key = f"11{nature}101" if t in ("EX", "FR", "FV") else buy_code(t, nature, rate, d)
    table = client.get("vat_codes") or {}
    if key in table:
        return table[key] or None, key  # the client file may confirm ("x": "x") or translate a code
    if key and "/" not in key and (client.get("data_class") == "synthetic" or key in OFFICIAL_CODES and client.get("vat_codes_checked")):
        return key, key
    return None, key


def entry(client, f, direction, cn, postings, book_date, flag) -> dict | None:
    """Balanced Winbooks entry (signs: docs/research/winbooks.md 1.4, checked against the official sample)."""
    s = (1 if direction == "purchase" else -1) * (-1 if cn else 1)  # sign of the cost / revenue line
    lines, vat, missing = [], {}, []

    def acc(k):
        a = str(account(client, k) or "")
        if not re.fullmatch(r"[A-Za-z0-9]{1,8}", a):  # Winbooks would cut a longer number: another account
            missing.append(f"compte « {k} »" + (f" ({a} : 8 caractères maximum)" if a else ""))
        elif client.get("chart") and a not in client["chart"]:  # Winbooks would stop the import: "compte manquant"
            missing.append(f"compte {a} « {C[k][0] if k in C else k} », absent ou bloqué dans Winbooks")
        return a or "?"

    def code(side, t, nature, rate, d, hb):
        c, key = vat_code(client, side, t, nature, rate, d, hb)
        c = str(c or "")
        if not 0 < len(c) <= 6:
            missing.append(f"code TVA « {key} » dans vat_codes ({side}, {t}, nature {nature}, {rate} %, déduction {d})")
        return c or "?"

    turnover = D0
    for p in postings:
        b, v, dv, t, d = p["base"], p["vat"], p["deductible_vat"], p["treatment"], p["d"]
        if direction == "sale":
            vc = code("sale", t, "1", p["rate"], d, p["hb"])
            lines.append({"account": acc(p["concept"]), "amount": s * b, "vatimput": vc})
            turnover += b if t != "HB" else D0
            x = vat.setdefault(vc, {"base": D0, "rows": {}, "ext": ""})
            x["base"] += b
            if v:
                x["rows"]["vat_out"] = x["rows"].get("vat_out", D0) + s * v
            continue
        nature = {"81": "1", "82": "2", "83": "3"}[C[p["concept"]][2]]
        vc = code("purchase", t, nature, p["rate"], d, p["hb"])
        if t in ("EX", "FR", "FV", "HB"):  # no Belgian VAT: full amount is the cost, 0 % code
            lines.append({"account": acc(p["concept"]), "amount": s * (b + v), "vatimput": vc})
            vat.setdefault(vc, {"base": D0, "rows": {}, "ext": ""})["base"] += b + v
            turnover += b + v if t != "HB" else D0
            continue
        lines.append({"account": acc(p["concept"]), "amount": s * b, "vatimput": vc})
        turnover += b
        x = vat.setdefault(vc, {"base": D0, "rows": {}, "ext": ""})
        x["base"] += b
        if d == 0:  # no deduction: the whole VAT is a cost, on the main code (112204, 112404)
            x["rows"]["vat_nonded"] = x["rows"].get("vat_nonded", D0) + s * v
        else:
            x["rows"]["vat_in"] = x["rows"].get("vat_in", D0) + s * dv
        if d != 0 and dv != v:
            x["rows"]["vat_nonded"] = x["rows"].get("vat_nonded", D0) + s * (v - dv)
            x["nd_code"] = code("purchase", t, nature, p["rate"], D0, "")  # second half, as Winbooks books it (112504 with 112204)
            x["total"] = x.get("total", D0) + v
        if t != "DOM":
            k = {"EUG": "vat_ic", "EUS": "vat_ic", "NEU": "vat_report"}.get(t, "vat_rc")
            x["rows"][k] = x["rows"].get(k, D0) - s * v
    total = Decimal(f["total_incl"])
    out = [{"type": "2" if direction == "purchase" else "1", "order": "001", "account": acc("supplier" if direction == "purchase" else "customer"),
            "amount": -s * total, "vatbase": (-1 if cn else 1) * turnover, "vatcode": "", "vatimput": "", "ext": ""}]
    for n, ln in enumerate(lines, 2):
        out.append({"type": "3", "order": f"{n:03d}", "account": ln["account"], "amount": ln["amount"], "vatbase": D0, "vatcode": "", "vatimput": ln["vatimput"], "ext": ""})
    for vc, x in vat.items():
        if not x["rows"]:
            out.append({"type": "4", "order": "VAT", "account": "", "amount": D0, "vatbase": x["base"], "vatcode": vc, "vatimput": "", "ext": ""})
        for k, amount in x["rows"].items():
            main = k in ("vat_in", "vat_out") or k == "vat_nonded" and "vat_in" not in x["rows"]
            ext = (f"VATNDED={x['total']}" if main else "VATSHOW=NO" if k == "vat_nonded" else "") if "total" in x else ""
            out.append({"type": "3", "order": "VAT", "account": acc(k), "amount": amount, "vatbase": x["base"] if main else D0,
                        "vatcode": vc if main else x.get("nd_code", "") if k == "vat_nonded" else "", "vatimput": "", "ext": ext})
    out = [x for x in out if x["type"] == "4" or x["amount"] != 0 or x["vatcode"] and x["vatbase"]]  # VAT of a few cents may round to 0.00: keep its base
    if missing:
        flag("ACCOUNT_MISSING", "À compléter dans le fichier du dossier : " + ", ".join(sorted(set(missing))) + "." + (" Ou choisir un autre compte pour la ligne." if any(m.startswith("compte ") for m in missing) else ""))
        return None
    if sum(x["amount"] for x in out) != 0:  # R17
        flag("TOTALS_MISMATCH", "L'écriture n'est pas équilibrée.")
        return None
    journal = (client.get("journals") or {}).get(("purchase" if direction == "purchase" else "sale") + ("_cn" if cn else ""))
    journal = journal or {("purchase", False): "ACHATS", ("purchase", True): "NCACH", ("sale", False): "VENTES", ("sale", True): "NCVEN"}[(direction, cn)]
    if len(str(journal)) > 6:
        flag("ACCOUNT_MISSING", f"Journal « {journal} » : 6 caractères maximum dans Winbooks.")
        return None
    return {"journal": journal, "dbktype": {("purchase", False): "0", ("purchase", True): "1", ("sale", False): "2", ("sale", True): "3"}[(direction, cn)],
            "date": book_date.isoformat(), "docdate": f["date"], "duedate": f["due_date"] or f["date"],
            "lines": [{**x, "amount": str(x["amount"]), "vatbase": str(x["vatbase"])} for x in out]}
