> For the corrected controller diagnostic, see [CONVERGENCE_A6.md](CONVERGENCE_A6.md).

> **Scope:** This report validates the original reduced simulator and legacy adaptive controller comparisons. A6 stateful engine level validation is in `results/validation/a6_stateful.json`. A6 controller-difference convergence has not been rerun.

# Numerical convergence: what it changes and what it does not

This is a research result, not a footnote. It answers one question: does the simulator's time discretisation change the
size, the sign, or the ranking of the controller differences that the study reports?

## 1. Analytic validation across four time steps

Analytic benchmark: exact GLFT certainty equivalent at γ = 0.1, Q = 10, c_liq = 0, T = 1, `CE* = 64.128`.
Simulation: 100,000 paths, validation seed set V (seed 10,000 onward). Source: `results/validation/validation_multires_a3.json`.

| dt | quote steps | simulated CE | gap | gap (%) | delta-method SE | 3 SE criterion | 0.5% criterion | either |
|---|---|---|---|---|---|---|---|---|
| 0.001 | 10 | 62.635 | −1.493 | −2.33 | 0.030 | fail | fail | fail |
| 0.00025 | 10 | 63.738 | −0.390 | −0.61 | 0.031 | fail | fail | fail |
| 0.000125 | 10 | 63.926 | −0.203 | −0.32 | 0.031 | fail | pass | **pass** |
| 0.0000625 | 10 | 64.032 | −0.096 | −0.15 | 0.031 | fail | pass | **pass** |

The pre-registered criterion is agreement within 3 standard errors OR 0.5% of the analytic value. It is met at the primary
resolution dt = 0.000125 through the 0.5% branch. It is not met through the 3-SE branch at any resolution, because the
gap is a systematic bias and the standard error does not shrink with the number of simulated paths at a fixed dt.

## 2. Monte Carlo error versus discretisation bias

- Monte Carlo error shrinks with the number of paths. At 100,000 paths the delta-method SE is about 0.03 CE units.
- Discretisation bias shrinks with dt, roughly in proportion to dt. Halving dt roughly halves the gap:
  1.49 → 0.39 → 0.20 → 0.096 (ratios 3.8, 1.9, 2.1 over successive halvings, which is first order on the coarse grids and
  close to first order on the fine ones).
- Richardson extrapolation from the two finest grids, assuming first-order error, gives
  `2 × 64.032 − 63.926 = 64.138`, which is within 0.010 of the analytic 64.128. This extrapolation is an estimate of the
  continuous-time limit and is not used to replace any simulated result.

## 3. Symmetric benchmark

Uncapped (Q = 200) symmetric quotes against the exact discrete-time value `2 δ* N (1 − e^{−λΔt})`:

| dt | simulated mean | exact discrete | gap | within 3 SE |
|---|---|---|---|---|
| 0.001 | 66.861 | 66.842 | +0.018 | yes |
| 0.00025 | 68.166 | 68.181 | −0.015 | yes |
| 0.000125 | 68.348 | 68.407 | −0.060 | yes |
| 0.0000625 | 16,000 steps | (from validation JSON) | −0.002 | yes |

The capped (Q = 10) symmetric policy is 2.2 to 3.7 below the continuous closed form at the same dt. This is the
inventory-bound effect, which is part of the model, not a numerical error. It is therefore reported as an effect, not as a
test.

## 4. Controller differences across time steps

This matters most for the research claims. The comparison holds **physical time** fixed. The quote interval in steps is `10 × (dt_primary / dt)`, so it is 5 steps at
dt = 0.00025 and 20 steps at dt = 0.0000625, and the estimator half-lives in steps scale the same way. Seeds are the validation set (10,000 onward), 2,000 paths.
Source: `results/resolution/resolution.json`.

RA differences (point estimate, bootstrap 95% CI):

| dt | scenario | B5 − B3 | B4 − B3 | B5 − B4 |
|---|---|---|---|---|
| 0.000125 (primary) | S0 | +0.08 [−0.53, +0.76] | −9.13 [−10.70, −7.52] | +9.21 [+7.65, +10.79] |
| 0.00025 | S0 | +0.04 [−0.73, +0.83] | −9.03 [−10.39, −7.70] | +9.07 [+7.83, +10.52] |
| 0.0000625 | S0 | +0.34 [−0.25, +0.89] | −9.99 [−11.49, −8.66] | +10.33 [+9.06, +11.85] |
| 0.000125 (primary) | S2 | +1.38 [+0.57, +2.27] | −8.80 [−10.48, −7.07] | +10.18 [+8.38, +11.94] |
| 0.00025 | S2 | +1.07 [+0.20, +1.96] | −8.95 [−10.53, −7.37] | +10.01 [+8.62, +11.55] |
| 0.0000625 | S2 | +1.59 [+0.81, +2.39] | −9.59 [−11.23, −7.99] | +11.18 [+9.69, +12.83] |

Findings:
- **Signs are stable at every resolution.** B4 trails B3 by about 9 to 10 RA units. B5 beats B4 by about 9 to 11 units.
  B5 is not materially different from B3 in S0, and beats B3 in S2 at each resolution.
- **Magnitudes move by roughly 10 to 15%** across the grid. The B5 − B3 gap in S2 goes from 1.07 at dt = 0.00025 to 1.59
  at dt = 0.0000625. These intervals overlap, so the change is within sampling noise at 2,000 paths. The 5,000-path locked
  result for S2 is reported in RESULTS.md and was run at the primary resolution only.
- **A coarse grid understates the CE differences.** On the analytic validation, the CE difference B3 − B2 moves from 2.54
  at dt = 0.001 to 2.66–2.69 at the finer grids. The coarse grid understates this difference by about 5%, so dt = 0.001 is
  not used for any result in the study.

## 5. What this means for the design

- The primary resolution dt = 0.000125 is adequate for the comparisons reported: the sign of every primary difference is
  stable down to dt = 0.0000625, and the magnitudes move within their intervals.
- The development resolution dt = 0.001 should not be used for final claims. It shifts CE differences by a few percent and
  the GLFT absolute level by 2.3%.
- The numerical uncertainty reported for each finding is the bootstrap interval at the primary resolution, plus the
  spread across the three resolutions given above.
