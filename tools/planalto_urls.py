"""Candidate Planalto URLs for acts whose README names only normas.leg.br.   python3 -I tools/planalto_urls.py"""
import json, re
B = "https://www.planalto.gov.br/ccivil_03/"
urls = json.load(open("data/act_urls.json"))
out = {}
for act, u in urls.items():
    if "planalto" in u:
        out[act] = [u]; continue
    m = re.match(r"(lei|lc|dl|ld)-(\d+)-(\d{4})$", act)
    if not m:
        continue
    k, n, y = m.group(1), m.group(2), int(m.group(3))
    dotted = f"{int(n):,}".replace(",", ".")
    c = []
    if k == "lei":
        if y < 1950: c += [f"{B}leis/1930-1949/l{n}.htm", f"{B}leis/1930-1949/L{n}.htm", f"{B}leis/1901-1929/L{n}.htm"]
        elif y < 1970: c += [f"{B}leis/1950-1969/l{n}.htm", f"{B}leis/1950-1969/L{n}.htm"]
        if y < 2001: c += [f"{B}leis/l{n}.htm", f"{B}leis/L{n}.htm", f"{B}leis/l{n}compilado.htm"]
        if y in (2000, 2001): c += [f"{B}leis/leis_{y}/l{n}.htm"]
        if y in (2002, 2003): c += [f"{B}leis/{y}/l{n}.htm", f"{B}leis/{y}/l{dotted}.htm"]
        if y >= 2004:
            lo = 2004 + ((y - 2004) // 3) * 3 if y < 2019 else 2019 + ((y - 2019) // 4) * 4
            hi = lo + (2 if y < 2019 else 3)
            c += [f"{B}_ato{lo}-{hi}/{y}/lei/l{n}.htm", f"{B}_ato{lo}-{hi}/{y}/lei/L{n}.htm"]
    elif k == "lc":
        c += [f"{B}leis/lcp/lcp{n}.htm", f"{B}leis/lcp/Lcp{n}.htm"]
    elif k == "dl":
        if y <= 1946: c += [f"{B}decreto-lei/1937-1946/del{n}.htm", f"{B}decreto-lei/1937-1946/Del{n}.htm"]
        c += [f"{B}decreto-lei/del{n}.htm", f"{B}decreto-lei/Del{n}.htm", f"{B}decreto-lei/1965-1988/del{n}.htm", f"{B}decreto-lei/1965-1988/Del{n}.htm"]
    elif k == "ld":
        c += [f"{B}leis/ldl/ldl{n}.htm", f"{B}leis/ldl/Ldl{n}.htm"]
    out[act] = c
json.dump(out, open("data/act_url_candidates.json", "w"), indent=0)
print(len(out), sum(len(v) > 1 for v in out.values()))
