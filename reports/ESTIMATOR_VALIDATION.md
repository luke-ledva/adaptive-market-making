# Fill-intensity estimator: independent validation (item 1)

Source: `scripts/estimator_validation.py` → `results/estimator/estimator_validation.json`
Figure: `reports/figures/estimator_identification.png`

## Question

The fill-intensity estimator (B4/B5) fits `(A, k)` by a forgetting-weighted block
likelihood. An earlier maximum-likelihood cross-check appeared to "fail". Was the
failure a mathematical identification limit, an implementation defect, or an
optimiser failure?

## Model

Per block of quotes at distance δ, with `u = A·exp(−kδ)·dt`, the fill probability is
`p = 1 − exp(−u)`, so the block log-likelihood is
`y·log(−expm1(−u)) − (n−y)·u`.

Only the product structure is observed: `log A − kδ` enters the likelihood. If the
quoted distance δ barely varies, `log A` and `k` trade off along a ridge.

## Findings

### 1. Identification is a mathematical limit (not an implementation defect)

Fisher information for `(log A, k)` depends on the spread of quote distances:

| Quote-distance sd | Condition number of Fisher information | Single-path CR SE of log k |
|---|---|---|
| 0 (none) | singular | undefined |
| 0.05 | 658 | ~5.7 |
| 0.15 | 69 | ~1.9 |
| 0.40 | 10 | ~0.82 |

With no variation in quote distance, `(A, k)` is not identified at all. The direct
MLE is therefore expected to run along the ridge.

### 2. Optimiser behaviour: ridge runoff, not failure

The direct MLE (L-BFGS-B, three starts) converged in 100% of fits. However, at low and
moderate quote-distance variation 47–70% of fits ran to the parameter bounds. The profile
likelihood in `k` is almost flat (range 0.009 at low variation). This is the ridge
expressing itself, not a failure of the optimiser.

### 3. Implementation defects in the frozen estimator (v1)

The frozen v1 configuration (`grid_n=7`, `h=0.25`, `grid_variance="legacy"`) has two defects:

- **Covariance scale.** The variance is computed by dividing by `h²` where it should
  multiply by `h²`. The error is a factor of `h⁴` in the variance.
- **Grid truncation.** The ±0.75 log-grid is too narrow. 40–74% of paths had their
  surface maximum on the grid edge.
- Consequently the fallback standard error of 8.0 is reported on all paths.

The v1 result is retained for reproducibility of the locked evaluation. It is not
changed or re-tuned.

### 4. Corrected variant (v2, exploratory)

`grid_n=13`, corrected variance scale. Identified fractions by quote-distance variation:

| Variation | Identified fraction | Coverage among identified paths |
|---|---|---|
| none | 0.00 | — |
| low | 0.24 | 0.93–1.00 |
| moderate | 0.29 | 0.93–1.00 |
| high | 0.69 | 0.93–1.00 |

Coverage is near nominal only on the paths the identification flag admits. Most paths
in the low and moderate regimes are flagged as unidentified.

## Interpretation

- The identification limit is mathematical and remains after correction.
- The v1 grid and scale defects are implementation errors and are disclosed.
- B5's fill-side shrinkage was therefore operating on a defective estimator. B5 with
  σ-only adaptation (`results/v/ablation_sigma_only.json`) isolates the volatility
  channel, and the two results are reported together in `reports/B5_COMPARISON.md`.
- No locked result is altered. The defect is recorded as a deviation for the audit
  trail (see `reports/AUDIT.md`).

## What would settle the remaining question

A regime where the quote distance is deliberately varied (policy-randomised quotes) would
identify `(A, k)` directly. That is a design change for a future study and is not
evaluated here.
