"""Read Brazilian federal acts (one markdown file per article, lexifina/brazil-law) into the JSON the Lean checker loads.

    python3 -I tools/parse_br.py <brazil-law checkout> <out.json>

Brazilian analogue of Lexifina's parse_uslm.py for Title 26. The source has no XML and no hyperlinks, so every
reference is read from the words: "alínea "b" do inciso I do § 2º deste artigo", "art. 195, I, "b", e IV, da
Constituição Federal", "arts. 21, 26 e 65". Only readings that are unambiguous are kept; a reference this parser
cannot place (anaphora, an act outside the corpus, a bare number after a §§ list) is dropped, never guessed.
Nothing here judges whether a reference is right; the Lean checker does that.
"""
import json, re, subprocess, sys
from pathlib import Path

# corpus: act id -> folder (relative to the checkout); numbers map citations ("Lei nº 9.430") to act ids
ACTS = {
    "cf": "constituicao", "adct": "constituicao",
    "ctn": "federal/codigos-e-estatutos/codigo-tributario-nacional",
    "lc214": "federal/leis-complementares/lei-complementar-214-de-2025",
    "lc87": "federal/codigos-e-estatutos/lei-kandir",
    "lc116": "federal/codigos-e-estatutos/lei-do-iss",
    "lc123": "federal/codigos-e-estatutos/estatuto-da-microempresa",
    "l7713": "federal/leis/1988/lei-7713-de-1988",
    "l9249": "federal/leis/1995/lei-9249-de-1995",
    "l9250": "federal/leis/1995/lei-9250-de-1995",
    "l9430": "federal/leis/1996/lei-9430-de-1996",
    "l10637": "federal/leis/2002/lei-10637-de-2002",
    "l10833": "federal/leis/2003/lei-10833-de-2003",
    "l7689": "federal/codigos-e-estatutos/lei-da-csll",
    "l9393": "federal/codigos-e-estatutos/lei-do-imposto-territorial-rural",
}
NUMBERS = {("lei", "5172"): "ctn", ("lc", "214"): "lc214", ("lc", "87"): "lc87", ("lc", "116"): "lc116",
           ("lc", "123"): "lc123", ("lei", "7713"): "l7713", ("lei", "9249"): "l9249", ("lei", "9250"): "l9250",
           ("lei", "9430"): "l9430", ("lei", "10637"): "l10637", ("lei", "10833"): "l10833",
           ("lei", "7689"): "l7689", ("lei", "9393"): "l9393"}
OWN_ACT_WORD = {"cf": "Constituição", "adct": "Ato", "ctn": "Lei|Código"}

ORD = r"(?:\s?[º°o])?"
ARTNUM = r"(\d{1,2}(?:\.\d{3})|\d{1,4})" + ORD + r"(-[A-Z]{1,2})?"
ROMAN = r"[IVXLC]+(?:-[A-Z])?"
INACTIVE = re.compile(r"^\(?\s*(revogad[oa]s?|vetad[oa]s?|suprimid[oa]s?)\b", re.I)
QUOTE_INTRO = re.compile(r"(nestes termos|passa(m)? a vigorar|fica(m)? acrescid|acrescid[oa]s? d[oa]s? seguintes?|seguintes? redaç|seguintes alterações|com a redação|assim redigid|passa(m)? a ter a seguinte|fica(m)? redigid)", re.I)
LEVELS = ["item", "ali", "inc", "par", "art"]          # innermost first; "caput" lives at the "par" rank


def norm_art(n, suf):
    return n.replace(".", "") + (suf or "")


