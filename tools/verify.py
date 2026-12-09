"""Check every finding against the act's compiled page on planalto.gov.br (an independent official source).

    python3 -I tools/verify.py <planalto text dir>

For each finding, data/verification.json records:
  target   in-force | inactive | absent | no-page      the cited provision on the Planalto page
  citing   standing | amended | absent | no-page        the citing words in the provision's current Planalto text
  verified true when the Planalto page agrees with the finding on both counts
A reference finding is verified when the cited provision is absent or inactive on the Planalto page and the citing
words still stand there. A duplicate is verified when the Planalto page shows two provisions in force with that
designation under the same parent; unbalanced parentheses when the provision's Planalto words do not balance.
"""
import gzip, json, os, re, sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_br as pb  # noqa: E402

DIR = None
CACHE = {}
ART = re.compile(r"^\s*Art\.?\s*(\d{1,2}\.\d{3}|\d{1,4})\s*(?:[º°o])?\s*(-\s*[A-Z]{1,2})?(?![\d])\s*[.\-–]?\s*(.*)$")
INACT = re.compile(r"^\(?\s*(revogad|vetad|suprimid)", re.I)


def norm(s):
    return re.sub(r"\s+", " ", s.replace("“", '"').replace("”", '"')).strip()


def page(act):
    key = "cf" if act in ("cf", "adct") else act
    if key not in CACHE:
        f = Path(DIR) / f"{key}.txt.gz"
        CACHE[key] = gzip.open(f, "rt", encoding="utf-8").read() if f.exists() else None
    return CACHE[key]


def units(act):
    """Provisions in force on the Planalto page: id -> (status, words), struck text removed."""
    ck = ("units", act)
    if ck in CACHE:
        return CACHE[ck]
    t = page(act)
    if t is None:
        CACHE[ck] = None; return None
    t = re.sub(r"\[~.*?~\]", " ", t, flags=re.S)
    if act == "adct":
        t = t[t.rfind("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS"):]
    elif act == "cf":
        t = t[:t.rfind("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS")]
    out, last, aid, par, inc, ali, quoted = {}, 0, None, None, None, None, False
    for raw in t.splitlines():
        l = raw.strip()
        if not l:
            continue
        m = ART.match(l)
        if m:
            n = int(m.group(1).replace(".", ""))
            if not (last <= n <= last + 15) or l.startswith(("“", '"')):
                quoted = True if aid else quoted
                continue
            last, quoted = n, False
            aid = f"{act}/art-{n}{(m.group(2) or '').replace(' ', '')}"
            par, inc, ali = aid, None, None
            body = m.group(3)
            out[aid] = ("inactive" if INACT.match(body) else "in-force", body)
            if pb.QUOTE_INTRO.search(body) and body.rstrip().endswith(":"):
                quoted = True
            continue
        if not aid or quoted or l.startswith(("“", '"', "...")):
            if l.rstrip().endswith(("(NR)", '"', "”")):
                quoted = False
            continue
        if mm := re.match(r"§\s*(\d+)\s?[º°o]?\s*(?:-\s*|\s)?([A-Z])?\s*[.\-–]?\s+(.*)", l):
            pid, body = f"{aid}/par-{mm.group(1)}{'-' + mm.group(2) if mm.group(2) else ''}", mm.group(3)
            par, inc, ali = pid, None, None
        elif mm := re.match(r"Par[áa]grafo [úu]nico\.?\s*[-–]?\s*(.*)", l, re.I):
            pid, body = f"{aid}/par-unico", mm.group(1)
            par, inc, ali = pid, None, None
        elif mm := re.match(r"([IVXLC]+(?:\s*-\s*[A-Z])?)\s*[-–—]\s*(.*)", l):
            pid, body = f"{par}/inc-{mm.group(1).replace(' ', '')}", mm.group(2)
            inc, ali = pid, None
        elif mm := re.match(r"([a-z](?:-[A-Z])?)\)\s*(.*)", l):
            pid, body = f"{inc or par}/ali-{mm.group(1)}", mm.group(2)
            ali = pid
        elif (mm := re.match(r"(\d+)[.)]\s+(.*)", l)) and ali:
            pid, body = f"{ali}/item-{mm.group(1)}", mm.group(2)
        else:
            continue
        st = "inactive" if INACT.match(body) else "in-force"
        out[pid] = ("dup", body) if pid in out and out[pid][0] == "in-force" and st == "in-force" else (st, body)
        if pb.QUOTE_INTRO.search(body) and body.rstrip().endswith(":"):
            quoted = True
    CACHE[ck] = out
    return out


