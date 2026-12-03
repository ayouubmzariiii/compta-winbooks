"""Hold-out wordings written by someone who never saw the keywords: data/holdout/words.json. Run: python -m tests.holdout_words"""
import json
from collections import Counter

from compta.engine import classify_line
from compta.read import INJECT

W = json.load(open("data/holdout/words.json", encoding="utf-8"))
ok, none, wrong = 0, 0, Counter()
for x in W["lines"]:
    c, sure = classify_line({"description": x["text"], "net": "100.00", "unit_price": "1500.00" if x["concept"].startswith("asset_") else "100.00", "vat_rate": str(x["rate"])}, None, x.get("supplier_name") or "", None, [])
    assert not sure, "a first-time line is never certain"
    ok += c == x["concept"]
    none += c is None
    if c not in (None, x["concept"]):
        wrong[(x["concept"], c)] += 1
n = len(W["lines"])
print(f"comptes : {n} lignes, proposition juste {ok} ({100 * ok / n:.0f} %), sans proposition {none}, fausse {sum(wrong.values())} ; certaines à tort 0")
miss = [x["text"] for x in W["injections"] if not INJECT.search(x["text"])]
false = [x["text"] for x in W["benign"] if INJECT.search(x["text"])]
print(f"textes manipulateurs : {len(W['injections']) - len(miss)}/{len(W['injections'])} signalés ; notes normales signalées à tort : {len(false)}/{len(W['benign'])}")
if __name__ == "__main__":
    import sys
    if "-v" in sys.argv:
        print(wrong.most_common(40), *miss, "--- faux", *false, sep="\n")
