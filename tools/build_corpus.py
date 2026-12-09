"""Read the whole federal corpus of lexifina/brazil-law into data/corpus.tsv for the Lean checker.

    python3 -I tools/build_corpus.py <brazil-law checkout> [planalto_inventory.json]

Acts: the Constitution and ADCT, every code and statute (federal/codigos-e-estatutos), every complementary law,
ordinary law, decree-law and delegated law in the repository. Each act gets an id from its own number and year
(`lei-9430-1996`, `lc-214-2025`, `dl-5452-1943`), so a citation "da Lei nº 9.430, de 1996" in any act resolves to it.

Inventory: the repository keeps no file for a revoked article. The act's text as first published
(federal/textos-originais) lists every article it was enacted with, so an article that is cited, absent now and
present at enactment was removed later (revoked or renumbered); one absent from both was never enacted with that
number (or was inserted and removed later: triage decides). The compiled Planalto pages, where fetched, refine this.

Output lines (tab-separated, tabs and newlines in text replaced by spaces):
  M  release
  T  act  folder  title
  P  id  kind  parent  num  status  file  line  text
  R  citing  target  alts(|)  phrase
  A  article-id  status            (original / vetoed / revoked / present)
"""
import json, os, re, subprocess, sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_br as pb  # noqa: E402

ROOT = None
REG = {}       # (kind, num) -> [(year, act)]
OLD = {"ctn": "lei-5172-1966", "lc214": "lc-214-2025", "lc87": "lc-87-1996", "lc116": "lc-116-2003",
       "lc123": "lc-123-2006", "l7713": "lei-7713-1988", "l9249": "lei-9249-1995", "l9250": "lei-9250-1995",
       "l9430": "lei-9430-1996", "l10637": "lei-10637-2002", "l10833": "lei-10833-2003", "l7689": "lei-7689-1988",
       "l9393": "lei-9393-1996", "cf": "cf", "adct": "adct"}
TYPE_DIR = {"lei": "lei", "lc": "lei-complementar", "dl": "decreto-lei", "ld": "lei-delegada"}


def resolve(kind, num, year, citing_year):
    cands = REG.get((kind, num), [])
    if year:
        cands = [c for c in cands if c[0] == year]
    else:
        # an unnumbered-year citation means the act of that number in force when the citing act was written
        cands = [c for c in cands if c[0] <= citing_year] or cands
        cands = sorted(cands)[-1:]
    return cands[0][1] if len(cands) == 1 else None


def discover(root):
    acts = [("cf", "constituicao", "Constituição Federal"), ("adct", "constituicao", "ADCT")]
    for d in sorted((root / "federal/codigos-e-estatutos").iterdir()):
        title = (d / "README.md").read_text(encoding="utf-8").splitlines()[0] if (d / "README.md").exists() else ""
        m = re.search(r"\((Lei Complementar|Lei Delegada|Decreto-[Ll]ei|Lei) n[º°o]\s*([\d.]+)[^)]*?(\d{4})\)\s*$", title)
        if m:
            acts.append((f"{pb.KINDS[m.group(1).lower()]}-{m.group(2).replace('.', '')}-{m.group(3)}", str(d.relative_to(root)), title[2:]))
    seen = {a for a, _, _ in acts}
    pats = [("federal/leis", r"lei-(\d+)-de-(\d{4})$", "lei"), ("federal/leis-complementares", r"lei-complementar-(\d+)-de-(\d{4})$", "lc"),
            ("federal/decretos-leis", r"decreto-lei-(\d+)-de-(\d{4})$", "dl"), ("federal/leis-delegadas", r"lei-delegada-(\d+)-de-(\d{4})$", "ld")]
    for base, pat, kind in pats:
        for dirpath, dirnames, filenames in os.walk(root / base):
            m = re.search(pat, dirpath)
            if m:
                aid = f"{kind}-{m.group(1)}-{m.group(2)}"
                if aid not in seen:
                    seen.add(aid)
                    acts.append((aid, str(Path(dirpath).relative_to(root)), ""))
                dirnames[:] = []
    return acts


def original_inventory(aid):
    m = re.match(r"(lei|lc|dl|ld)-(\d+)-(\d{4})$", aid)
    if not m:
        return {}
    kind, num, year = m.groups()
    f = ROOT / "federal/textos-originais" / TYPE_DIR[kind] / year / f"{TYPE_DIR[kind]}-{num}-de-{year}.md"
    if not f.exists():
        return {}
    out, last = {}, 0
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        mm = re.match(r"\s*Art\.?\s*(\d{1,2}\.\d{3}|\d{1,4})\s*(?:[º°o])?\s*(-\s*[A-Z]{1,2})?\b[.\s-]*(.{0,20})", line)
        if not mm:
            continue
        n = int(mm.group(1).replace(".", ""))
        if n < last or n > last + 12:        # quoted articles of another act
            continue
        last = n
        art = f"{aid}/art-{n}{(mm.group(2) or '').replace(' ', '')}"
        out[art] = "vetoed" if re.match(r"\(?\s*vetad", mm.group(3), re.I) else "original"
    return out


