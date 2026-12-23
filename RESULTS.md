# Results — amended A6 evaluation

**Model-based findings, not evidence of tradable profitability.**

A6 uses fresh seed 843062, 5,000 paths per cell and the frozen legacy hyperparameters with corrected
covariance/identification logic. It is a post-audit amended experiment, not a new blind hypothesis test.
The legacy findings are preserved in [reports/LEGACY_RESULTS.md](reports/LEGACY_RESULTS.md).

The independent AI audit identified specification deviations: B5 has distinct fill-estimator memory,
reset logic and a nonnegative quote-offset minimum, with a higher conditional uncertainty floor.
A6 compares bundled implemented policies; it does not isolate the causal effect of shrinkage or
change detection. S1 gradual drift was not evaluated. See [AUDIT.md](AUDIT.md).

## Executive findings

- B5 beats naive adaptive B4 in all eight primary scenarios and all 48 fixed robustness cells.
- B5 loses to static Avellaneda–Stoikov B2 in all eight scenarios, and to static GLFT B3 in seven.
- H1 non-inferiority fails; B5 mitigates the costs of naive adaptation but is not superior to static models.
- H3 and H4 support relative improvement against B4; H5a does not show faster recovery.
- S7/S7p remain noisy-volatility design failures: the controller clips most volatility quotes.

![Corrected primary outcomes](reports/figures/a6_ra_by_scenario.png)

## Primary risk-adjusted objective

RA = mean(PnL) − γ/2 × sample variance(PnL); γ = 0.1.

| Scenario | B1 | B2 | B3 | B4 | B5 | B6 |
|---|---:|---:|---:|---:|---:|---:|
| S0 | 14.62 | 60.85 | 60.28 | 50.49 | 57.30 | 60.28 |
| S2 | 11.13 | 60.60 | 57.08 | 47.71 | 54.89 | 58.95 |
| S3 | 19.48 | 44.88 | 45.22 | 38.19 | 43.37 | 45.54 |
| S4 | 13.73 | 60.83 | 60.05 | 50.32 | 57.19 | 60.05 |
| S5 | -1.17 | 50.31 | 44.53 | 26.04 | 42.64 | 44.53 |
| S6 | 1.50 | 36.95 | 32.62 | 20.53 | 31.93 | 34.52 |
| S7 | 14.62 | 60.85 | 60.28 | 57.25 | 59.05 | 60.28 |
| S7p | 11.13 | 60.60 | 57.08 | 57.13 | 58.89 | 58.95 |

## Hypotheses

Paired path bootstrap, 2,000 resamples. Intervals are percentile intervals.
A reported zero p-value means no resampled tail events (not a literal probability of zero).
H6 is descriptive; p=1 conservatively enters the nine-member BH calculation rather than treating correlated
fixed-grid cells as independent Bernoulli draws. BH does not establish external predictive validity.

| Hypothesis | Scenario | Point | 95% interval | Decision |
|---|---|---:|---|---|
| H1 | S0 | -2.978 | [-3.672, -2.301] | not supported |
| H2 | S2 | -9.368 | [-10.294, -8.425] | not supported |
| H2 | S3 | -7.027 | [-7.513, -6.528] | not supported |
| H3 | S7 | 1.806 | [1.665, 1.954] | supported |
| H3 | S7p | 1.762 | [1.600, 1.919] | supported |
| H4 | S6 | 14.041 | [12.209, 15.934] | supported |
| H5a | S2 | 0.000 | [-10.000, 0.000] | not supported |
| H5b | S0 | 0.547 | [0.544, 0.550] | supported |
| H6 | fixed grid | 1.000 | descriptive only | descriptive threshold met; not inferential |

## B5 compared with alternatives (exploratory, unadjusted intervals)

| Scenario | B5−B2 | B5−B3 | B5−B4 | B5−B6 |
|---|---:|---:|---:|---:|
| S0 | -3.55 | -2.98 | +6.81 | -2.98 |
| S2 | -5.71 | -2.19 | +7.18 | -4.06 |
| S3 | -1.51 | -1.85 | +5.18 | -2.17 |
| S4 | -3.64 | -2.85 | +6.88 | -2.85 |
| S5 | -7.67 | -1.88 | +16.60 | -1.88 |
| S6 | -5.02 | -0.69 | +11.41 | -2.58 |
| S7 | -1.80 | -1.23 | +1.81 | -1.23 |
| S7p | -1.71 | +1.81 | +1.76 | -0.06 |

The only B3 improvement occurs in S7p, an observation-noise scenario in which both adaptive
controllers are heavily clipped. It is not evidence of reliable market-regime estimation.

## Robustness

B5 exceeds B4 in 48/48 cells; median improvement +2.019.
Range: +0.316 to +30.949.
The grid reuses common random numbers: this is a descriptive stress-test count, not 48 independent confirmations.

![Corrected robustness grid](reports/figures/a6_robustness.png)

## Identification and clipping

| Scenario | Policy | Median raw σ estimate | Mean clipped σ quote blocks (/800) | Mean unidentified update blocks (/799) |
|---|---|---:|---:|---:|
| S0 | B4 | 2.00 | 0.00 | 284.26 |
| S0 | B5 | 2.00 | 0.01 | 301.79 |
| S2 | B4 | 2.05 | 0.00 | 280.47 |
| S2 | B5 | 2.20 | 0.01 | 300.74 |
| S7 | B4 | 18.99 | 774.21 | 131.93 |
| S7 | B5 | 18.54 | 761.98 | 260.92 |
| S7p | B4 | 19.02 | 774.21 | 131.93 |
| S7p | B5 | 18.59 | 762.10 | 260.08 |

S7 truth is σ=2; S7p changes between 2 and 3. The noisy observed differences inflate variance;
clipping at σ=8 is frequent. The original volatility model was intentionally retained in A6, so no claim of
successful noise-aware estimation is warranted. The fill-side covariance correction and rank safeguard
do not resolve all weak-identification problems; fallback variances are heuristic.

## Validation and reproducibility

Inventory-bounded GLFT (Q=10), with suspension and liquidation disabled: simulated CE=63.945, analytic CE=64.128 (0.286% gap).
With the common risk layer enabled, that analytic optimum is not the evaluation target.
The B2/B3 ranking reversal is explained by suspension in a controlled diagnostic.
See `results/validation/a6_stateful.json` and [AUDIT.md](AUDIT.md).

Machine-readable sources: `results/a6/manifest.json`, `summary.json`, `hypotheses.json`,
`comparisons_exploratory.json`, `robustness.json`. Full simulated path arrays remain local/ignored.
The previous convergence and ablation figures describe legacy controllers, not the A6 controller.
