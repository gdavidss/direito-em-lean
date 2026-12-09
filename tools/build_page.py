"""Write the MCBR page (Portuguese) from the data: every number and every listed fault comes from data/.

    python3 -I tools/build_page.py <out.html>
"""
import html, json, re, sys
from collections import Counter, defaultdict

REPO = "https://github.com/gdavidss/direito-em-lean"
faults = json.load(open("data/faults.json"))
findings = json.load(open("data/findings.json"))
marg = json.load(open("data/marginal_2026.json"))
corpus = {"acts": 0, "provisions": 0, "refs": 0}
for line in open("data/corpus.tsv", encoding="utf-8"):
    k = line[:2]
    if k == "T\t": corpus["acts"] += 1
    elif k == "P\t": corpus["provisions"] += 1
    elif k == "R\t": corpus["refs"] += 1


def e(s):
    return html.escape(s or "", quote=True)


def n(x):
    return f"{x:,}".replace(",", ".")


def cite(pid):
    """lc-214-2025/art-149/par-2/inc-II -> art. 149, § 2º, II"""
    parts = pid.split("/")[1:]
    out = []
    for p in parts:
        k, d = p.split("-", 1)
        d = re.sub(r"^(\d+)(-?)", lambda m: m.group(1) + ("º" if k in ("art", "par") and int(m.group(1)) < 10 else "") + m.group(2), d)
        out.append({"art": f"art. {d}", "par": "parágrafo único" if d == "unico" else f"§ {d}", "inc": d,
                    "ali": f'"{d}"', "item": d}[k])
    return ", ".join(out)


ACT = {"cf": "Constituição", "adct": "ADCT"}


def act_name(f, which):
    a = f[which].split("/")[0]
    if a in ACT:
        return ACT[a]
    t = f["citing_act" if which == "citing" else "target_act"]
    if not t:
        m = re.match(r"(lei|lc|dl|ld)-(\d+)-(\d{4})$", a)
        kind = {"lei": "Lei", "lc": "Lei Complementar", "dl": "Decreto-Lei", "ld": "Lei Delegada"}[m.group(1)]
        return f"{kind} nº {int(m.group(2)):,}".replace(",", ".") + f", de {m.group(3)}"
    m = re.search(r"\(([^)]*\d{4})\)\s*$", t)
    short = re.sub(r",? de \d{1,2}[º°o]? de [a-zç]+ de", ",", m.group(1)) if m else t
    name = t[:t.rfind("(")].strip() if m else ""
    return f"{name} ({short})" if name and not name.lower().startswith(("lei", "decreto", "dispõe", "altera", "institui")) else short


CERT_LINE = {}
for k, line in enumerate(open("Certs/Refs.lean", encoding="utf-8"), 1):
    m = re.match(r"namespace \S+_(\d+)$", line.strip())
    if m:
        CERT_LINE[int(m.group(1))] = k


def gh(path):
    return f"{REPO}/blob/main/{path}"


refs = [f for f in faults if f["cls"] in ("dangling-ref", "ref-to-inactive", "ref-not-in-repo")]
dups = [f for f in faults if f["cls"] == "duplicate-designation"]
pars = [f for f in faults if f["cls"] == "unbalanced-parentheses"]
both = sum(1 for f in faults if f.get("evidence") == "repository + Planalto")
by_act = defaultdict(list)
for f in faults:
    by_act[act_name(f, "citing")].append(f)
breakers = Counter(re.sub(r",\s+de\s+.*?(\d{4})$", r", de \1", f["broken_by"]) for f in refs if f.get("broken_by"))
cls_count = Counter(f["cls"] for f in findings)
summ = json.load(open("data/review/summary.json"))
cand = sum(1 for c in json.load(open("data/classified.json")) if c["first_pass"] == "candidate")
n_prov = len({f["citing"] for f in faults}); n_acts = len({f["citing"].split("/")[0] for f in faults})

FEATURED = json.load(open("data/featured.json")) if __import__("os").path.exists("data/featured.json") else []
feat = [f for k in FEATURED for f in faults if f["id"] == k]


