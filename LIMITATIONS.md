> **A6 update:** Corrected results are in `RESULTS.md`. The covariance scaling defect and structural rank check were corrected; narrow quote exposure, grid truncation, heuristic fallback uncertainty, noise-contaminated volatility, and absence of observed execution evidence remain. The original convergence and ablations are legacy results, not validation of amended adaptive-controller differences. Both research evaluations were observed; A6 is an amended experiment, not a fresh blind hypothesis test.

# Limitations

Read these before any result in RESULTS.md. They are material to the interpretation.

## Scope not completed

- **Phase 5, empirical calibration, is not done.** The simulator's parameters are the nominal values (σ = 2, A = 140,
  k = 1.5), not estimated from the Kraken recordings. DATA_FEASIBILITY.md found that the recordings support calibration of
  midprice volatility, spread, trade rate and size, and imbalance, but not own-order fill intensity or queue position.
  Calibration needs a chronological calibration/evaluation split that has not been built. Every result is therefore a
  model-based result. It says nothing about any exchange without calibration.
- **Phase 8, the interactive dashboard, is not built.** The Makefile target says so.
- **Phase 11, an independent adversarial audit by a separate reviewer, is not done.** AUDIT.md records a self-audit and a
  clean-environment reproduction of the tests. It is not a substitute for an independent review.
- **Ablations (Phase 4) are limited.** Only one exploratory ablation was run: volatility adaptation alone, with A and k
  held nominal (`results/v/ablation_sigma_only.json`). The shrinkage-off, change-detector-off and oracle-estimator
  variants of B5 were not run.

## Model limitations

- **The fill model is a Poisson intensity with exponential decay in distance, fixed across time within a scenario.** Real
  queue position, latency and adverse selection beyond the mid jump of S5 are not modelled.
- **Adverse selection (S5, S6) is a fixed mid jump of η = 0.2 per fill.** This is a stylised mechanism, not an estimate.
- **The inventory bound withdraws quotes. Suspension follows DESIGN §7.5.** Controllers never breach the bound by
  construction, so this is reported as zero violations and is not tested.
- **Liquidation at the mid with a linear cost (c_liq = 0.05 per unit) is a stylised assumption.**

## Estimation limitations

- **Fill-intensity identification is weak under the controllers' own quoting.** The likelihood identifies `log A − k δ`
  well but `A` and `k` only weakly, because the quoted distance varies little. The fitted surface has a ridge. The
  estimator reports these cases as unidentified. This is the main reason B4 underperforms; see RESULTS.md.
- **The change detector responds slowly to the S2 volatility jump at the frozen settings.** The change-point probability
  rises only a little after the jump (mean about 0.05 to 0.15). Strong detections are rare. H5a was therefore not
  supported. A faster detector (shorter expected run length, different hyperparameters) was not tuned on set D, because
  the tuning grid was fixed before tuning started.
- **Under sparse, noisy observation (S7, S7p), the pre-registered variance formula ignores the observation noise.** Both
  B4 and B5 use a volatility estimate that the noise biases strongly (the estimate reached about 17 in some runs). B5 then
  trusts it. H3 is supported, but both adaptive policies are poor in S7 in absolute terms. The result is a finding about
  the pre-registered design, not a claim that B5 handles noisy observation well.
- **The selected B5 configuration sits at the edge of its tuning grid** (shrinkage c = 1.0, the largest value tested).
  The grid did not explore larger c, so the selection may not be the optimum of the design.

## Benchmark limitations

- **B3 (exact GLFT) is optimal for the CARA certainty equivalent without liquidation cost.** It is not optimal for the
  primary RA measure at c_liq = 0.05. In S0 the static Avellaneda–Stoikov quotes (B2) have a higher RA than B3 (60.8 vs
  59.7). The hypotheses compare against B3 as the pre-registered reference, and this comparison is reported as a finding,
  not corrected.
- **B6 (oracle) is informational.** It uses the true current parameters and no future information, but it is not an upper
  bound for any controller in a nonstationary environment, since it is not the optimal policy for the full problem.

## Statistical limitations

- **Bootstrap intervals assume the paths are independent draws of the scenario.** They are paired by path index. The
  bootstrap was not checked for coverage on a known difference, which DESIGN §8.3 asks for. This is a gap.
- **The H6 robustness grid uses the same 5,000 locked paths for each cell.** Cells are not independent of each other, so
  the sign-test p-value is an approximation.
- **Multiple testing is controlled only over the nine primary tests.** Exploratory results (ablation, resolution checks,
  parameter sensitivity) are not corrected and must be read as exploratory.
- **Parameter sensitivity over γ, c_liq and η (DESIGN §7.4) was not run.**

## Numerical limitations

- **Discretisation bias is first order in dt.** At the primary resolution the GLFT certainty equivalent is 0.32% below the
  analytic value. This is within the 0.5% criterion but not within 3 standard errors. See reports/CONVERGENCE.md.
- **The resolution checks use 2,000 paths per cell.** At this sample size the bootstrap intervals are wide relative to the
  changes in magnitude across resolutions.

## Added after the locked evaluation (post-run)

- **Fill-intensity estimator defect (frozen v1).** The covariance is scaled by 1/h² where it should be scaled by h², and
  the ±0.75 log-grid truncates 40–74% of paths at the edge. The locked results use v1 and are not changed. See
  `reports/ESTIMATOR_VALIDATION.md`.
- **Identification.** `(A, k)` is not separately identified when quote-distance variation is small. This is a
  mathematical limit, not an optimiser failure, and it persists after the defect is corrected.
- **Calibration.** Public recordings (about 0.7 hours, one venue) cannot estimate counterfactual fill probabilities. No
  execution claim rests on them. See `reports/CALIBRATION.md`.
- **Exploratory results.** Sensitivity to γ, c_liq and η, and the bootstrap coverage check, are single-seed exploratory
  runs with no pre-registration. The η = 0.4 setting is outside the locked grid. See `reports/B5_COMPARISON.md`.
- **No queue position, latency or own-order fills.** Competitive tools such as HftBacktest model these; this project
  does not. See `reports/COMPETITIVE_BENCHMARKING.md`.
