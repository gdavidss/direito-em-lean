"""Print an article as the compiled Planalto page shows it; struck-through text in [~ ~].
    python3 -I tools/planalto_art.py <planalto dir> <act> <art> [chars]"""
import re, sys
from html.parser import HTMLParser
from pathlib import Path

class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True); s.out = []; s.k = 0
    def handle_starttag(s, t, a):
        if t in ("strike", "s", "del"): s.k += 1; s.out.append("[~")
        if t in ("p", "br"): s.out.append("\n")
    def handle_endtag(s, t):
        if t in ("strike", "s", "del"): s.k -= 1; s.out.append("~]")
    def handle_data(s, d): s.out.append(d)

d, act, art = sys.argv[1:4]
n = int(sys.argv[4]) if len(sys.argv) > 4 else 2500
raw = (Path(d) / f"{'cf' if act == 'adct' else act}.htm").read_bytes()
enc = "utf-8" if re.search(rb"charset=[\"']?utf-8", raw[:3000], re.I) else "cp1252"
p = P(); p.feed(raw.decode(enc, "replace"))
t = re.sub(r"[ \t\xa0]+", " ", "".join(p.out)); t = re.sub(r"\n\s*\n+", "\n", t)
if act == "adct":
    t = t[t.rfind("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS"):]
elif act == "cf":
    t = t[:t.rfind("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS")]
num = art.replace("-", r"\s*-\s*")
ms = list(re.finditer(r"(?m)^\s*(?:\[~)?\s*Art\.?\s*" + num + r"(?:\s*[º°o])?(?![\d-])", t))
for m in ms[:1]:
    print(t[m.start():m.start() + n])
if not ms: print("not found")