def parse_article(act, path):
    lines = [l.strip() for l in path.read_text(encoding="utf-8").splitlines()]
    lines = [l for l in lines if l]
    # codes put a heading ("Homicídio simples") before the article
    while lines and not re.match(r"Art\.?\s*\d", lines[0]) and len(lines) > 1 and not re.match(r"Art\.?\s*\d", lines[0][:6]):
        if any(re.match(r"Art\.?\s*\d", l) for l in lines[:4]):
            lines = lines[1:]
        else:
            break
    m = re.match(r"Art\.?\s*" + ARTNUM + r"\s*[.\-–]?\s*(.*)", lines[0]) if lines else None
    if not m:
        return []
    art = norm_art(m.group(1), m.group(2))
    aid = f"{act}/art-{art}"
    provs = [dict(id=aid, kind="art", parent=None, num=art, text=m.group(3), line=1)]
    par, inc, ali = aid, None, None
    quoted = bool(QUOTE_INTRO.search(m.group(3)) and m.group(3).rstrip().endswith(":"))
    for i, l in enumerate(lines[1:], 2):
        if quoted or l.startswith(("Art.", "Art ", "...", "“", '"')):
            quoted = True            # text another act quotes (an amendment): not this article's provisions
            continue
        if mm := re.match(r"§\s*(\d+)" + ORD + r"\s([A-Z])\.\s+(.*)", l):
            # "§ 1º A. A alíquota efetiva" (LC 123 art. 18, as the Planalto prints it): § 1º-A
            num, kind, parent, text = f"{mm.group(1)}-{mm.group(2)}", "par", aid, mm.group(3)
        elif mm := re.match(r"§\s*(\d+)" + ORD + r"(-[A-Z])?\s*\.?\s*[-–]?\s*(.*)", l):
            num, kind, parent, text = mm.group(1) + (mm.group(2) or ""), "par", aid, mm.group(3)
        elif mm := re.match(r"Par[áa]grafo [úu]nico\.?\s*[-–]?\s*(.*)", l, re.I):
            num, kind, parent, text = "unico", "par", aid, mm.group(1)
        elif mm := re.match(r"(" + ROMAN + r")\s*[-–—]\s*(.*)", l):
            num, kind, parent, text = mm.group(1), "inc", par, mm.group(2)
        elif mm := re.match(r"([a-z](?:-[A-Z])?)\)\s*(.*)", l):
            # alíneas sit under an inciso, or (older laws) straight under a § or the caput
            num, kind, parent, text = mm.group(1), "ali", inc or par, mm.group(2)
        elif mm := re.match(r"(\d+)[.)]\s+(.*)", l):
            if not ali:
                continue
            num, kind, parent, text = mm.group(1), "item", ali, mm.group(2)
        else:
            continue                 # headings for the next article (CAPÍTULO, Seção), tables
        pid = f"{parent}/{kind}-{num}"
        provs.append(dict(id=pid, kind=kind, parent=parent, num=num, text=text, line=i))
        if kind == "par":
            par, inc, ali = pid, None, None
        elif kind == "inc":
            inc, ali = pid, None
        elif kind == "ali":
            ali = pid
        if QUOTE_INTRO.search(text) and text.rstrip().endswith(":"):
            quoted = True
    return provs


