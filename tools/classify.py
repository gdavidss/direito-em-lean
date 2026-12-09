"""First-pass classification of findings from the words alone; writes data/classified.json.

    python3 -I tools/classify.py

intended  ref-to-repealed-act (forwarded), vigência clauses, rules for a past period
candidate everything else (to verify on the Planalto page and review)
"""
import json, re
F = json.load(open("data/findings.json"))
text = {}
for line in open("data/corpus.tsv", encoding="utf-8"):
    if line.startswith("P\t"):
        f = line.rstrip("\n").split("\t"); text.setdefault(f[1], f[8])

def chain_text(pid):
    """The provision's words and those of its ancestors (a caput's date governs its incisos)."""
    parts, cur = [], pid
    while cur:
        parts.append(text.get(cur, ""))
        cur = cur.rsplit("/", 1)[0] if cur.count("/") > 1 else None
    return " ".join(parts)

VIG = re.compile(r"entra(?:rá|m|rão)? em vigor|produz(?:ir|irá|irão|em|em)? efeitos?|vigorar[áã]|em vigor (?:a partir|na data)|a partir d[eao] .{0,60}em relação a", re.I)
PAST = re.compile(r"(?:até|no exercício(?: financeiro)?(?: de)?|nos exercícios(?: financeiros)?(?: de)?|no ano(?:-calendário)?(?: de)?|nos anos(?:-calendário)?(?: de)?|no período de|durante o ano de|para o exercício de|em)\s+(?:\d{1,2}[º°o]?\s+de\s+[a-zç]+\s+de\s+)?(19\d\d|200\d|201\d|202[0-5])\b", re.I)
out = []
for i, f in enumerate(F):
    cls, c = f["cls"], f["citing"]
    t = chain_text(c)
    if cls == "ref-to-repealed-act":
        v, why = "intended", "the cited act is repealed as a whole; a forwarding rule redirects its citations"
    elif cls.startswith(("dangling", "ref-")) and VIG.search(text.get(c, "")):
        v, why = "intended", "vigência clause: names provisions to date their effect"
    elif cls.startswith(("dangling", "ref-")) and PAST.search(t) and not re.search(r"\b(202[6-9]|20[3-9]\d)\b", t):
        v, why = "intended", "rule for a past period: " + PAST.search(t).group(0)
    else:
        v, why = "candidate", ""
    out.append({"i": i, **f, "first_pass": v, "why": why})
json.dump(out, open("data/classified.json", "w"), ensure_ascii=False, indent=0)
from collections import Counter
print(Counter((r["cls"], r["first_pass"]) for r in out))
acts = {x for r in out if r["first_pass"] == "candidate" for x in (r["citing"].split("/")[0], r["target"].split("/")[0])}
print(len(acts), "acts behind candidates")