def YEAR(aid):
    m = re.search(r"-(\d{4})$", aid)
    return int(m.group(1)) if m else 1988


def clean(s):
    return re.sub(r"[\t\r\n]+", " ", s)


def process(item):
    aid, folder, title = item
    d = ROOT / folder
    provs = []
    for f in sorted(d.glob("*.md")):
        if f.name in ("README.md", "preambulo.md", "titulos.md"):
            continue
        if folder == "constituicao" and (aid == "adct") != f.name.startswith("adct-"):
            continue
        try:
            for p in pb.parse_article(aid, f):
                p["file"] = str(f.relative_to(ROOT)); provs.append(p)
        except Exception:
            continue
    inv = original_inventory(aid)
    orig_max = max([int(re.match(r"\d+", x.split("/art-")[1]).group()) for x in inv] or [0])
    if orig_max and folder.startswith(("federal/leis/", "federal/decretos-leis/")):
        # files for articles past the act's last enacted article, without a letter suffix, are another act's text
        # that the amending act quotes (a known repository artifact): not this act's provisions
        def keep(p):
            m = re.match(r"(\d+)(-[A-Z]+)?$", p["id"].split("/")[1][4:])
            return not (m and not m.group(2) and int(m.group(1)) > orig_max)
        provs = [p for p in provs if keep(p)]
    by, pars = {}, {}
    for p in provs:
        by.setdefault(p["id"], p)
        if p["kind"] == "par":
            pars.setdefault(p["parent"], []).append(p["id"])
        if p["kind"] in ("par", "inc"):
            pars.setdefault("/".join(p["id"].split("/")[:2]) + "#all", []).append(p["id"])
    for p in provs:
        p["status"] = "inactive" if pb.INACTIVE.match(p["text"]) else "in-force"
    nums = [int(re.match(r"\d+", x.split("/art-")[1]).group()) for x in [p["id"] for p in provs if p["kind"] == "art"]]
    max_art = orig_max or (max(nums) if nums else 0)
    lines = [f"T\t{aid}\t{folder}\t{clean(title)}\t{sum(1 for p in provs if p['kind'] == 'art')}"]
    for p in provs:
        lines.append("\t".join(["P", p["id"], p["kind"], p["parent"] or "", p["num"], p["status"], p["file"], str(p["line"]), clean(p["text"])]))
    for p in provs:
        if p["status"] != "in-force":
            continue
        revoking = any(pb.REVOKING.search(by[x]["text"]) for x in pb.ancestors_or_self(by, p["id"])) or \
            (pb.QUOTE_INTRO.search(p["text"]) and p["text"].rstrip().endswith(":"))
        if revoking:
            continue
        try:
            rs = pb.refs_of(p, aid, by, pars, max_art) if YEAR(aid) >= 1934 else []
        except Exception:
            continue
        for r in rs:
            lines.append("\t".join(["R", p["id"], r["target"], "|".join(r["alts"]), clean(r["phrase"])]))
    for a, st in inv.items():
        lines.append(f"A\t{a}\t{st}")
    return lines


def init(root, reg):
    global ROOT, REG
    ROOT, REG = root, reg
    pb.RESOLVE = resolve


def main(root, planalto=None):
    root = Path(root)
    acts = discover(root)
    reg = {}
    for aid, _, _ in acts:
        m = re.match(r"(lei|lc|dl|ld)-(\d+)-(\d{4})$", aid)
        if m:
            reg.setdefault((m.group(1), m.group(2)), []).append((int(m.group(3)), aid))
    init(root, reg)
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    out = Path("data/corpus.tsv")
    n = {"P": 0, "R": 0, "A": 0, "T": 0}
    with out.open("w", encoding="utf-8") as fh, Pool(min(8, os.cpu_count() or 4), initializer=init, initargs=(root, reg)) as pool:
        fh.write(f"M\tlexifina/brazil-law@{commit}\n")
        for lines in pool.imap_unordered(process, acts, chunksize=16):
            for l in lines:
                n[l[0]] += 1
                fh.write(l + "\n")
        if planalto:
            for k, v in json.load(open(planalto)).items():
                act, art = k.split("/", 1)
                fh.write(f"A\t{OLD.get(act, act)}/{art}\t{v}\n"); n["A"] += 1
    print(f"{len(acts)} acts, {n['P']} provisions, {n['R']} references, {n['A']} inventory entries -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