# ---- references in words -------------------------------------------------------------------------------------
Q = r"[\"“”]?"
LIST_SEP = r"(?:\s*,\s*|\s+e\s+|\s+ou\s+|\s+a\s+)"
PARD = r"\d+" + ORD + r"(?:-[A-Z]{1,2})?"
LETTER = r"([a-z])" + Q + r"(?![a-zà-ú])"
TOKENS = [
    ("item", re.compile(r"itens?\s+(\d+)((?:" + LIST_SEP + r"\d+)*)")),
    ("ali", re.compile(r"al[íi]neas?\s+" + Q + LETTER + r"((?:" + LIST_SEP + Q + r"[a-z]" + Q + r"(?![a-zà-ú]))*)")),
    ("inc", re.compile(r"incisos?\s+(" + ROMAN + r")\b((?:" + LIST_SEP + ROMAN + r"\b)*)")),
    ("par", re.compile(r"§§?\s*(" + PARD + r")((?:" + LIST_SEP + PARD + r"(?![\d.]))*)")),
    ("unico", re.compile(r"par[áa]grafo [úu]nico", re.I)),
    ("caput", re.compile(r"caput\b")),
    ("art", re.compile(r"(?:[Aa]rts?\.|[Aa]rtigos?)\s*" + ARTNUM)),
]
ANCHOR = re.compile(r"\b(?:itens?|al[íi]neas?|incisos?|[Aa]rtigos?|caput)\b|\b[Aa]rts?\.|§|[Pp]ar[áa]grafo [úu]nico")
JOIN = re.compile(r"\s*,?\s+(?:do|da|no|na)\s+")
# after "art. N": ", § 2º", ", parágrafo único", ", I", ", inciso XVI", ', "b"', ', alínea "c"', " e § 4º"
COMPACT = re.compile(r"(?:\s*,\s*(?:(?:e|ou)\s+)?|\s+(?:e|ou)\s+)(?:(§\s*(" + PARD + r"))|(par[áa]grafo [úu]nico)|(caput)|(?:incisos?\s+)?("
                     + ROMAN + r")(?=[\s,;.)])|al[íi]neas?\s+" + Q + LETTER + r"|[\"“]([a-z])[\"”]|(?!(?:e|a|o)\b)([a-z])(?=[,;.)]))")
RANGE = re.compile(r"\s+a\s+(?:(" + ROMAN + r")(?=[\s,;.)])|§?\s*(" + PARD + r")(?![\d.]))")
NOTE = re.compile(r"\((?:Reda[çc][ãa]o dada|Inclu[íi]d|Acrescid|Acrescentad|Renumerad|Numerad|Par[áa]grafo [úu]nico renumerad|Vide|"
                  r"Revogad|Regulamento|Produ[çc][ãa]o de efeito|Promulga[çc]|Vig[êe]ncia|Transformad|Suprimid|Vetad|Mantid|Convers)"
                  r"[^()]*(?:\([^()]*\)[^()]*)*\)", re.I)
NOTE2 = re.compile(r"\((?=[^()]*(?:\bpel[oa]\s+(?:Lei|Medida|Emenda|Decreto|LC|Resolu)|\bn[º°o.]\s*[\d.]+,?\s+de\s+\d))(?=[^()]*(?:reda[çc]|inclu[íi]d|acrescid|renumerad|numerad|transformad|revogad|primitiv|vide|vig[êe]ncia|suprimid|vetad|alterad))[^()]*(?:\([^()]*\)[^()]*)*\)", re.I)
EXTERNAL_AHEAD = re.compile(r"\bd[ao]s?\s+(?:vigente\s+)?(?:Constitui[çc][ãa]o|ADCT|Ato das|Lei\b|Decreto|Medida Provis|C[óo]digo|Emenda|Resolu|Conv[êe]nio|Consolida|Estatuto|Regulamento|Regimento)", re.I)
OTHER_ACT_BEFORE = re.compile(r"(?<!dest[ea] )(?<!nest[ea] )(?:\bLei\s+(?:Complementar\s+)?n[º°o.]|\bDecreto|Medida Provis|C[óo]digo|Consolida[çc][ãa]o|\bEstatuto|\bRegulamento|Constitui[çc][ãa]o)", re.I)
DISTRIBUTIVE = re.compile(r"\b(?:ambos|ambas|todos|todas)\s+d[oa]s?\b")


def split_list(first, rest):
    items = [first]
    for d in re.findall(r"(?:\s*,\s*|\s+e\s+|\s+ou\s+|\s+a\s+)[\"“”]?(" + PARD + r"|[IVXLC]+(?:-[A-Z])?|[a-z])", rest):
        items.append(d)
    return [re.sub(r"\s?[º°o](?=-|$)", "", x) for x in items]


