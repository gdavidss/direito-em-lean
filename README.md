# Brazilian federal law, checked in Lean

All of Brazilian federal law is loaded into Lean 4 as data and checked for cross-references to provisions that are revoked, vetoed, renumbered or were never enacted. The run found **103 such references in force, in 87 provisions of 41 laws**, from the Constitution to the Traffic Code. Each one comes with a certificate that the Lean kernel checks against two sources: the repository text and the official compiled page of the Planalto.

The same repository proves, for every input, what the 2026 income tax reform (Lei 15.270/2025) does.

Page (Portuguese): [movimento-cibernetico-brasileiro.gdavidss.chatgpt.site/pesquisa/lei](https://movimento-cibernetico-brasileiro.gdavidss.chatgpt.site/pesquisa/lei)

This replicates, for Brazil, Lexifina's [formalization of US Title 26](https://lexifina.com/blog/formalizing-the-us-tax-code), which found 138 faults in the Internal Revenue Code. The legal texts come from Lexifina's public-domain [brazil-law](https://github.com/lexifina/brazil-law) history.

## Some of the faults

| Provision in force | Cites | What happened |
|---|---|---|
| LC 214/2025 art. 149, § 2º, II | § 3º of the same article | LC 227/2026 rewrote the inciso to cite § 3º and, in the same act, revoked § 3º |
| CTN art. 97, II and IV | arts. 39 and 57 | art. 39 revoked by LC 227/2026, art. 57 by Decreto-Lei 406/1968; both still listed as exceptions to legality |
| LC 141/2012 arts. 25, 26, 39 | CF art. 160, parágrafo único, II | EC 113/2021 renumbered it as § 1º |
| LC 63/1990 art. 3º, § 1º, II | CF art. 146, parágrafo único | EC 132/2023 renumbered it as § 1º |
| CF art. 29, XIV and art. 96, I, "e" | arts. 28 and 169, parágrafo único | EC 19/1998 renumbered both |
| CPP art. 571, II, III, VI | arts. 500 and 537 | revoked by Lei 11.719/2008 |
| CTB arts. 20, 21, 22, 24 | art. 66 | vetoed in 1997 |
| LC 123/2006 arts. 3, 31, 32 | art. 19, I and II | removed by LC 155/2016 |
| Lei 4.595/1964 art. 11, § 1º, and five other laws | art. 44 (bank penalties) | revoked by Lei 13.506/2017 |

The full list, with the citing words and reasons, is in [`data/faults.json`](data/faults.json); the certificates are in [`Certs/Refs.lean`](Certs/Refs.lean).

## The 2026 income tax reform, proved

[`DireitoBR/IRPF2026.lean`](DireitoBR/IRPF2026.lean) writes the monthly table, the Lei 15.270 reduction and centavo rounding in Lean and proves, for every income:

- `exempt_up_to_5000`: up to R$ 5.000,00 a month the tax is zero, for any deductions.
- `marginal_in_phaseout`, `phaseout_beats_top`: between R$ 5.271,88 and R$ 7.350,00 each extra R$ 100 costs R$ 40,81 of tax, more than the R$ 27,50 paid at the top rate.
- `no_cliff`, `take_home_rises`: R$ 1 more of income never raises the tax by more than R$ 0,42. (Rounded to the centavo, a single centavo more can cost two, at 8.424 incomes in the phase-out.)
- `minTax_marginal_ramp`, `minTax_peak`: in the minimum tax on high incomes (art. 16-A), the last real before R$ 1,2 million is taxed at 29,99998%, three times the 10% charged above it.

## How it works

| Step | File |
|---|---|
| Read each act into a tree of articles, parágrafos, incisos, alíneas and itens, and resolve references written in words ("alínea "b" do inciso I do § 2º deste artigo", "art. 195, I, "b", da Constituição Federal"). Ambiguous references are dropped, not guessed. | `tools/parse_br.py`, `tools/build_corpus.py` |
| The act's originally published text tells a revoked article from one never enacted. | `tools/build_corpus.py` |
| The model and the checks, in Lean, over 15.332 acts and 275.995 provisions (`lake exe brcheck`, about 3 s). | `DireitoBR/Model.lean`, `DireitoBR/Checks.lean` |
| Rule-based first pass: vigência clauses, past-period rules, references to codes repealed as a whole (forwarded by CPC art. 1.046 § 4º and CC art. 2.046). | `tools/classify.py` |
| Each remaining flag checked on the compiled Planalto page (Internet Archive), then re-checked by an independent plain-text search. | `tools/fetch_planalto.py`, `tools/verify.py`, `tools/recheck.py` |
| AI review: real, intended or misread, with a reason. | `data/review/` |
| Certificates: the citing words and every subdivision where they point, in the repository and on the Planalto page, proved with `decide +kernel`. | `tools/certs_all.py`, `Certs/` |

Run it:

```sh
git clone https://github.com/lexifina/brazil-law          # pinned commit: see the first line of data/corpus.tsv.gz
gunzip -k data/corpus.tsv.gz                              # or: python3 -I tools/build_corpus.py <brazil-law> data/planalto_inventory.json
lake exe brcheck data/corpus.tsv data/findings.json
lake build Certs DireitoBR.IRPF2026
```

## Numbers

| | |
|---|---:|
| Acts read | 15.332 |
| Provisions | 275.995 |
| Cross-references resolved | 48.547 |
| Flags raised by the checker | 2.854 |
| Set aside by the rule-based pass | 496 |
| Flags on laws whose Planalto page we could fetch, reviewed | 317 |
| Reviewed real, then confirmed on Planalto | 96 |
| Tax-core faults checked by hand | +8 |
| Faults with certificates (deduplicated) | 103 |
| Lean theorems in the certificates | 206 |

## Limits

- **Coverage.** The Internet Archive throttled access to Planalto pages: only the most-cited acts were fetched. About 1.000 flags on other laws were not checked on Planalto or reviewed; they are in `data/classified.json` as candidates and are not counted above.
- **Review.** An AI did the review and no lawyer has checked it. A Lean certificate proves that the cited provision is not in force in the quoted evidence. That the words cite that provision is the parser's reading, confirmed by the reviewer.
- **Recall.** The checker drops references it cannot read with certainty.
- **Other checks.** Duplicate numbering and unbalanced parentheses were also checked in the Constitution, the codes and the complementary laws. No case survived review.
- **IRPF model.** It rounds to the centavo and assumes the simplified discount, or smaller deductions, for the marginal-rate theorems. It is not a full model of deductions.

## Who did what

Guilherme David proposed the project. A coding agent (Claude) studied Lexifina's work and wrote the parser, the checker, the proofs, the page and this README; it also checked the tax-core faults by hand. Four AI reviewers classified the flags checked on Planalto.

Code: MIT. Legal texts are official acts, not protected by copyright in Brazil (Lei 9.610/1998, art. 8º, IV). The corpus is derived from lexifina/brazil-law (CC0); texts from normas.leg.br are CC BY 4.0.
