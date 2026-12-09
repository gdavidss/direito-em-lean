"""Every article an act has ever had, from its compiled page on planalto.gov.br, with its status there.

    python3 -I tools/planalto_inventory.py <dir of <act>.htm> <out.json>

The repository text (lexifina/brazil-law) drops the file of an article once it is revoked, and leaves out
provisions whose effects start later (LC 214/2025 arts. 168-171, 462, ...). The compiled page keeps both: revoked
text struck through with a note, future text in place. This reads only article headings ("Art. 52.") and decides:
  revoked  every version of the heading is struck through, or its text is only "(Revogado ...)"
  vetoed   the text is only "(VETADO)"
  present  otherwise (in force, or enacted with effects starting later)
Article headings inside quoted amendments (“Art. 9º ...) are skipped.
"""
import html, json, re, sys
from html.parser import HTMLParser
from pathlib import Path

ARTNUM = re.compile(r"^Art\.?\s*(\d{1,2}\.\d{3}|\d{1,4})\s*(?:[º°o])?\s*(-\s*[A-Z]{1,2})?\b")


class Paras(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.cur, self.strike = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("strike", "s", "del"):
            self.strike += 1
        if tag in ("p", "br", "div", "tr"):
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("strike", "s", "del"):
            self.strike = max(0, self.strike - 1)
        if tag in ("p", "div", "tr"):
            self.flush()

    def handle_data(self, data):
        self.cur.append((data, self.strike > 0))

    def flush(self):
        text = "".join(d for d, _ in self.cur)
        struck = sum(len(d.strip()) for d, s in self.cur if s)
        total = sum(len(d.strip()) for d, _ in self.cur)
        t = re.sub(r"\s+", " ", text).strip()
        if t:
            self.paras.append((t, total > 0 and struck / total > 0.6))
        self.cur = []


def inventory(path, act):
    raw = path.read_bytes()
    enc = "utf-8" if re.search(rb"charset=[\"']?utf-8", raw[:3000], re.I) else "cp1252"
    p = Paras()
    p.feed(raw.decode(enc, "replace"))
    p.flush()
    seen = {}
    cur_act, last = act, 0
    for text, struck in p.paras:
        if act == "cf" and last >= 250 and re.match(r"ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS", text, re.I):
            cur_act, last = "adct", 0
        if rm := re.match(r"^Arts\.?\s*(\d+)\s*(?:a|-|–)\s*(\d+)\s*\.?\s*\(?\s*(revogad|vetad)", text, re.I):
            # "Arts. 52 a 58. (Revogados pelo Decreto-lei nº 406, de 1968)"
            lo, hi = int(rm.group(1)), int(rm.group(2))
            if lo >= last and hi - lo < 40:
                for k in range(lo, hi + 1):
                    seen.setdefault(f"{cur_act}/art-{k}", "revoked" if rm.group(3).lower() == "revogad" else "vetoed")
                last = hi
            continue
        m = ARTNUM.match(text)
        if not m:
            continue
        n = int(m.group(1).replace(".", ""))
        # articles run in order; a heading out of sequence is an article another act's text quotes
        # ponytail: a gap over 12 articles is read as quotation; an act that really skips 12 numbers would lose some
        if n < last or n > last + 12:
            continue
        last = n
        num = m.group(1).replace(".", "") + (m.group(2) or "").replace(" ", "")
        rest = text[m.end():].lstrip(" .-–")
        if re.match(r"\(?\s*revogad", rest, re.I):
            st = "revoked"
        elif re.match(r"\(?\s*vetad", rest, re.I):
            st = "vetoed"
        elif struck:
            st = "revoked"
        else:
            st = "present"
        key = f"{cur_act}/art-{num}"
        # any unstruck, unrevoked version wins
        if seen.get(key) != "present":
            seen[key] = st if seen.get(key) is None or st == "present" else seen[key]
    return seen


def main(d, out):
    inv = {}
    for f in sorted(Path(d).glob("*.htm")):
        inv.update(inventory(f, f.stem))
    json.dump(inv, open(out, "w"), indent=0, sort_keys=True)
    from collections import Counter
    print(Counter((k.split("/")[0], v) for k, v in inv.items()))


if __name__ == "__main__":
    main(*sys.argv[1:3])