# act resolution: set by build_corpus.py for the whole corpus; the default covers the tax core
RESOLVE = None          # function (kind, number, year_or_None, citing_year) -> act id or None
NAMED = [               # (pattern after "do"/"da", act id before 2003-ish, act id after, switch year)
    (r"C[óo]digo Tribut[áa]rio Nacional", "lei-5172-1966", "lei-5172-1966", 0),
    (r"C[óo]digo Civil", "lei-3071-1916", "lei-10406-2002", 2003),
    (r"C[óo]digo de Processo Civil", "lei-5869-1973", "lei-13105-2015", 2016),
    (r"C[óo]digo Penal(?! Militar)", "dl-2848-1940", "dl-2848-1940", 0),
    (r"C[óo]digo de Processo Penal(?! Militar)", "dl-3689-1941", "dl-3689-1941", 0),
    (r"Consolida[çc][ãa]o das Leis do Trabalho|CLT\b", "dl-5452-1943", "dl-5452-1943", 0),
    (r"C[óo]digo de Defesa do Consumidor", "lei-8078-1990", "lei-8078-1990", 0),
    (r"C[óo]digo de Tr[âa]nsito Brasileiro", "lei-9503-1997", "lei-9503-1997", 0),
    (r"C[óo]digo Eleitoral", "lei-4737-1965", "lei-4737-1965", 0),
    (r"Estatuto da Crian[çc]a e do Adolescente", "lei-8069-1990", "lei-8069-1990", 0),
    (r"C[óo]digo Florestal", "lei-12651-2012", "lei-12651-2012", 0),
]
KINDS = {"lei": "lei", "lei complementar": "lc", "decreto-lei": "dl", "lei delegada": "ld"}


def scope_after(text, pos, citing_year=2026):
    """What the words after a chain say about where it points."""
    t = text[pos:pos + 160]
    t = t[re.match(r"\s*,?\s*", t).end():]
    if re.match(r"d[ao]s?\s+(?:artigo|art\.|par[áa]grafo|inciso|al[íi]nea)\s+(?:anterior|seguinte|precedente|imediatamente)", t): return ("anaphora", None)
    if re.match(r"(?:dest[ea]|nest[ea])\s+artigo", t): return ("this-art", None)
    if re.match(r"(?:dest[ea]|nest[ea])\s+par[áa]grafo", t): return ("this-par", None)
    if re.match(r"(?:dest[ea]|nest[ea])\s+inciso", t): return ("this-inc", None)
    if re.match(r"(?:dest[ea]|nest[ea])\s+(?:Lei|Código|Constituição|Ato|Emenda|Estatuto|Consolidação|Decreto)", t): return ("this-act", None)
    if re.match(r"d[ao]s?\s+(?:letra|n[º°o]\b|número|item|alínea|inciso|§|parágrafo)", t): return ("anaphora", None)
    if re.match(r"d[ao]s?\s+(?:Constituição|Carta)[^,;.]{0,12}\bde\s+1\d{3}", t): return ("external", None)
    if re.match(r"d[ao]s?\s+(?:Constituição|Carta)", t) and citing_year < 1988: return ("external", None)
    if re.match(r"d[ao]s?\s+(?:Constituição|Carta)", t): return ("act", "cf")
    if re.match(r"do\s+(?:Ato das Disposições Constitucionais Transitórias|ADCT)", t): return ("act", "adct")
    for pat, before, after, switch in NAMED:
        if re.match(r"d[ao]\s+(?:" + pat + ")", t):
            return ("act", after if citing_year >= switch else before)
    if mm := re.match(r"d[ao]\s+(Lei Complementar|Lei Delegada|Decreto-[Ll]ei|Lei)\s+n[º°o.]*\s*([\d.]+\d)"
                      r"(?:,?\s+de\s+(?:\d{1,2}[º°o]?\s+de\s+[a-zç]+\s+de\s+|\d{1,2}[./]\d{1,2}[./])?(\d{4}))?", t):
        kind = KINDS[mm.group(1).lower()]
        num = mm.group(2).replace(".", "")
        year = int(mm.group(3)) if mm.group(3) else None
        if RESOLVE:
            a = RESOLVE(kind, num, year, citing_year)
        else:
            a = NUMBERS.get(("lc" if kind == "lc" else "lei", num))
        return ("act", a) if a else ("external", None)
    if re.match(r"d[ao]s?\s+(?:referid|mencionad|citad|mesm|aludid|anterior|seguinte|respectiv)", t): return ("anaphora", None)
    if re.match(r"(?:d[ao]quel[ea]s?|dess[ea]s?|nesse|naquel[ea]|d[eao]\s+seus?|d[eao]\s+suas?|n[oa]\s+seus?)\b", t): return ("anaphora", None)
    if re.match(r"d[ao]s?\s+(?:[A-ZÁÉÍÓÚ]|art|Lei|Decreto)", t): return ("external", None)
    return ("none", None)


