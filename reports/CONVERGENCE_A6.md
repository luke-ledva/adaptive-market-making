# A6 time-resolution diagnostic

Exploratory post-evaluation numerical check; fresh seed 843063, 2,000 paths per policy, common random numbers within each resolution. No tuning, no changes to the main evaluation. Physical quote cadence, estimator half-lives and suspension duration are held fixed. Across different grids the random draws are not coupled.

| dt | Scenario | B5 − B4 (95% interval) | B5 − B3 (95% interval) |
|---:|---|---:|---:|
| 0.0001250 | S0 | +6.86 [+5.38, +8.53] | -2.62 [-4.07, -1.17] |
| 0.0001250 | S2 | +7.05 [+5.46, +8.91] | -2.18 [-3.71, -0.70] |
| 0.0002500 | S0 | +7.46 [+5.91, +9.16] | -3.28 [-4.47, -2.11] |
| 0.0002500 | S2 | +7.46 [+5.77, +9.19] | -2.53 [-3.80, -1.29] |
| 0.0000625 | S0 | +6.54 [+5.09, +7.95] | -3.79 [-5.22, -2.36] |
| 0.0000625 | S2 | +7.07 [+5.56, +8.61] | -2.30 [-3.84, -0.81] |

All six comparisons favor uncertainty-aware B5 over naive B4 and favor static GLFT B3 over B5; all corresponding paired percentile intervals exclude zero. B5−B4 ranges from +6.54 to +7.46. The B5−B3 stationary point estimate varies from −2.62 to −3.79, so exact convergence of the effect magnitudes is not established. These are related diagnostic runs, not six independent confirmations. No claims are made about untested scenarios or about the static B2 comparison in this diagnostic.

Reproduce: `.venv/bin/python scripts/resolution_check_a6.py` from the repository root. Machine-readable results: `results/resolution/a6_resolution.json`. The primary A6 model results are unchanged.