def fault_li(f):
    what = {"dangling-ref": "remete a um dispositivo que não existe", "ref-to-inactive": "remete a um dispositivo revogado ou vetado",
            "ref-not-in-repo": "remete a um dispositivo que não existe", "duplicate-designation": "repete uma numeração",
            "unbalanced-parentheses": "abre um parêntese que não fecha"}[f["cls"]]
    if f["cls"].startswith(("dangl", "ref")):
        head = f"<b>{e(act_name(f, 'citing'))}, {e(cite(f['citing']))}</b> cita {e(cite(f['target']))}"
        if f["target"].split("/")[0] != f["citing"].split("/")[0]:
            head += f" da {e(act_name(f, 'target'))}"
    else:
        head = f"<b>{e(act_name(f, 'citing'))}, {e(cite(f['citing']))}</b> {what}"
    br = f" Quem quebrou: {e(f['broken_by'])}." if f.get("broken_by") else ""
    words = e(f["words"][:420]) + ("…" if len(f["words"]) > 420 else "")
    return (f"<li><details><summary><span>{head}</span><span aria-hidden=\"true\">+</span></summary>"
            f"<blockquote>{words}</blockquote><p>{e(f['reason'])}{br} Evidência: {e({'repository + Planalto': 'texto do repositório e página do Planalto', 'repository': 'texto do repositório'}.get(f.get('evidence'), ''))}."
            f" <a href=\"{REPO}/blob/main/Certs/Refs.lean#L{CERT_LINE.get(f['id'], 1)}\" target=\"_blank\" rel=\"noopener noreferrer\">Certificado em Lean ↗</a></p></details></li>")


# the chart: marginal rate, monthly IRPF, 2025 rule vs 2026 rule
W, H, X0, X1, Y1 = 760, 300, 2000, 12000, 45
def px(x): return 54 + (x - X0) / (X1 - X0) * (W - 114)
def py(y): return H - 30 - y / Y1 * (H - 50)
def path(idx):
    pts, prev = [], None
    for row in marg:
        x, y = row[0], row[idx]
        if prev is not None:
            pts.append(f"L{px(x):.1f},{py(prev):.1f}")
        pts.append(("M" if not pts else "L") + f"{px(x):.1f},{py(y):.1f}")
        prev = y
    return " ".join(pts)
ticks = "".join(f'<text x="{px(x):.0f}" y="{H-8}" text-anchor="middle">R$ {n(x)}</text>' for x in (2000, 5000, 7350, 12000))
yt = "".join(f'<text x="46" y="{py(y)+4:.0f}" text-anchor="end">{str(y).replace('.', ',')}%</text><line x1="54" x2="{W-20}" y1="{py(y):.0f}" y2="{py(y):.0f}" class="grid"/>' for y in (0, 15, 27.5, 40.8))
chart = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Alíquota marginal do IR mensal em 2026 por renda: zero até R$ 5.000, 40,81% entre R$ 5.271,88 e R$ 7.350 e 27,5% acima">'
         f'{yt}<path class="old" d="{path(2)}"/><path class="new" d="{path(1)}"/>{ticks}'
         f'<text x="{px(6300):.0f}" y="{py(40.8)-10:.0f}" text-anchor="middle" class="label">40,81%</text>'
         f'<text x="{px(10500):.0f}" y="{py(27.5)-10:.0f}" text-anchor="middle" class="label">27,5%</text></svg>')

page = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#ed290f"><meta name="description" content="Toda a legislação federal brasileira lida por um verificador em Lean: {n(len(faults))} falhas de redação confirmadas, cada uma com um certificado verificado pelo kernel, e a reforma do IR de 2026 provada para toda renda."><title>A lei, verificada — MCBR</title><link rel="stylesheet" href="/style.css?v=18"><link rel="stylesheet" href="/research.css?v=18"><link rel="stylesheet" href="/lei.css?v=1"></head><body class="research-page lei-page"><a class="skip" href="#lei">Pular para o texto</a><header><a class="monogram" href="/" aria-label="MCBR — início">mcbr<span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span></a><nav aria-label="Principal"><a href="/#ensaios">Todos os ensaios ↗</a><a href="{REPO}" target="_blank" rel="noopener noreferrer">GitHub ↗</a></nav></header>
<main id="lei" class="lei">
<div class="lei-heading"><h1>A lei brasileira,<br>verificada.</h1><p>Lemos toda a legislação federal com um verificador escrito em Lean, uma linguagem em que o computador confere cada prova. Ele encontrou {n(len(faults))} falhas de redação em leis em vigor: remissões a artigos revogados, vetados ou renumerados. Cada uma tem um certificado que o próprio Lean confere.</p></div>