def nd(x):
    return re.sub(r"\s?[º°o](?=-|$)", "", x)


def parse_chain(text, pos):
    """Parse a reference beginning at `pos`. Returns (end, levels, compact) or None.
    levels: (level, [designations]) innermost first; compact: (article, path) pairs read after an article."""
    levels, i, before_join = [], pos, pos
    while True:
        for lvl, rx in TOKENS:
            m = rx.match(text, i)
            if m:
                break
        else:
            return None if not levels else (before_join, levels, [])
        if lvl == "unico":
            levels.append(("par", ["unico"]))
        elif lvl == "caput":
            levels.append(("caput", [None]))
        elif lvl == "art":
            art = norm_art(m.group(1), m.group(2))
            levels.append(("art", [art]))
            j, compact = m.end(), []
            arts, sub = [art], []
            plural = text[m.start():m.start() + 4] in ("arts", "Arts") or text[m.start():].lower().startswith("artigos")
            while True:
                # in a list of articles a bare number is the next article (a list of §§ would say "§§")
                if plural and (mm := re.match(r"(?:\s*[,;]\s*(?:e\s+)?|\s+e\s+|\s+ou\s+|\s+a\s+)" + ARTNUM + r"(?![\d.])", text[j:])):
                    arts.append(norm_art(mm.group(1), mm.group(2))); sub = []; j += mm.end(); continue
                mm = COMPACT.match(text, j)
                if not mm:
                    break
                if re.search(r"(?:incisos?|al[íi]neas?)\s", mm.group(0)) and re.match(
                        r"(?:\s*(?:,|e|ou|a)\s*[\"“]?(?:[IVXLC]+|[a-z])\b[\"”]?)*\s+d[oa]\s+(?:§|caput|inc|art|par|al)", text[mm.end():]):
                    break
                g = mm.groups()
                if g[0]: sub = [("par", nd(g[1]))]
                elif g[2]: sub = [("par", "unico")]
                elif g[3]: sub = []
                elif g[4]: sub = [x for x in sub if x[0] == "par"] + [("inc", g[4])]
                else:
                    letter = g[5] or g[6] or g[7]
                    if not sub or sub[-1][0] not in ("inc", "ali"): break
                    sub = [x for x in sub if x[0] != "ali"] + [("ali", letter)]
                compact.append((arts[-1], list(sub)))
                j = mm.end()
                if rm := RANGE.match(text, j):   # a range: the far endpoint too
                    endd = rm.group(1) or nd(rm.group(2))
                    if sub:
                        compact.append((arts[-1], sub[:-1] + [(sub[-1][0], endd)]))
                    j = rm.end()
            if compact:
                levels[-1] = ("art", arts[:1])
                compact += [(a, []) for a in arts[1:]]
            elif len(arts) > 1:
                levels[-1] = ("art", arts)
            if re.match(r"\s*[,;]?\s*(?:e\s+|ou\s+)?(?:§§|\d)", text[j:]):
                # the list goes on in a form this parser cannot place ("§§ 9º, 12 e 17, e 198"): drop the rest
                k = CLAUSE_END.search(text, j)
                j = k.start() if k else len(text)
            return (j, levels, compact)
        else:
            levels.append((lvl, split_list(m.group(1), m.group(2) or "")))
        i = before_join = m.end()
        jm = JOIN.match(text, i)
        if jm and ANCHOR.match(text, jm.end()):
            i = jm.end()
            continue
        return (i, levels, [])


