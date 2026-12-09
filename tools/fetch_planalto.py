"""Fetch the compiled Planalto page of each act, through the Internet Archive, and keep its text.

    python3 -I tools/fetch_planalto.py data/act_urls.json <out dir>

planalto.gov.br refuses connections from outside Brazil, so each page is read from its latest full Internet Archive
snapshot (block pages are a few kilobytes; a law page is larger). Only the text is kept, gzipped, with struck-through
passages (revoked wording) wrapped in [~ ~]. data/planalto_index.json records the snapshot of every page.
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (research; statute cross-reference check)"}


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.out = []
    def handle_starttag(self, t, a):
        if t in ("strike", "s", "del"): self.out.append("[~")
        if t in ("p", "br", "div", "tr", "li", "h1", "h2", "h3"): self.out.append("\n")
    def handle_endtag(self, t):
        if t in ("strike", "s", "del"): self.out.append("~]")
    def handle_data(self, d): self.out.append(d.replace("\r", " ").replace("\n", " "))


def get(url, timeout=60, final=None):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                if final is not None:
                    final.append(r.geturl())
                return r.read()
        except Exception as e:
            if "404" in str(e) or k == 4:
                raise
            time.sleep(90 * (k + 1))      # the archive refuses bursts: back off


def snapshot(url):
    q = urllib.parse.quote(re.sub(r"^https?://(www\.)?", "", url), safe="/:._-~")
    cdx = f"https://web.archive.org/cdx/search/cdx?url={q}&filter=statuscode:200&fl=timestamp,length&from=2024"
    rows = [l.split() for l in get(cdx).decode().splitlines() if l.strip()]
    rows = [r for r in rows if len(r) == 2 and r[1].isdigit() and int(r[1]) > 6000]
    return rows[-1][0] if rows else None


def to_text(raw):
    enc = "utf-8" if re.search(rb"charset=[\"']?utf-8", raw[:4000], re.I) else "cp1252"
    p = Text(); p.feed(raw.decode(enc, "replace"))
    t = re.sub(r"[ \t\xa0]+", " ", "".join(p.out))
    return re.sub(r"\n\s*\n+", "\n", t)


def one(item):
    act, cands = item
    idx = {}
    for _ in [0]:
        cands = [cands] if isinstance(cands, str) else cands
        cands = [c for c in cands if "planalto.gov.br" in c]
        if not cands:
            continue
        try:
            ts = url = raw = None
            seen = set()
            for c in cands:
                if c.lower() in seen:
                    continue            # the archive matches paths case-insensitively
                seen.add(c.lower())
                try:
                    fin = []
                    body = get(f"https://web.archive.org/web/2026id_/{c}", final=fin)   # the nearest capture
                except Exception as e:
                    if "404" in str(e):
                        continue
                    raise
                if len(body) > 6000 and b"Art" in body:
                    m = re.search(r"/web/(\d{14})", fin[-1] if fin else "")
                    ts, url, raw = (m.group(1) if m else "nearest-2026"), c, body
                    break
                ts = snapshot(c)    # a block page: look for an older full capture
                if ts:
                    url = c; break
            if not ts:
                idx[act] = {"url": cands[0], "snapshot": None, "tried": len(seen)}; continue
            raw = raw or get(f"https://web.archive.org/web/{ts}id_/{url}")
            text = to_text(raw)
            if len(text) < 2000 or "Art" not in text:
                idx[act] = {"url": url, "snapshot": ts, "error": "not a law page"}; continue
            with gzip.open(out / f"{act}.txt.gz", "wt", encoding="utf-8") as fh:
                fh.write(text)
            idx[act] = {"url": url, "snapshot": ts}
        except Exception as e:
            idx[act] = {"url": url, "error": str(e)[:120]}
    time.sleep(4)                         # stay under the archive's rate limit
    return idx


def main(urls_file, out_dir):
    global out
    from concurrent.futures import ThreadPoolExecutor
    urls = json.load(open(urls_file)); out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    idx_path = Path("data/planalto_index.json")
    idx = json.load(open(idx_path)) if idx_path.exists() else {}
    todo = [(a, c) for a, c in urls.items()
            if not (out / f"{a}.txt.gz").exists() and not (a in idx and ("tried" in idx[a] or "error" in idx[a]))]
    with ThreadPoolExecutor(1) as ex:
        for k, res in enumerate(ex.map(one, todo)):
            idx.update(res)
            if k % 10 == 0:
                json.dump(idx, open(idx_path, "w"), indent=0, sort_keys=True)
    json.dump(idx, open(idx_path, "w"), indent=0, sort_keys=True)
    print(sum(1 for v in idx.values() if v.get("snapshot") and "error" not in v), "pages")


if __name__ == "__main__":
    main(*sys.argv[1:3])
