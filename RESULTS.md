> **SUPERSEDED FOR B5:** These are the original locked v1 results. The independent audit found a critical covariance
> defect and a confounded sparse-volatility experiment. Do not cite B5 results as valid evidence. Amendment A6
> and the separate corrected evaluation are documented in DESIGN.md and AUDIT.md.

# Results

Locked final evaluation: seed set L (20,000 onward), 5,000 paths per scenario and policy, γ = 0.1, primary resolution
dt = 0.000125, quote interval 10 steps. Settings frozen from development seeds (configs/frozen.yaml, commit f3a13ed).
Raw outputs: `results/l/summary.json`, `results/l/hypotheses.json`, `results/l/robustness.json`.

Read LIMITATIONS.md first. Two findings are negative and one is a finding about the pre-registered design.

## 1. Summary

- **The simulator passes the pre-registered analytic criterion at the primary resolution** (0.5% branch: 0.32% gap; the
  3-SE branch is not met). See reports/CONVERGENCE.md.
- **Supported:** H1 (non-inferiority of B5 to B3 in S0), H3 (B5 beats B4 under noisy and sparse observation), H4 (B5 has a
  better tail than B4 under combined stress), H5b (false-alarm rate within limit), and H6 (B5 beats B4 in 42 of 48
  perturbation cells).
- **Not supported:** H2 (full B4 trails static B3 in S2 and S3 by 6 to 9 RA units) and H5a (B5 is not faster than B4 in
  recovery; the point estimate is one block slower).
- **The cause of B4's losses is fill-intensity estimation, not volatility.** A volatility-only ablation (A and k held
  nominal) beats static B3 in S2 (+1.0) and matches it in S0. B5's shrinkage removes most of the harm from fill-intensity
  estimation.
- **Benchmark ranking surprise:** static Avellaneda–Stoikov (B2) has higher RA than exact GLFT (B3) in S0 (60.8 vs 59.7).
  B3 is optimal for CARA certainty equivalent without liquidation cost; RA with a liquidation charge is a different
  objective. The pre-registered reference (B3) is kept.

## 2. Primary risk-adjusted P&L by scenario (L set, 5,000 paths)

| Scenario | B1 | B2 | B3 | B4 | B5 | B6 (oracle) |
|---|---|---|---|---|---|---|
| S0 stationary | 14.67 | 60.84 | 59.68 | 50.70 | 59.75 | 59.68 |
| S2 volatility jump | 10.74 | 60.52 | 55.99 | 47.41 | 57.33 | 58.04 |
| S3 liquidity shock | 19.77 | 44.89 | 44.98 | 38.46 | 45.01 | 45.35 |
| S4 drift | 13.98 | 60.82 | 59.56 | 50.51 | 59.60 | 59.56 |
| S5 adverse selection | −0.89 | 50.29 | 44.42 | 26.46 | 45.40 | 44.42 |
| S6 combined stress | 1.09 | 36.89 | 32.42 | 20.94 | 33.62 | 34.37 |
| S7 noisy, sparse | 14.67 | 60.84 | 59.68 | 57.08 | 60.70 | 59.68 |
| S7' abrupt, noisy, sparse | 10.74 | 60.52 | 55.99 | 56.92 | 60.58 | 58.04 |

Mean per-path P&L, CE and drawdown are in `results/l/summary.json`. The oracle (B6) equals B3 in S0, S4, S5, S7 because the
true parameters equal the nominal ones there, as expected.

## 3. Pre-registered hypotheses (L set)

Bootstrap: paired over path indices, 2,000 resamples. Benjamini–Hochberg over the nine primary tests (q-values in
`results/l/hypotheses.json`). p-values reported as 0 are below 0.001 at 2,000 resamples.

| ID | Scenario | Comparison | Point | 95% CI | Decision |
|---|---|---|---|---|---|
| H1 | S0 | RA(B5) − RA(B3), non-inferiority margin 2% of \|RA(B3)\| = 1.19 | +0.07 | [−0.30, +0.44] | **supported** (lower bound > −1.19) |
| H2 | S2 | RA(B4) − RA(B3) | −8.59 | [−9.56, −7.65] | **not supported** |
| H2 | S3 | RA(B4) − RA(B3) | −6.53 | [−7.03, −6.01] | **not supported** |
| H3 | S7 | RA(B5) − RA(B4) | +3.62 | [+3.45, +3.82] | **supported** |
| H3 | S7' | RA(B5) − RA(B4) | +3.66 | [+3.48, +3.87] | **supported** |
| H4 | S6 | ES5(B5) − ES5(B4) | +15.18 | [+13.01, +17.35] | **supported** |
| H5a | S2 | median recovery, B4 − B5 (steps) | −10 | [−10, 0] | **not supported** (needs ≥ +20) |
| H5b | S0 | false strong detections per 1,000 steps | 0.55 | [0.545, 0.552] | **supported** (limit 1) |
| H6 | S0, S2, 48 cells | RA(B5) − RA(B4) sign across grid | 42 / 48 positive (87.5%) | median +2.16 | **supported** (≥ 75% and median > 0) |