RANK = {"item": 0, "ali": 1, "inc": 2, "par": 3, "caput": 3, "art": 4}


def ancestor(prov_by_id, pid, kind):
    while pid:
        p = prov_by_id.get(pid)
        if not p: return None
        if p["kind"] == kind: return pid
        pid = p["parent"]
    return None


CLAUSE_END = re.compile(r"[;:]|(?<![Aa]rt)(?<![Aa]rts)(?<!n)(?<!\bp)\.(?=\s|$)")


def clause_bounds(text, a, b):
    """The sentence segment around [a, b): from the last ; : or full stop before a, to the next one after b
    ("art." and "nº." are not full stops)."""
    lo = max([m.end() for m in CLAUSE_END.finditer(text, 0, a)] or [0])
    m = CLAUSE_END.search(text, b)
    return text[lo:a], text[b:m.start() if m else len(text)]


def refs_of(prov, act, by_id, pars_of=None, max_art=0):
    """Word references in one provision's own text, resolved to identifiers (each with alternative readings)."""
    ym = re.search(r"-(\d{4})$", act)
    citing_year = int(ym.group(1)) if ym else (1988 if act in ("cf", "adct") else 2026)
    text, out, i = NOTE2.sub("", NOTE.sub("", prov["text"])), [], 0
    art_id = ancestor(by_id, prov["id"], "art")
    for a in ANCHOR.finditer(text):
        if a.start() < i:
            continue
        before = text[max(0, a.start() - 60):a.start()]
        # "Lei nº 9.430, de 1996, art. 74": the article belongs to the act named just before
        if re.search(r"(?:Lei|Decreto|Provisória|Complementar|Código|Constituição|ADCT)[^;:]{0,45},\s*$", before) or \
           re.search(r"(?:\bseus?|\bsuas?|\bdaquel[ea]s?|\bdess[ea]s?|\bdo mesmo|\bexceto\s+os?|\bressalvados?\s+os?|\b(?:no|na)\s+d[oa]|\breferid[oa]s?)\s*$", before):
            r = parse_chain(text, a.start())
            i = r[0] if r else a.end()
            continue
        r = parse_chain(text, a.start())
        if not r:
            continue
        end, levels, compact = r
        i = end
        ranks = [RANK[l] for l, _ in levels]
        if ranks != sorted(ranks) or len(set(ranks)) != len(ranks):
            continue                                   # not a single descending path: leave it
        if sum(1 for _, ds in levels if len(ds) > 1) > 1:
            continue
        kinds = [l for l, _ in levels]
        if any(x == "ali" and y == "caput" or x == "item" and y != "ali" for x, y in zip(kinds, kinds[1:])):
            continue                                   # "alíneas "a" e "b", do caput": a list this parser misread
        scope, tgt_act = scope_after(text, end, citing_year)
        if scope in ("anaphora", "external"):
            continue
        head, tail = clause_bounds(text, a.start(), end)
        if re.search(r"revogad|suprimid|revoga-se|revogam-se", head, re.I) or re.search(r"\bfica(?:m)?\s+(?:revogad|suprimid)", tail, re.I):
            continue                                   # names what it revokes
        if re.match(r"\s*,\s*(?:primeira|segunda|terceira|última|parte|in fine)", text[end:]) or \
           re.search(r"(?:\b[IVXLC]+|§\s*\d+[º°o]?|\b[a-z]\)?)\s*,\s*$", text[max(0, a.start() - 12):a.start()]):
            continue                                   # "§ 3º, segunda parte, do art. 126" / "incisos XIII, alínea c"
        if DISTRIBUTIVE.search(tail):
            continue                                   # "..., ambos do § 2º": the container comes later
        if scope == "none" and EXTERNAL_AHEAD.search(tail):
            continue                                   # a list whose act is named once, at its end
        phrase = text[a.start():end]
        has_art = levels[-1][0] == "art"
        if scope == "none" and OTHER_ACT_BEFORE.search(head):
            continue                                    # another act named earlier in the clause: whose article?
        if has_art:
            if scope in ("this-art", "this-par", "this-inc"):
                continue
            if scope in ("none", "this-act") and max_art and any(
                    int(re.match(r"\d+", n).group()) > max_art for n in levels[-1][1]):
                continue                                # "art. 148" in a law of 13 articles: another act's
            # in the ADCT an unqualified "art. 159, I" is the Constitution's body as often as the ADCT itself
            base_acts = [tgt_act] if scope == "act" else (["cf", "adct"] if act == "adct" and scope == "none" else [act])
            bases = list(levels[-1][1])
            inner = levels[:-1]
        else:
            if scope in ("act", "this-act"):
                continue                                # "inciso II desta Lei": no article named
            if re.match(r"\s*,\s*(?:itens?|al[íi]neas?|incisos?)\b", text[end:]):
                continue
            if scope == "none" and re.search(r"\bd[oa]s?\s+(?:arts?\.|artigos?)\s*\d", tail):
                continue                                # "§ 7º, incisos II e III do § 11, ... do art. 4º": article named at the end
            if scope == "none" and (re.search(r"\barts?\.|\bartigos?\b", head) or
                                    re.match(r"\s*,?\s+(?:e|ou)\s+(?:n|d)?(?:o|a|os|as)?\s*(?:itens?|al[íi]neas?|incisos?|§|par[áa]grafo)", text[end:])):
                continue                                # an article named earlier, or a coordinated list: anaphoric
            top = levels[-1][0]
            if scope == "this-par":
                b = ancestor(by_id, prov["id"], "par")
                if not b or top in ("par", "caput"): continue
                bases = [b]
            elif scope == "this-inc":
                b = ancestor(by_id, prov["id"], "inc")
                if not b or RANK[top] >= 2: continue
                bases = [b]
            elif top in ("par", "caput"):
                bases = [art_id]
            elif top == "inc":
                # a bare "inciso IV": of the caput or of any § of this article
                bases = [art_id] + (pars_of or {}).get(art_id, [])
            elif top == "ali":
                # a bare "alínea d": of this inciso, or of any inciso or § of this article
                own = ancestor(by_id, prov["id"], "inc")
                bases = ([own] if own else []) + [x for x in (pars_of or {}).get(art_id + "#all", []) if x != own]
                if not bases: continue
            else:
                b = ancestor(by_id, prov["id"], "ali")
                if not b: continue
                bases = [b]
            inner = levels
        paths = [[]]                                    # the level with a list fans out
        for lvl, ds in reversed(inner):
            if lvl == "caput":
                continue
            paths = [p + [(lvl, d)] for p in paths for d in ds]
        for base in bases if has_art else [None]:
            for p in paths:
                if has_art:
                    rd = [f"{ba}/art-{base}" + "".join(f"/{l}-{d}" for l, d in p) for ba in base_acts]
                else:
                    rd = [b + "".join(f"/{l}-{d}" for l, d in p) for b in bases]
                out.append(dict(phrase=phrase, target=rd[0], alts=rd[1:]))
        for art, sub in compact if has_art else []:
            for suffix in ([""] + (["".join(f"/{l}-{d}" for l, d in sub)] if sub else [])):
                rd = [f"{ba}/art-{art}{suffix}" for ba in base_acts]
                out.append(dict(phrase=phrase, target=rd[0], alts=rd[1:]))
    seen, uniq = set(), []
    for r in out:
        k = (r["target"], tuple(r["alts"]))
        if k not in seen:
            seen.add(k); uniq.append(r)
    return uniq