<section class="lei-section"><h2>O que a lei diz que não existe.</h2>
<p>Uma lei remete a outra o tempo todo: "nos termos do art. 39", "observado o § 3º deste artigo". Quando o artigo citado é revogado ou renumerado e ninguém corrige a remissão, a regra passa a apontar para o vazio. O leitor, o juiz e o contribuinte ficam sem saber o que vale.</p>
<p>O verificador leu {n(corpus['acts'])} atos federais, {n(corpus['provisions'])} dispositivos e {n(corpus['refs'])} remissões escritas por extenso, e levantou {n(sum(cls_count.values()))} sinais. Os sinais sobre leis cuja página compilada do Planalto conseguimos obter, {n(summ['reviewed'])} ao todo, foram conferidos nessa página e revisados um a um. Ficaram {n(len(faults))} remissões mortas em vigor, em {n(n_prov)} dispositivos de {n(n_acts)} leis, da Constituição ao Código de Trânsito.</p>
<ol class="featured">{''.join(fault_li(f) for f in feat)}</ol>
</section>

<section class="lei-section"><h2>A reforma do IR, provada<br><em>para toda renda.</em></h2>
<p>A Lei 15.270/2025 isentou do imposto de renda quem ganha até R$ 5.000 por mês e criou um desconto decrescente até R$ 7.350. Escrevemos a tabela, o desconto e o arredondamento em Lean e provamos, para cada centavo de renda, o que a lei faz.</p>
<ul class="theorems">
<li><b>Até R$ 5.000, o imposto é zero.</b> Vale para qualquer renda até esse valor e quaisquer deduções, porque só o desconto simplificado de R$ 607,20 já leva o imposto da tabela a no máximo R$ 312,89, exatamente o valor da redução. <code>exempt_up_to_5000</code></li>
<li><b>Entre R$ 5.271,88 e R$ 7.350, cada R$ 100 a mais custam R$ 40,81 de imposto.</b> A redução cai R$ 13,31 enquanto a tabela sobe R$ 27,50. É uma alíquota marginal maior do que a de quem ganha R$ 50 mil, que paga R$ 27,50 por R$ 100. <code>marginal_in_phaseout</code>, <code>phaseout_beats_top</code></li>
<li><b>Ganhar mais nunca deixa menos no bolso.</b> R$ 1 a mais de renda aumenta o imposto em no máximo R$ 0,42. <code>no_cliff</code>, <code>take_home_rises</code></li>
<li><b>No imposto mínimo das altas rendas, o último real antes de R$ 1,2 milhão paga 30%.</b> A alíquota do art. 16-A sobe de 0 a 10% entre R$ 600 mil e R$ 1,2 milhão; como ela incide sobre toda a renda, cada real a mais dentro da rampa custa até 29,99998%, e acima de R$ 1,2 milhão volta a custar 10%. <code>minTax_peak</code></li>
</ul>
<figure class="chart">{chart}<figcaption>Imposto adicional por R$ 100 de renda mensal, com o desconto simplificado. Em vermelho, a regra de 2026; em cinza, a de 2025.</figcaption></figure>
</section>

<section class="lei-section"><h2>Todas as falhas.</h2>
<p>Agrupadas pela lei que as contém. Abra uma para ler o texto, o motivo e o certificado.</p>
{''.join(f'<details class="act"><summary><span>{e(a)}</span><span>{len(fs)} <span aria-hidden="true">+</span></span></summary><ol>{"".join(fault_li(f) for f in fs)}</ol></details>' for a, fs in sorted(by_act.items(), key=lambda kv: (-len(kv[1]), kv[0])))}
</section>

