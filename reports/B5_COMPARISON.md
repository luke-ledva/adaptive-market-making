> **Legacy comparison only:** This report describes the defective v1 controller; do not use its comparisons to characterize A6. The corrected head-to-head table and limitations are in [RESULTS.md](../RESULTS.md).

> **Read with AUDIT.md.** The independent audit found a covariance-scale defect that drives the B5 gains reported below. The
> B5-vs-B3 and B5-vs-B4 statements here describe the defective configuration and are superseded by the audit's corrected diagnostic
> (B5 below B3 in S0 and S2 at 400 paths). Treat them as unconfirmed.

# B5 against both static benchmarks (item 7)

Locked results are reproduced from `results/l/`. Exploratory sensitivity values are from
`results/exploratory/sensitivity.json` (1,000 paths, a separate seed block) and are labelled
exploratory. No locked result was changed.

Policies: B2 = Avellaneda–Stoikov static; B3 = GLFT static; B5 = adaptive (uncertainty-aware
shrinkage, with volatility and fill-side adaptation).

## Locked outcomes (risk-adjusted, RA = mean − γ/2·Var)

| Scenario | B2 RA | B3 RA | B5 RA | mean \|q\| B2 / B3 / B5 | median max DD B2 / B3 / B5 |
|---|---|---|---|---|---|
| S0 (stationary) | 60.84 | 59.68 | 59.75 | 1.13 / 2.04 / 2.03 | 1.67 / 2.59 / 2.58 |
| S2 (volatility jump) | 60.52 | 55.99 | 57.33 | 1.14 / 2.09 / 1.96 | 1.91 / 3.03 / 2.85 |

## What B5 does against each benchmark

**Against B3 (static GLFT): B5 wins only where volatility changes.**
- S2: B5 beats B3 by about +1.3 RA (locked), +1.4 at the validation set. The gain comes from
  the volatility channel: the controller raises its volatility estimate after the jump and
  widens quotes. The σ-only ablation (B5 σ-only, S2 56.11) is close to full B5, but under the
  covariance defect this comparison is circular (the fill side is pinned at nominal), so it does not show which channel
  carries the gain. See AUDIT.md.
- S0: B5 ties B3 (difference inside the paired-bootstrap noise).

**Against B2 (static Avellaneda–Stoikov): B5 does not win.**
- B5 inherits GLFT's quoting rule. Near zero inventory GLFT's skew per unit inventory is
  about 0.05, against about 0.40 for Avellaneda–Stoikov. GLFT therefore holds inventory more
  (mean |q| about 2.0 against 1.1) and suffers more liquidation cost and drawdown.
- GLFT is the exact optimum for the certainty-equivalent objective without liquidation cost.
  The primary outcome here is RA with a liquidation cost, which is not the objective GLFT
  solves. The stronger inventory response of Avellaneda–Stoikov is better suited to this
  outcome.
- The uncertainty-aware adaptation changes the volatility and fill estimates; it does not
  change this structural mismatch. A controller that adapts within the Avellaneda–Stoikov
  family would be the natural test of whether adaptation can beat B2. That is not part of
  the locked design and is not evaluated here.

## Why adaptation helps or does not

1. Adaptation helps when the parameter it tracks (volatility) moves and the static
   benchmark's parameter is wrong. S2 is that case; S0 is not.
2. Fill-side adaptation is not separately credited. The fill estimator is partly defective
   (see `reports/ESTIMATOR_VALIDATION.md`), and fill-side shrinkage was near-nominal. The
   σ-only ablation gives the same ranking, which supports this reading.
3. The rule-level choice of GLFT versus Avellaneda–Stoikov dominates the adaptation effect
   under these outcomes.

## Exploratory sensitivity (labelled exploratory; 1,000 paths)

Risk-adjusted outcome (RA) by one-at-a-time change in γ and c_liq:

| Setting | S0 B3 / B4 / B5 | S2 B3 / B4 / B5 | S5 B3 / B4 / B5 |
|---|---|---|---|
| base | 58.63 / 50.15 / 59.43 | 56.22 / 47.14 / 57.76 | 44.03 / 25.08 / 44.98 |
| γ = 0.01 | 59.26 / 47.80 / 59.00 | 55.63 / 44.31 / 55.37 | 40.44 / 20.90 / 40.24 |
| γ = 0.5 | 52.62 / 43.82 / 51.62 | 50.83 / 43.05 / 50.49 | 43.00 / 28.30 / 42.76 |
| c_liq = 0 | 58.80 / 50.34 / 59.59 | 56.41 / 47.35 / 57.92 | 44.25 / 25.38 / 45.19 |
| c_liq = 0.2 | 58.11 / 49.56 / 58.92 | 55.66 / 46.53 / 57.26 | 43.36 / 24.18 / 44.33 |
| η = 0 (no adverse selection) | 58.63 / 50.15 / 59.43 | 56.22 / 47.14 / 57.76 | 58.63 / 50.15 / 59.43 |
| η = 0.4 | 14.08 / −6.48 / 16.29 | 12.29 / −7.53 / 15.77 | 14.08 / −6.48 / 16.29 |

Scenario notes: S2 is a volatility jump with no adverse selection (η = 0). S5 is S0 with an
adverse-selection jump η = 0.2 on each fill, so the η = 0 row for S5 equals the S0 row by
construction, and the η = 0.4 row for S0 equals S5 for the same reason. S0 and S2 have η = 0
at base, so the η = 0 row for S2 equals base S2.

For γ and c_liq, B5 − B3 ranges from about −1.0 (S0, γ = 0.5) to +1.5 (S2, base and
c_liq = 0). B5 leads B3 at base and with c_liq = 0 in all three scenarios, and trails it at
γ = 0.01 and γ = 0.5 (about −0.2 to −1.0).

Adverse selection is the largest driver of the outcome, and the B5 lead grows with it:
B5 − B3 is about +0.8 (S0) and +1.5 (S2) at η = 0, +0.95 (S5, η = 0.2), and +2.2 (S0) and
+3.5 (S2) at η = 0.4. B4 falls below zero RA at η = 0.4. This is the one setting where the
uncertainty-aware controller's margin over static GLFT is large and consistent across
scenarios. η = 0.4 is outside the locked grid (the locked design uses η = 0.2 in S5 and S6),
so this result is exploratory and has not been pre-registered. The mechanism (whether the margin comes
from shrinkage on the fill side, the volatility channel, or the η-dependent quote widening)
was not isolated in this exploratory run and should be tested before any claim. These are single-seed, 1,000-path exploratory runs with no
standard errors reported, so differences of this size are not established as real. The
sensitivity analysis does not support a claim that B5 beats B3 robustly across γ; it
supports only the narrower statement that B5 is competitive with B3 and most clearly ahead
in the volatility-shift scenario at the base setting. Rows still pending when this note was written
(remaining η and c_liq rows) are in `results/exploratory/run.log` and are not reported
until complete.

Coverage (exploratory): paired-bootstrap 95% CI coverage for B3−B2 was 0.935 and for B1−B3
was 0.955 over 200 replications (Monte Carlo error about ±0.015). Both are near nominal.