def ancestors_or_self(by_id, pid):
    out = []
    while pid and pid in by_id:
        out.append(pid); pid = by_id[pid]["parent"]
    return out


REVOKING = re.compile(r"^(?:Fica(?:m)?\s+(?:revogad|suprimid)|Revoga(?:m)?-se|S[ãa]o revogad|Suprima-se|Suprimam-se)|revogad[oa]s?[^.]*:\s*$", re.I)


def main(root, out, inventory=None):
    root = Path(root)
    provs = []
    for act, folder in ACTS.items():
        for f in sorted((root / folder).glob("*.md")):
            if f.name == "README.md" or f.name == "preambulo.md":
                continue
            if folder == "constituicao" and (act == "adct") != f.name.startswith("adct-"):
                continue
            for p in parse_article(act, f):
                p["file"] = str(f.relative_to(root))
                provs.append(p)
    by_id, pars_of = {}, {}
    for p in provs:
        by_id.setdefault(p["id"], p)
        if p["kind"] == "par":
            pars_of.setdefault(p["parent"], []).append(p["id"])
    for p in provs:
        p["status"] = "inactive" if INACTIVE.match(p["text"]) else "in-force"
    for p in provs:
        act = p["id"].split("/")[0]
        # a revoking clause names what it revokes: those references are meant to point at dead text
        revoking = any(REVOKING.search(by_id[x]["text"]) for x in ancestors_or_self(by_id, p["id"])) or \
            (QUOTE_INTRO.search(p["text"]) and p["text"].rstrip().endswith(":"))
        p["rel"] = [] if p["status"] != "in-force" or revoking else refs_of(p, act, by_id, pars_of)
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    articles = json.load(open(inventory)) if inventory else {}
    json.dump(dict(release=f"lexifina/brazil-law@{commit}", provisions=provs,
                   articles=[dict(id=k, status=v) for k, v in sorted(articles.items())]),
              open(out, "w"), ensure_ascii=False, indent=0)
    n = sum(len(p["rel"]) for p in provs)
    print(f"{len(provs)} provisions, {n} resolved references -> {out}")


