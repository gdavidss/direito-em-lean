/-!
# The 2026 income tax reform (Lei 15.270/2025), proved for every input

Money is in centavos (`Int`). Products by a rate are rounded half up to the centavo, the way the Receita rounds a
withholding. Sources, all quoted from the law as in force:

* Monthly table (Lei 11.482/2007 art. 1º, XII, wording of Lei 15.191/2025), from May 2025 and through 2026:
  "Até 2.428,80 zero / até 2.826,65 7,5% 182,16 / até 3.751,05 15% 394,16 / até 4.664,68 22,5% 675,49 /
  acima de 4.664,68 27,5% 908,73"; simplified monthly discount R$ 607,20 (Lei 15.191/2025).
* Lei 9.250/1995 art. 3º-A (Lei 15.270/2025): monthly reduction "até R$ 5.000,00: até R$ 312,89 (de modo que o
  imposto devido seja zero)"; "de R$ 5.000,01 até R$ 7.350,00: R$ 978,62 - (0,133145 x rendimentos tributáveis
  sujeitos à incidência mensal)"; § 1º "limitado ao valor do imposto"; § 2º no reduction above R$ 7.350,00.
* Lei 9.250/1995 art. 16-A (Lei 15.270/2025): minimum tax on incomes above R$ 600.000; "Alíquota % =
  (REND/60.000) - 10" between R$ 600.000 and R$ 1.200.000, 10% from R$ 1.200.000.
-/

namespace IRPF2026

/-- `x * permille / 1000`, rounded half up (x ≥ 0). -/
def rnd (x permille : Int) : Int := (x * permille + 500) / 1000

/-- Monthly table, Lei 11.482 art. 1º, XII: tax on a monthly base `b` (centavos), before any reduction. -/
def table (b : Int) : Int :=
  if b ≤ 242880 then 0
  else if b ≤ 282665 then rnd b 75 - 18216
  else if b ≤ 375105 then rnd b 150 - 39416
  else if b ≤ 466468 then rnd b 225 - 67549
  else rnd b 275 - 90873

/-- Art. 3º-A: the reduction for monthly taxable income `r`, before the cap of § 1º.
`0,133145 × r` in centavos is `133145 r / 10⁶`, rounded half up. -/
def reduction (r t : Int) : Int :=
  if r ≤ 500000 then min 31289 t
  else if r ≤ 735000 then min t (max 0 (97862 - (133145 * r + 500000) / 1000000))
  else 0

/-- Tax withheld on monthly taxable income `r` with deductions `d` (the simplified discount, R$ 607,20, when it is
larger): the table on the base, less the art. 3º-A reduction, never below zero. -/
def tax (r d : Int) : Int :=
  let t := table (max 0 (r - max d 60720))
  t - reduction r t

/-! ## Up to R$ 5.000,00 the tax is zero

Art. 3º-A promises it in a parenthesis ("de modo que o imposto devido seja zero"). It holds for every monthly
income up to R$ 5.000,00 and every set of deductions, because the simplified discount alone brings the table's tax
to at most R$ 312,89: the table on R$ 5.000,00 − R$ 607,20 = R$ 4.392,80 is exactly R$ 312,89. -/

theorem table_at_limit : table (500000 - 60720) = 31289 := by decide

theorem exempt_up_to_5000 (r d : Int) (h0 : 0 ≤ r) (h : r ≤ 500000) : tax r d = 0 := by
  unfold tax table reduction rnd
  simp only [Int.max_def, Int.min_def]
  split <;> split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-! ## Between R$ 5.271,89 and R$ 7.350,00 each extra R$ 100 costs R$ 40,81

The reduction falls by R$ 13,31 for each R$ 100 of income while the table rises by R$ 27,50: a marginal rate of
40,81%, against 27,5% for the highest earners. Stated for the simplified discount (or any deductions below it). -/

theorem marginal_in_phaseout (r d : Int) (hd : d ≤ 60720) (lo : 527188 ≤ r) (hi : r + 10000 ≤ 735000) :
    4080 ≤ tax (r + 10000) d - tax r d ∧ tax (r + 10000) d - tax r d ≤ 4082 := by
  unfold tax table reduction rnd
  simp only [Int.max_def, Int.min_def]
  repeat (first | split | omega)