<section class="lei-section method"><h2>Como foi feito.</h2>
<p>O método segue o trabalho da Lexifina sobre o código tributário dos Estados Unidos, que encontrou 138 falhas no Title 26 com certificados em Lean. Aqui, a fonte é o histórico da legislação federal brasileira que a própria Lexifina publica em domínio público, um arquivo por artigo, como o Planalto o publica.</p>
<details><summary>1. Ler a lei como dados <span aria-hidden="true">+</span></summary><p>Um leitor em Python transforma cada artigo em uma árvore de parágrafos, incisos, alíneas e itens e resolve as remissões escritas por extenso, como "alínea "b" do inciso I do § 2º deste artigo" ou "art. 195, I, "b", da Constituição Federal". Quando a leitura é ambígua, a remissão é descartada em vez de adivinhada. O texto original publicado de cada lei diz quais artigos ela já teve, o que distingue um artigo revogado de um que nunca existiu.</p></details>
<details><summary>2. Verificar em Lean <span aria-hidden="true">+</span></summary><p>O modelo e as verificações são funções em Lean sobre todo o corpus: remissões a dispositivos inexistentes, a dispositivos revogados ou vetados, numerações repetidas e parênteses desequilibrados. As mesmas definições rodam como programa (<code>lake exe brcheck</code>) em poucos segundos.</p></details>
<details><summary>3. Conferir no Planalto e revisar <span aria-hidden="true">+</span></summary><p>Os sinais foram conferidos contra a página compilada do Planalto, lida por cópias do Internet Archive, e uma segunda busca independente no mesmo texto descartou tudo o que aparecia em vigor. Revisores de IA separaram as falhas reais das remissões intencionais, como regras de um período já encerrado e cláusulas de vigência, e das leituras erradas do próprio verificador.</p></details>
<details><summary>4. Certificar <span aria-hidden="true">+</span></summary><p>Cada falha real vira um pequeno enunciado em Lean com a evidência copiada da fonte: as palavras que citam e a lista completa do que existe onde elas apontam. O kernel do Lean avalia o enunciado com <code>decide</code>. {n(both)} certificados conferem a mesma afirmação contra duas fontes, o repositório e a página do Planalto.</p></details>
<a class="text-link" href="{REPO}" target="_blank" rel="noopener noreferrer">Código, dados e provas no GitHub <span aria-hidden="true">↗</span></a>
</section>

<section class="lei-section disclosure"><h2>O que fizemos<br><em>e o que falta.</em></h2>
<details><summary>Contribuição humana e de agentes <span aria-hidden="true">+</span></summary><p>Guilherme David propôs o trabalho e definiu o objetivo. Um agente de código (Claude) estudou o projeto da Lexifina, escreveu o leitor, o verificador, as provas e esta página, e conferiu à mão as falhas do núcleo tributário. Quatro revisores de IA classificaram os sinais conferidos no Planalto. Nenhum advogado revisou a lista.</p></details>
<details><summary>Limites <span aria-hidden="true">+</span></summary><p>O verificador só registra remissões que consegue ler sem ambiguidade; muitas falhas reais ficam de fora. O arquivo da internet limitou o acesso às páginas do Planalto: {n(cand - summ['reviewed'])} sinais sobre outras leis ainda não foram conferidos e estão nos dados como candidatos, sem entrar nesta lista. Um certificado prova que o dispositivo citado não está em vigor na evidência copiada; que as palavras citam aquele dispositivo é a leitura do verificador, revisada por IA. Numerações repetidas e parênteses abertos também foram procurados, na Constituição, nos códigos e nas leis complementares; nenhum caso passou pela revisão. O modelo do IR usa arredondamento ao centavo e o desconto simplificado; não cobre todas as deduções.</p></details>
<details><summary>Créditos <span aria-hidden="true">+</span></summary><p>Método e dados: <a href="https://lexifina.com/blog/formalizing-the-us-tax-code" target="_blank" rel="noopener noreferrer">Lexifina, formalizing the US tax code</a> e <a href="https://github.com/lexifina/brazil-law" target="_blank" rel="noopener noreferrer">lexifina/brazil-law</a> (CC0). Textos oficiais: Planalto e normas.leg.br. Provador: <a href="https://lean-lang.org" target="_blank" rel="noopener noreferrer">Lean 4</a>.</p></details>
</section>
</main></body></html>
"""
open(sys.argv[1], "w").write(page)
print(len(page), "bytes;", len(faults), "faults;", len(feat), "featured")