def _selftest():
    by = {}
    a = parse_article.__wrapped__ if hasattr(parse_article, "__wrapped__") else None
    prov = dict(id="cf/art-195/par-19", kind="par", parent="cf/art-195", text="A devolução de que trata o § 18 não será computada para os fins do disposto nos arts. 100, § 15, 166, §§ 9º, 12 e 17, e 198, § 2º.")
    by = {"cf/art-195": dict(id="cf/art-195", kind="art", parent=None), prov["id"]: prov}
    t = {r["target"] for r in refs_of(prov, "cf", by)}
    assert {"cf/art-195/par-18", "cf/art-100/par-15", "cf/art-166"} <= t and "cf/art-195/par-9" not in t, t
    assert not any("par-198" in x for x in t), t
    prov2 = dict(id="ctn/art-9/inc-IV", kind="inc", parent="ctn/art-9", text="cobrar impostos e a contribuição de que trata o inciso V do art. 195 da Constituição Federal sobre:")
    by[prov2["id"]] = prov2
    assert {r["target"] for r in refs_of(prov2, "ctn", by)} == {"cf/art-195/inc-V"}
    prov3 = dict(id="lc214/art-138/par-3", kind="par", parent="lc214/art-138", text='O diferimento de que tratam a alínea "b" do inciso I e a alínea "b" do inciso II, ambos do § 2º, somente será aplicado')
    by[prov3["id"]] = prov3; by["lc214/art-138"] = dict(id="lc214/art-138", kind="art", parent=None)
    t3 = {r["target"] for r in refs_of(prov3, "lc214", by)}
    assert not any("ali" in x for x in t3), t3
    prov4 = dict(id="x/art-1", kind="art", parent=None, text="nos termos do art. 74 da Lei nº 9.430, de 1996, e do art. 3º da Lei nº 9.718, de 1998")
    by[prov4["id"]] = prov4
    assert {r["target"] for r in refs_of(prov4, "x", by)} == {"l9430/art-74"}
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        _selftest()
    else:
        main(*sys.argv[1:4])