theorem marginal_at_top (r d : Int) (hd : d ≤ 60720) (lo : 735000 ≤ r) :
    tax (r + 10000) d - tax r d = 2750 := by
  unfold tax table reduction rnd
  simp only [Int.max_def, Int.min_def]
  repeat (first | split | omega)

/-- The marginal rate in the phase-out is higher than at the top: R$ 40,80 or more against R$ 27,50, per R$ 100. -/
theorem phaseout_beats_top (r s d : Int) (hd : d ≤ 60720) (lo : 527188 ≤ r) (hi : r + 10000 ≤ 735000)
    (top : 735000 ≤ s) : tax (s + 10000) d - tax s d < tax (r + 10000) d - tax r d := by
  have h1 := marginal_in_phaseout r d hd lo hi
  have h2 := marginal_at_top s d hd top
  omega

/-! ## No cliff: a real more of income always leaves more in hand

At any income, R$ 1,00 more of income raises the tax by at most R$ 0,42. (Rounded to the centavo, a single centavo
more can cost two centavos of tax where the table and the reduction round up together: take-home pay then dips by
one centavo, at 8.424 points between R$ 5.000 and R$ 7.350. Over a real the rounding washes out.) -/

theorem no_cliff (r d : Int) (h0 : 0 ≤ r) (hd : d ≤ 60720) : tax (r + 100) d - tax r d ≤ 42 := by
  unfold tax table reduction rnd
  simp only [Int.max_def, Int.min_def]
  repeat (first | split | omega)

theorem take_home_rises (r d : Int) (h0 : 0 ≤ r) (hd : d ≤ 60720) :
    r - tax r d < (r + 100) - tax (r + 100) d := by
  have := no_cliff r d h0 hd
  omega

/-! ## The minimum tax on high incomes (art. 16-A)

For income `R` (whole reais) the rate is `R/60.000 − 10` percent between R$ 600.000 and R$ 1.200.000 and 10% above.
The tax before deductions is `R × rate`; scaled by 6.000.000 to stay in integers it is `R² − 600.000 R` in the ramp
and `600.000 R` above. For someone whose income was not otherwise taxed (dividends, under the 34% cap of art. 16-B),
this is the whole minimum tax. -/

/-- The minimum tax of art. 16-A before deductions, times 6.000.000 (in reais). -/
def minTax6 (R : Int) : Int :=
  if R ≤ 600000 then 0 else if R < 1200000 then R * R - 600000 * R else 600000 * R

/-- The two pieces meet at R$ 1.200.000: the formula is continuous. -/
theorem minTax_continuous : (1200000 : Int) * 1200000 - 600000 * 1200000 = 600000 * 1200000 := by decide

/-- In the ramp, one more real of income costs `(2R + 1 − 600.000) / 6.000.000` reais. -/
theorem minTax_marginal_ramp (R : Int) (lo : 600000 < R) (hi : R + 1 < 1200000) :
    minTax6 (R + 1) - minTax6 R = 2 * R + 1 - 600000 := by
  unfold minTax6
  simp only [show ¬ R + 1 ≤ 600000 by omega, show ¬ R ≤ 600000 by omega, show R + 1 < 1200000 from hi,
    show R < 1200000 by omega, ite_false, ite_true]
  rw [Int.add_mul, Int.mul_add, Int.mul_add]
  omega

/-- Above R$ 1.200.000 it costs 10 centavos. -/
theorem minTax_marginal_top (R : Int) (lo : 1200000 ≤ R) : minTax6 (R + 1) - minTax6 R = 600000 := by
  unfold minTax6
  simp only [show ¬ R + 1 ≤ 600000 by omega, show ¬ R ≤ 600000 by omega, show ¬ R + 1 < 1200000 by omega,
    show ¬ R < 1200000 by omega, ite_false]
  rw [Int.mul_add]; omega

/-- Just below R$ 1.200.000 the last real is taxed at 29,99998%; just above, at 10%. The marginal rate of the
minimum tax climbs to three times its top rate before it falls back. -/
theorem minTax_peak : minTax6 1200000 - minTax6 1199999 = 1799999 ∧ minTax6 1200001 - minTax6 1200000 = 600000 := by
  decide

end IRPF2026