BH q-values were below 0.001 for every supported test, and 1.0 for the three unsupported ones.

H2 and H5a are the negative results. H2 fails because full B4 cannot estimate fill intensity well under its own quoting
(section 4). H5a fails because the volatility estimators of B4 and B5 are identical at the frozen settings apart from the strong-change
reset, so their recovery times differ by at most one block. The change detector barely responds to the jump (section 5).

## 4. Why B4 loses: fill-intensity identification

The fill-intensity surface identifies the combination `log A − k δ` well, but A and k separately only weakly, because
quoted distances vary little within a path. The surface shows a ridge. On a synthetic check with a known truth, the fit
flagged every path as unidentified, which is the intended behaviour for a ridge. A direct maximum-likelihood cross-check
on the same data did not converge reliably, so it does not independently confirm the surface fit; this is an open check.

B4 uses the grid argmax when the fit is flagged, so on the ridge its k estimate has a standard deviation of about 0.6 around
a true 1.5 in S0. This costs about 9 RA units in S0 (B4 − B3 = −9.13, CI [−10.70, −7.52] at the primary resolution).

Ablation, validation set V, 2,000 paths, exploratory (`results/v/ablation_sigma_only.json`):

| Scenario | B3 | B4 | B4, σ-only | B5 | B5, σ-only |
|---|---|---|---|---|---|
| S0 | 58.92 | 49.78 | 58.86 | 58.99 | 58.84 |
| S2 | 55.14 | 46.35 | 56.11 | 56.53 | 56.11 |
| S3 | 44.43 | 37.96 | 44.39 | 44.54 | 44.38 |

Volatility adaptation is worth about +1.0 in S2 and nothing in S0. Fill-intensity adaptation is the source of the loss, and
the shrinkage in B5 removes it. A-only or k-only adaptation was not run.

## 5. Change detection

The Bayesian change detector responds only weakly to the S2 jump: the mean change-point probability rises to about 0.05 to
0.15 and strong detections are rare. The tuning grid tested two threshold pairs, (0.1, 0.5) and (0.2, 0.8); the selected pair was the higher. The expected run
length (100 blocks) and the window (5 blocks) were fixed and not tuned. The detector's slowness is a property of these
settings, and the study does not show that change detection is ineffective in general.

The false-alarm rate in S0 is 0.55 strong detections per 1,000 steps, within the limit of 1.

## 6. Robustness (H6)

Eight perturbation combinations (σ × {0.5, 1.5}, A × {0.7, 1.3}, k × {0.7, 1.3}), three observation noise levels
(0, 0.5, 1.0), two base scenarios (S0, S2): 48 cells, 5,000 paths each. B5 beats B4 in 42 cells.

The six cells where B5 is worse all have A × 1.3 and k × 1.3 together, i.e. high fill intensity with a steeper distance
dependence. Those are the cells in which fill-intensity identification is hardest. The worst loss is −0.67 RA units, and the
best gain is +38.4.

## 7. Time-resolution robustness

Primary resolution dt = 0.000125, with two finer grids, on set V with 2,000 paths. The table in reports/CONVERGENCE.md
gives the full comparison. Summary: every sign is stable across resolution; B4 trails B3 by 9 to 10 units at each grid; B5
beats B4 by 9 to 11 units at each grid; B5 − B3 in S2 is positive at each grid (1.07, 1.38, 1.59).

## 8. Numerical uncertainty

- Monte Carlo: bootstrap intervals in every table, 5,000 paths for the locked results.
- Discretisation: 0.32% CE gap at the primary resolution, first order in dt. Controller-difference magnitudes move by
  about 10 to 15% across the three resolutions, within bootstrap intervals at 2,000 paths.
- Robustness cells use the same seed for every cell. Their sign-test p-value is approximate because cells are not
  independent.

## 9. Protocol record

- Tuning on set D: `results/tuning/tuning.json`, 28 configurations, objective mean RA over S0, S2, S7.
- Freeze: `configs/frozen.yaml`, hash 798f2aa9e28115ff71af961e81c67772c0a5d999a3d142b05b7fef5bb850f074.
- Validation on set V: `results/v/` (run once with the frozen configuration; no change followed).
- Locked final on set L: `results/l/` (run once; H6 added to the BH family after the run, with the same test definition).
  The hypothesis file was recomputed after a bootstrap-code correction to H5b; no simulation output changed.
