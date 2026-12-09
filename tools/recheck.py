"""Second, independent check of a cited provision on the Planalto text: plain search, no tree parsing.

    from recheck import present_on_planalto
    present_on_planalto(target)  -> True (found in force), False (not found in force), None (no page)

Every block that starts with the cited article's heading in the current (unstruck) text is searched for the cited
subdivision's marker ("§ 2º", "Parágrafo único", "II -", "b)"). Any hit means the provision may be in force, and the
finding is dropped. This errs towards dropping: a marker in a nested list can match a different level.
"""
import gzip, os, re
from pathlib import Path

DIR = Path(os.path.expanduser("~/lean-law-ref/planalto-text"))
_cache = {}


def current(act):
    key = act
    if key not in _cache:
        f = DIR / f"{'cf' if act in ('cf', 'adct') else act}.txt.gz"
        t = gzip.open(f, "rt", encoding="utf-8").read() if f.exists() else None
        if t is not None:
            t = re.sub(r"\[~.*?~\]", " ", t, flags=re.S)
            if act == "adct":
                t = t[t.rfind("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS"):]
            elif act == "cf":
                t = t[:t.rfind("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS")]
        _cache[key] = t
    return _cache[key]


def marker(step):
    k, d = step.split("-", 1)
    if k == "par":
        if d == "unico":
            return r"(?:^|\n)\s*Par[áa]grafo\s+[úu]nico"
        n, _, suf = d.partition("-")
        return r"(?:^|\n)\s*§\s*" + n + r"\s?[º°o]?" + (r"\s*-?\s*" + suf if suf else r"(?!\s*-\s*[A-Z])") + r"\b"
    if k == "inc":
        return r"(?:^|\n)\s*" + d.replace("-", r"\s*-\s*") + r"\s*[-–—]"
    if k == "ali":
        return r"(?:^|\n)\s*" + d + r"\)"
    if k == "item":
        return r"(?:^|\n)\s*" + d + r"[.)]\s"
    return None


def present_on_planalto(target):
    parts = target.split("/")
    act, art = parts[0], parts[1]
    t = current(act)
    if t is None:
        return None
    num = art[4:]
    n, _, suf = num.partition("-")
    head = r"\n\s*Art\.?\s*" + (f"{int(n):,}".replace(",", r"\.?") if n.isdigit() else n) + r"\s?[º°o]?" + \
        (r"\s*-\s*" + suf if suf else r"(?!\s*-\s*[A-Z])") + r"(?!\d)"
    blocks = []
    for m in re.finditer(head, t):
        nxt = re.search(r"\n\s*Art\.?\s*\d", t[m.end():])
        blocks.append(t[m.start():m.end() + (nxt.start() if nxt else 4000)])
    if not blocks:
        return False
    dead = re.compile(r"\((?:revogad|vetad|suprimid)", re.I)
    if len(parts) == 2:
        return any(not dead.search(b[:b.find("\n", 5) if b.find("\n", 5) > 0 else 300][:400]) or
                   re.search(r"\n\s*(?:§|Par[áa]grafo|[IVXLC]+\s*[-–—])", b) and not dead.search(b.split("\n", 2)[1] if b.count("\n") > 1 else b)
                   for b in blocks)
    # walk the path: each step's marker must appear, after the previous one, on a line that is not revoked
    for b in blocks:
        pos, ok = 0, True
        for step in parts[2:]:
            m = re.compile(marker(step)).search(b, pos)
            if not m:
                ok = False; break
            line_end = b.find("\n", m.end())
            line = b[m.start():line_end if line_end > 0 else len(b)]
            if dead.search(line):
                ok = False; break
            pos = m.end()
        if ok:
            return True
    return False