def target_status(target):
    act = target.split("/")[0]
    u = units(act)
    if u is None:
        return "no-page"
    if target in u:
        return "in-force" if u[target][0] in ("in-force", "dup") else "inactive"
    # an inactive ancestor makes everything under it inactive
    parts = target.split("/")
    for k in range(len(parts) - 1, 1, -1):
        anc = "/".join(parts[:k])
        if anc in u and u[anc][0] == "inactive":
            return "inactive"
    art = "/".join(parts[:2])
    if art not in u and not any(k.startswith(art + "/") for k in u):
        return "absent"
    return "absent"


BREAKER = re.compile(r"(Revogad[oa]|Vetad[oa]|Suprimid[oa]|Renumerad[oa]|Transformad[oa])[^()]{0,40}?pel[oa]\s+((?:Lei Complementar|Lei|Decreto-[Ll]ei|Emenda Constitucional|Medida Provisória|Decreto)\s+n[º°o.]\s*[\d.]+(?:-\d+)?(?:,\s+de\s+(?:\d{1,2}[./]\d{1,2}[./])?(?:\d{1,2}[º°o]?\s+de\s+[a-zç]+\s+de\s+)?\d{4})?)", re.I)


def target_detail(target):
    """Fault type and, when the Planalto note names it, the act that removed the cited provision."""
    act = target.split("/")[0]
    u = units(act) or {}
    parts = target.split("/")
    for k in range(len(parts), 1, -1):
        anc = "/".join(parts[:k])
        if anc in u and u[anc][0] == "inactive":
            body = u[anc][1]
            m = BREAKER.search(body)
            kind = "vetoed" if re.match(r"\(?\s*vetad", body, re.I) else "revoked"
            return kind, (m.group(2) if m else None)
    last = parts[-1]
    parent = "/".join(parts[:-1])
    if last == "par-unico" and f"{parent}/par-1" in u:
        return "renumbered", None          # the parágrafo único became § 1º
    if last == "par-1" and f"{parent}/par-unico" in u:
        return "unico-cited-as-1", None
    des = last.split("-", 1)[-1]
    if any(k.startswith(parent + "/") and k.rsplit("/", 1)[-1].split("-", 1)[-1] == des for k in u):
        return "wrong-level", None
    # the cited article still exists but not the subdivision, and the page has no trace of it
    return "absent", None


def citing_status(citing, phrase):
    act = citing.split("/")[0]
    u = units(act)
    if u is None:
        return "no-page"
    if citing not in u:
        return "absent"
    words = norm(pb.NOTE2.sub("", pb.NOTE.sub("", u[citing][1])))
    key = norm(phrase)[:40]
    return "standing" if key and key in words else "amended"


def main(d):
    global DIR
    DIR = d
    F = json.load(open("data/findings.json"))
    res = []
    for f in F:
        cls, citing, target = f["cls"], f["citing"], f["target"]
        phrase = f["detail"].split(" — ")[0]
        r = {"cls": cls, "citing": citing, "target": target}
        if cls in ("dangling-ref", "ref-to-inactive", "ref-not-in-repo", "ref-to-repealed-act"):
            r["target_status"] = target_status(target)
            r["citing_status"] = citing_status(citing, phrase)
            r["verified"] = r["target_status"] in ("absent", "inactive") and r["citing_status"] == "standing"
            if r["verified"]:
                r["kind"], r["broken_by"] = target_detail(target)
        elif cls == "duplicate-designation":
            u = units(citing.split("/")[0])
            r["verified"] = bool(u) and u.get(citing, ("",))[0] == "dup"
            r["target_status"] = "no-page" if u is None else ("dup" if r["verified"] else "single")
        elif cls == "unbalanced-parentheses":
            u = units(citing.split("/")[0])
            if u is None or citing not in u:
                r["verified"], r["target_status"] = False, "no-page" if u is None else "absent"
            else:
                words = pb.NOTE2.sub("", pb.NOTE.sub("", u[citing][1]))
                dd, low = 0, 0
                for ch in re.sub(r"“[^”]*”", "", words):
                    dd += (ch == "(") - (ch == ")"); low = min(low, dd)
                r["verified"] = dd != 0 or low < 0
                r["target_status"] = f"depth {dd}, low {low}"
        res.append(r)
    json.dump(res, open("data/verification.json", "w"), indent=0, ensure_ascii=False)
    from collections import Counter
    print(Counter((r["cls"], r.get("target_status") if r["cls"].startswith(("dangl", "ref")) else "", r["verified"]) for r in res).most_common(40))


if __name__ == "__main__":
    main(sys.argv[1])
