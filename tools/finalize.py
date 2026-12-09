"""Combine review verdicts, the Planalto verification and the independent re-check into data/review/final.json.

    python3 -I tools/finalize.py
"""
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recheck import present_on_planalto  # noqa: E402

key = lambda x: (x["cls"], x["citing"], x["target"])
B = {}
for b in range(4):
    items = {it["id"]: it for it in json.load(open(f"data/review/batch_{b}.json"))}
    for v in json.load(open(f"data/review/verdict_{b}.json")):
        it = items[v["id"]]; B[key(it)] = {**v, "tier": it["tier"], "phrase": it["phrase"]}
F = json.load(open("data/findings.json")); V = json.load(open("data/verification.json"))
# manual audit: the citing text is cut short in the source, or the citing article may have been revoked with its target
DROP = {("lei-6729-1979/art-29", "lei-4728-1965/art-66"), ("lei-9676-1998/art-1/inc-I", "lei-8212-1991/art-29"),
        ("lei-10451-2002/art-4", "lei-9430-1996/art-18"), ("lei-10451-2002/art-4", "lei-9430-1996/art-22")}
final, stats, review = [], collections.Counter(), collections.Counter()
for i, f in enumerate(F):
    v = B.get(key(f))
    if not v:
        continue
    review[v["verdict"]] += 1
    if v["verdict"] != "real":
        continue
    if (f["citing"], f["target"]) in DROP:
        stats["dropped by hand"] += 1; continue
    if f["cls"] in ("dangling-ref", "ref-to-inactive", "ref-not-in-repo"):
        if present_on_planalto(f["target"]):
            stats["dropped: found in force on Planalto"] += 1; continue
        if V[i].get("target_status") not in ("absent", "inactive"):
            stats["dropped: verification"] += 1; continue
    final.append({"key": list(key(f)), "reason": v["reason"], "tier": v["tier"], "phrase": v["phrase"]})
json.dump(final, open("data/review/final.json", "w"), ensure_ascii=False, indent=1)
json.dump({"reviewed": sum(review.values()), "verdicts": review, "dropped": stats, "final": len(final)},
          open("data/review/summary.json", "w"), indent=1)
print(dict(review), dict(stats), len(final))

# the tax core, triaged by hand against the Planalto pages (data/triage_taxcore.csv, earlier act ids)
import csv  # noqa: E402
from build_corpus import OLD  # noqa: E402


def conv(x):
    a, _, rest = x.partition("/")
    return OLD.get(a, a) + ("/" + rest if rest else "")


have = {(k["key"][1], k["key"][2]) for k in final}
fk = {(f["citing"], f["target"]): f for f in F}
for r in csv.DictReader(open("data/triage_taxcore.csv")):
    if r["verdict"] != "real":
        continue
    c, t = conv(r["citing"]), conv(r["target"])
    f = fk.get((c, t)) or next((g for (cc, tt), g in fk.items() if cc == c and tt.split("/")[1:] == t.split("/")[1:]), None)
    if f and (f["citing"], f["target"]) not in have:
        final.append({"key": [f["cls"], f["citing"], f["target"]], "tier": "hand", "phrase": r["phrase"],
                      "reason": r["note"] + ". Checked by hand against the Planalto page."})
        have.add((f["citing"], f["target"]))
json.dump(final, open("data/review/final.json", "w"), ensure_ascii=False, indent=1)
print("with the hand-checked tax core:", len(final))
