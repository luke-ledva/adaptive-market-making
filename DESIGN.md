# Design: adaptive market-making control

Status: **design v1, frozen before any experiment in this repository.** Changes after this point are recorded as dated
amendments at the end of this file, with the reason. Hyperparameters are tuned only on development seeds (section 9).

## 1. Research questions

1. **RQ1.** Can an adaptive controller detect changes in market conditions and update its assumptions well enough to improve
   risk-adjusted market-making performance compared with fixed-parameter models?
2. **RQ2.** Does explicit uncertainty handling add value beyond a simple adaptive controller, particularly under noisy or
   sparse observations?
3. **RQ3.** Which components of the proposed controller contribute to performance (Phase 4)?

Each question is answered by the hypotheses in section 6. Negative results are reported as such.

## 2. Market model (Milestone 1, tractable environment)

Time runs over [0, T] with T = 1 and steps of length dt = 0.001 (1,000 steps). The parameters are those of the original
Avellaneda–Stoikov paper, as used in the existing `market-making-simulator`: S₀ = 100, σ = 2, A = 140, k = 1.5.

- **Midprice:** dS_t = μ_t dt + σ_t dW_t (arithmetic). Base scenario: μ = 0, σ constant.
- **Fills:** a quote at distance δ from the mid on one side is hit with intensity λ(δ) = A·exp(−kδ). Over one step the
  probability of at least one fill on that side is p = 1 − exp(−λ(δ)·dt). At most one fill per side per step. This replaces
  the Bernoulli approximation λ·dt used in the earlier project, which is capped at 1 and biased at coarse steps. The
  difference is negligible at dt = 0.001.
- **Inventory and cash:** a bid fill at price S − δᵇ gives q ← q + 1, X ← X − (S − δᵇ). An ask fill at S + δᵃ gives
  q ← q − 1, X ← X + (S + δᵃ). Quantities are one unit per fill.
- **Objective:** terminal wealth W_T = X_T + q_T·S_T, less a liquidation cost c_liq·|q_T| at T (c_liq = 0.05 price units,
  an input parameter, not a fitted quantity). The utility is CARA, U(w) = −exp(−γw), with γ = 0.1 for the primary analysis.
- **Inventory bound:** the controller's hard limit is |q| ≤ Q_max (Q_max = 10, see section 7.5).
- **Ticks, fees, latency:** not modelled in Milestone 1. They are scheduled for Phase 1 extensions.

**Milestone 1 validation targets** (acceptance criteria fixed now): with γ = 0.1 and dt = 0.001, the exact GLFT strategy's
simulated **certainty equivalent** CE_γ must agree with the analytic optimal certainty equivalent (1/k)·ln w₀(0) to within
3 standard errors, or within 0.5% of that value. The risk-adjusted measure RA (section 6.1) is reported alongside it.
The symmetric strategy's simulated mean profit must match its closed form 2·n·λ(δ)·dt·δ within 3 standard errors. Both are
tested in `tests/validation/`.

## 3. Information partition (binding)

Three distinct objects are kept separate in code and in the logs:

1. **True simulated state** `s_t = (S_t, σ_t, A_t, k_t, μ_t, regime_t)`. Visible only to the environment and to the oracle
   benchmark (B6), which is labelled as such everywhere.
2. **Controller observations** `o_t`. The controller sees the noisy midprice `S_t + ε_t` (observed every `m` steps, with
   `ε_t ~ N(0, σ_obs²)`), its own quotes, its own fills, and its own inventory and cash. It does not see future prices,
   future regimes, or other participants' orders. It does not see the true (σ, A, k).
3. **Controller estimates** `θ̂_t` and uncertainties. These are functions of `o_{1:t}` only.

Every estimator is causal: the decision at step t uses observations up to t − 1 (quotes are set before the step's price
move and fills are realised).

## 4. Controllers

| ID | Name | Information used | Quote rule |
|---|---|---|---|
| B1 | Symmetric fixed spread | none | Fixed distance δ* = (1/γ)·ln(1 + γ/k) on both sides, no skew. |
| B2 | Static Avellaneda–Stoikov | nominal θ₀ | AS reservation price and spread, θ₀. |
| B3 | Static GLFT (exact) | nominal θ₀ | Exact finite-horizon GLFT quotes, θ₀. Optimal under the model's assumptions with θ₀. |
| B4 | Simple adaptive | observations | Point estimates θ̂ from exponentially weighted estimators, fed into GLFT exact. No uncertainty handling, no change detection. |
| B5 | **Proposed: uncertainty-aware adaptive** | observations | Point estimates θ̂ shrunk toward θ₀ by their uncertainty, with change detection gating the adaptation (section 5). GLFT exact on the shrunk estimates. |
| B6 | Oracle (informational) | true θ_t at time t, no future | GLFT exact on the true current (σ_t, A_t, k_t). Not a claim of optimality in nonstationary environments. |

All controllers share the same risk layer (section 7.5), the same execution simulator, and the same starting capital,
horizon, inventory limit and liquidation rule.

**Nominal θ₀.** The parameters of the stationary base scenario (σ = 2, A = 140, k = 1.5). B2 and B3 are given these exactly,
so they are optimal in S0 and stale in every nonstationary scenario. This is intended: the comparison asks how the
controllers behave once their assumptions fail.

## 5. The proposed controller (B5)

### 5.1 Estimators (shared point estimates with B4)

- **Volatility.** Exponentially weighted mean of squared observed midprice increments, scaled by 1/Δt_obs:
  `σ̂²_t = (1 − β)·σ̂²_{t−1} + β·(ΔS_t²/Δt_obs)` with half-life β set in validation. The naive estimator is used
  deliberately (noise bias included), so that B5 and B4 differ only in the uncertainty mechanism (RQ2).
- **Fill intensity (A, k).** Each step with a quote at distance δ on one side is a Bernoulli trial with success
  probability `p(δ; A, k) = 1 − exp(−A·e^(−kδ)·dt)` and outcome y ∈ {0, 1}. The estimate maximises the forgetting-weighted
  log-likelihood `Σ_s ρ^(t−s)·[y_s log p_s + (1 − y_s) log(1 − p_s)]` over (log A, k), with forgetting factor ρ set in
  validation. Only trials actually made by the controller enter the likelihood, so the estimate depends on its own
  quoting exposure, not on a hypothetical opportunity set. Identification of k requires variation in quoted distance; the
  condition number of the observed information is recorded, and estimates with condition number above 10⁴ are flagged
  as unidentified.

### 5.2 Uncertainty of each estimate

- Effective sample size `n_eff = (Σ w_s)² / Σ w_s²` with weights `w_s = ρ^(t−s)`.
- Approximate variance of σ̂²: `Var(σ̂²) ≈ 2·σ̂⁴/n_eff`. Variances of log A and k come from the inverse observed information
  of the weighted likelihood.

### 5.3 Shrinkage toward the nominal values

For each parameter j ∈ {log σ, log A, k}, with nominal value θ₀ⱼ and prior standard deviation τⱼ = c·|θ₀ⱼ| (c set in
validation from {0.25, 0.5, 1.0}):

    w_j = τⱼ² / (τⱼ² + sⱼ²),      θ̃ⱼ = w_j·θ̂ⱼ + (1 − w_j)·θ₀ⱼ

where sⱼ² is the estimated variance of θ̂ⱼ. Sparse, noisy estimates therefore move little away from θ₀; precise estimates are
used nearly as they are. This is the normal-normal posterior mean under a conservative prior, not a new method.

### 5.4 Change detection and gated adaptation

A Bayesian online change-point detector (Adams and MacKay, 2007) runs on the log of standardised squared increments
`z_t = log(ΔS_t²/(Δt_obs·σ̂²_{t−1}))`, with a Normal-Gamma conjugate model and a constant hazard h = 1/H (expected run length H,
set in validation). Let `p_t` be the posterior probability that a change occurred within the last W steps (W = 50 steps,
fixed).

The response depends on the strength of evidence:

- **Strong change, p_t ≥ τ_hi:** reset the volatility estimator to short memory (half-life β_fast, fixed) and set the
  shrinkage weight for σ to 1, so the estimate is trusted. Fill-intensity memory is shortened by the same factor.
- **Uncertain change, τ_lo ≤ p_t < τ_hi:** keep the shrinkage of section 5.3 and do not shorten memory. Quote
  conservatively: the spread is not narrowed below the baseline GLFT spread at θ₀ (a floor on the half-spread).
- **No change, p_t < τ_lo:** ordinary shrinkage and ordinary memory.

τ_lo and τ_hi are set in validation, with τ_lo < τ_hi. The distinction between strong and uncertain evidence is the core
of RQ2.

### 5.5 Quote computation

Given θ̃_t, the controller computes the exact GLFT quotes with inventory bound Q_max. The finite-horizon system depends on
θ̃, so the solution is cached on a grid of θ̃ (log-space quantisation at 1%) and recomputed only when the grid cell changes.
The quotes are re-evaluated every R_q = 10 steps (a rate limit that also bounds quote oscillation). Between updates the
quotes stay fixed.

## 6. Hypotheses, outcomes and tests

### 6.1 Primary outcome

The **primary outcome** is the risk-adjusted P&L of the terminal wealth at γ = 0.1:

    RA = mean(PnL) − (γ/2)·Var(PnL),     PnL = W_T − W_0.

This is the same objective used in the existing `market-making-simulator`, so results are comparable across the two projects.
The certainty equivalent CE_γ = −(1/γ)·ln E[exp(−γ·PnL)] is reported as a secondary measure. The reason RA is primary is
that CE_γ is dominated by a few bad paths at this γ and sample size (see the earlier project's note on this).

### 6.2 Paired comparison

All policies in a scenario share the same exogenous random numbers: the same Brownian increments, the same fill uniforms
per side per step, and the same observation noise (common random numbers). Each policy's fill events are compared with
its own fill probabilities. Paired differences are formed per path index. Confidence intervals come from a paired bootstrap
over path indices (B = 2,000, seed fixed), so the CI reflects paired variation, not independent samples.

### 6.3 Hypotheses

Effect sizes are relative to |RA| of the reference policy in the same scenario. "Meaningful" thresholds are fixed here.

| ID | Statement | Scenario(s) | Comparison | Test | Support requires |
|---|---|---|---|---|---|
| **H1** Stationary efficiency | B5 does not materially underperform B3 when markets are stationary | S0 | RA(B5) − RA(B3) | Non-inferiority, margin δ = 2% of \|RA(B3)\| | Lower 95% CI bound > −δ |
| **H2** Adaptation value | Adaptive B4 beats static B3 when parameters change | S2, S3 | RA(B4) − RA(B3) | One-sided, α = 0.05 | Mean difference > 0 and CI lower bound > 0 (per scenario); effect ≥ 1% of \|RA(B3)\| |
| **H3** Uncertainty awareness | B5 beats B4 under noisy or sparse observations | S7 (stationary, noisy/sparse), S7' (abrupt, noisy/sparse) | RA(B5) − RA(B4) | One-sided, α = 0.05 | As H2; effect ≥ 1% of \|RA(B4)\| |
| **H4** Risk control | B5 has lower tail loss than B4 under combined stress | S6 | ES₅%(B5) − ES₅%(B4), where ES₅% is the mean of the worst 5% of PnL | One-sided, α = 0.05 | Mean difference > 0 (less negative tail) and CI lower bound > 0 |
| **H5** Adaptation speed | After an abrupt change, B5 recovers faster than B4 without excessive false alarms | S2 (recovery); S0 (false alarms) | Median recovery steps; false detections per 1,000 steps | Recovery: paired difference, one-sided. False alarms: rate ≤ 1 per 1,000 steps in S0 | Recovery faster by at least 20 steps; false-alarm rate within limit |
| **H6** Robustness | B5's advantage over B4 survives reasonable perturbations | Perturbation grid (section 8.3) | Sign of RA(B5) − RA(B4) across grid cells | Fraction of cells with positive difference | ≥ 75% of cells positive; median difference > 0 |

**Multiple testing.** The primary tests are H1 (1 test), H2 (2), H3 (2), H4 (1), H5 (2) and H6 (1): nine in total. These are
corrected with Benjamini–Hochberg at q = 0.05. Ablations (Phase 4), oracle comparisons, γ sensitivity and parameter sensitivity
are **exploratory** and are not in this family.

### 6.4 Exploratory outcomes (reported, not confirmatory)

Maximum drawdown; expected shortfall at 1%; inventory exposure (mean |q|); fills per day; liquidation cost; adverse-selection
cost after fills (mean mid move against the controller over the 10 steps after a fill); quote oscillation (mean |Δδ| per update);
estimator error (relative RMSE of σ̃, log-error of Ã, k̃); estimator convergence; sensitivity to observation noise.

## 7. Scenarios and environment settings

### 7.1 Scenario families

| ID | Description | Parameters |
|---|---|---|
| S0 | Stationary base | σ = 2, A = 140, k = 1.5, no adverse selection, full observations |
| S1 | Gradual volatility drift | σ_t rises linearly from 2 to 3 over [0, T] |
| S2 | Abrupt volatility regime | σ = 2 until T/2, then σ = 3 until 0.75T, then σ = 2 |
| S3 | Liquidity shock | A = 140 until T/2, then A = 70 |
| S4 | Directional drift | μ_t = +1 on [T/2, T] (drift adds inventory risk) |
| S5 | Adverse selection | After every fill, the mid moves by η = 0.2 against the controller |
| S6 | Combined stress | S2 + S3 + S5 |
| S7 | Sparse / noisy observation | S0 or S2 with σ_obs = 0.5 and observation every m = 10 steps |

### 7.2 Scenario sets

- **Development (set D):** seeds 0–9,999 (1,000 paths per scenario and policy during tuning, see section 9).
- **Validation (set V):** seeds 10,000–19,999 (2,000 paths), used once to check the frozen configuration.
- **Locked final (set L):** seeds 20,000–39,999 (5,000 paths per scenario). Evaluated once, after the freeze, with the
  configuration hash recorded.

Seed sets are disjoint. The seed for a path is `base_seed + path_index`, so a run is reproduced by its seed set and its
configuration hash.

### 7.3 Robustness grid (H6)

Perturbations applied to the true environment (not to the controllers' nominal θ₀): σ × {0.5, 1.5}; A × {0.7, 1.3};
k × {0.7, 1.3}; σ_obs ∈ {0, 0.5, 1.0}. Eight cells per noise level, and each cell is evaluated on S0 and S2.

### 7.4 Parameter sensitivity (exploratory)

γ ∈ {0.01, 0.1, 0.5}; c_liq ∈ {0, 0.05, 0.2}; η ∈ {0, 0.2, 0.4}.

### 7.5 Risk layer (common to all controllers)

- **Inventory cap:** |q| ≤ Q_max = 10. At q = Q_max, the bid is withdrawn (and the ask at q = −Q_max), so no quote can
  breach the limit. Violations are therefore zero by construction; this is recorded and reported, not tested.
- **Suspension:** quoting is suspended on both sides if the mark-to-market P&L drops more than D_max = 5 below its running
  peak, or if |q| stays at Q_max for more than 200 steps. Quoting resumes when |q| ≤ Q_max/2 and the drawdown has recovered
  to half of D_max.
- **Terminal liquidation:** at T, the inventory is liquidated at the mid with cost c_liq·|q_T|.

## 8. Evaluation, reporting and metrics

### 8.1 Financial metrics (report all, primary is RA)

Net P&L after costs (mean, standard deviation, quantiles); RA; CE_γ; maximum drawdown (median and 95th percentile across paths);
ES at 1% and 5%; inventory exposure; fills per day; liquidation cost; adverse-selection cost after fills.

### 8.2 Control metrics

Estimator errors (relative RMSE of σ̃; log-error of Ã and k̃); adaptation delay and recovery time after abrupt changes; false
change-detection rate in S0; controller stability (fraction of divergent solutions, expected zero); inventory violations
(zero by construction); quote oscillation; sensitivity to observation noise; estimator convergence over time.

### 8.3 Statistics

Paired bootstrap CIs (section 6.2). Coverage check of the bootstrap on a simulation with known difference (a validation
test, reported in RESULTS.md). BH correction over the nine primary tests. Exploratory results are labelled as such.

## 9. Development and holdout protocol

1. **Build** (set D): implement the environment, policies and estimators; run unit and validation tests.
2. **Tune** (set D only): choose β, ρ, c, τ_lo, τ_hi, H, W, β_fast, Q_max-related settings and R_q for B4 and B5. Tuning uses
   a fixed grid, recorded in `configs/tuning_grid.yaml`. The objective for tuning is RA averaged over S0, S2 and S7, so the
   selection is not made on the primary contrasts alone; this is stated before tuning starts.
3. **Freeze:** write the configuration, its hash and the git commit into `configs/frozen.yaml`, and commit it.
4. **Validate** (set V): run every policy once in every scenario. If a result requires changing the frozen configuration,
   that is a failed validation and is reported as such, not repaired.
5. **Final** (set L): run once, with outputs written to `results/final/` and never overwritten. Any later rerun is recorded
   as an amendment with its reason, and the original is preserved.

Hypothesis outcomes are reported from set L only. Set V is reported as a consistency check.

## 10. Limitations (summary; detail in LIMITATIONS.md)

- Simulated order flow only. No queue position, tick size, latency or fees in Milestone 1.
- Fill intensity is not calibrated to the recorded data, which cannot support that estimate (DATA_FEASIBILITY.md).
- Single asset, arithmetic Brownian midprice, one unit per fill.
- The shrinkage prior and the change-detection hazard are judgement calls, fixed in validation.
- Conclusions apply to this simulation family. They do not show that any controller is investable or profitable live.

## 11. Amendments

- **A1 (validation target, before any simulation was run).** The validation target was originally written as RA against
  the analytic certainty equivalent. These are different quantities, so the target is now CE_γ against the analytic
  CE, with RA reported alongside. Reason: a like-for-like comparison. No simulation output existed when this was changed.
- **A2 (multi-resolution time grid, recorded before any main experiment; preliminary validation already run).**
  A first validation at dt = 0.001 (GLFT certainty equivalent 62.61 against analytic 64.13, a 2.4% gap; symmetric
  capped mean 64.81 against closed form 68.64) was measured before this amendment. The gap is a first-order
  discretisation effect: the GLFT CE moved 62.61 → 63.29 → 63.62 → 63.91 as dt went 0.001 → 0.0005 → 0.00025 →
  0.000125. The uncapped symmetric benchmark matches its exact discrete-time value (66.69 vs 66.84 at dt = 0.001;
  68.31 vs 68.18 at dt = 0.00025). The capped symmetric gap is a genuine inventory-bound effect, not a numerical one.
  Decisions:
  1. Multi-resolution framework. dt = 0.001 for development and debugging; dt = 0.00025 for intermediate validation;
     dt = 0.000125 for the primary final evaluation.
  2. Validation uses the unchanged pre-registered criterion (CE within 3 SE or 0.5% of the analytic value). It is
     reported at every resolution, including the failures. The criterion is not loosened.
  3. Symmetric validation uses the uncapped (Q = 200) and capped (Q = 10) variants against the exact discrete-time value
     2·δ·N·(1 − exp(−λ dt)) for the uncapped case. The capped case is reported as the bound effect, not as a test.
  4. Hypotheses, metrics and performance criteria (sections 6 and 8) are unchanged. The primary comparison remains
     at dt = 0.000125, with the grid convergence of each controller difference reported.
  The validation records are in results/validation/ and are preserved unedited; they are the record of this
  amendment, not a basis for changing any criterion.
- **A3 (certainty-equivalent uncertainty; corrects the earlier validation).** The first validation used the standard error
  of the mean P&L as the standard error of CE. That is not the right quantity: CE is a nonlinear functional of the
  sample. The uncertainty of CE is now the delta-method estimate SE(CE) ≈ (1/γ)·sqrt(Var(w)/n)/mean(w), with
  w = exp(−γ·PnL) computed after a shift by the maximum (`amm.metrics.certainty_equivalent_se`). It is tested against
  a path bootstrap (tests/test_ce_se.py). The pre-registered criterion is unchanged: agreement within 3 standard errors
  OR 0.5% of the analytic value. The 0.5% part is a relative criterion, not a statistical one, and it is applied as
  written. Both results are reported. The rerun wrote `results/validation/validation_multires_a3.json`. It used the same
  seeds, so the CE values are identical to the first run; only the standard-error fields and pass flags changed. The
  first file was overwritten by the rerun, and this note is the record of that. No decision was taken on the earlier pass flags.
  Monte Carlo uncertainty and time-discretisation bias are reported separately: the Monte Carlo SE shrinks with paths,
  while the GLFT gap shrinks with dt (first order) and does not shrink with paths. A Richardson extrapolation from the
  two finest grids (dt = 0.000125 and 0.0000625) is reported as an estimate of the continuous-time value, not as a
  replacement for the simulated result.
- **A4 (implementation of B4/B5 and the scenario engine, recorded before any adaptive result or tuning run).**
  1. Estimation runs at each quote block (every R_q = 10 steps), not every step. Within a block the quoted distance is
     fixed, so the Bernoulli trials reduce to two counts per side; this is exact, not an approximation.
  2. The fill-intensity likelihood is maximised over a 7 × 7 grid in (log A, log k), with spacing 0.25, refined by a
     quadratic fit to the 3 × 3 neighbourhood of the grid maximum. The covariance is the inverse of the fitted observed
     information. Paths whose surface has no interior maximum, or whose information is not positive definite, get a
     wide variance and are flagged.
  3. Quotes use the exact batch GLFT solution at each block. The design's 1% quantised solution cache is replaced by a
     batch eigendecomposition, which is exact and at least as fast at this path count.
  4. Stability safeguard (section 8.2). Estimates are clipped to [σ0/4, 4σ0], [A0/4, 4A0] and [k0/4, 4k0] before quoting.
     The number of blocks in which a bound-respecting bid or ask is non-finite is counted as divergence.
  5. Change detection (section 5.4). The Adams–MacKay detector runs once per quote block on z_b = log(v_b / v̂_prev),
     where v_b is the block's realised variance rate. The run-length posterior is truncated at 40 blocks. The expected
     run length H = 100 blocks is fixed and not tuned. W = 5 blocks (50 steps).
  6. Uncertain-regime spread floor (section 5.4). The floor is the symmetric depth at nominal parameters,
     (1/γ)·ln(1 + γ/k0), applied to both sides. This is an approximation to the GLFT spread at zero inventory, not a
     time-dependent floor.
  7. Strong change: the volatility estimate is reset to the current block's observed rate (short memory), σ is trusted
     fully (shrinkage weight 1), and the fill surface is multiplied by 0.5.
  8. Variance of log σ̂ uses the design's formula 2σ̂⁴/n_eff, with n_eff = (1 + λ)/(1 − λ) for the block-level EWMA. This
     formula assumes full observation. Under sparse noisy observation (S7) it ignores the observation noise, so B5 can
     trust a noisy estimate. This is kept as pre-registered and is reported as a finding about the design.
  9. Sparse noisy observation (S7, S7', robustness cells with σ_obs > 0): one noisy midprice per quote block, with
     the realised increment between two noisy observations, divided by the block length. Full observation uses the sum
     of squared per-step midprice increments in the block.
  10. Adverse selection (S5, S6) moves the midprice by η against the controller after each fill. The realised-variance
      estimate excludes the jump.
  11. Common random numbers. Draws are made in a fixed order that does not depend on the controller: midprice shocks and
      fill uniforms every step, and observation noise every block boundary.
  These implementation choices apply to every adaptive run. They were fixed before any adaptive result existed and
  before tuning. Tuning uses set D only.
- **A5 (post-run record; no simulation was rerun).** Recorded after the locked final run on set L. (a) H6, the robustness
  grid, is the ninth member of the Benjamini–Hochberg family, as section 6.3 specifies; the first hypothesis file omitted
  it and was corrected. (b) The H5b bootstrap uses one set of path-level resamples; the first file used two independent
  draws. Both files were recomputed from the saved arrays. (c) The sigma-only ablation (`estimate_fill = False`) is
  exploratory and was run on V; it is not a pre-registered test and does not change the frozen configuration. (d) The
  divergence counter is zero in every cell because the clipping safeguard of A4 prevents non-finite offsets; the number of
  blocks in which clipping was active was not recorded. (e) B2 (static Avellaneda–Stoikov) has higher RA than B3 in S0;
  B3 is optimal for CARA certainty equivalent without liquidation cost, not for RA with a liquidation charge. The
  pre-registered reference (B3) is kept.

- **A6 (post-independent-audit amendment; before amended evaluation; original locked experiment spent).**
  Preserve the original `results/l` and frozen configuration. A fresh simulation with base RNG seed 843062,
  5,000 independent vectorized paths per policy and scenario, and the same 48 perturbations uses
  `configs/frozen_a6.yaml`. No hyperparameter retuning. The original frozen settings were selected using the
  defective implementation, a limitation of this correction. `scripts/evaluate_a6.py` checkpoints each cell and
  verifies source/config hashes on resume; original raw files remain in the source repo. The A6 results are not a
  previously untouched hypothesis test: the original conclusions were already observed.
  - Correct fill covariance from grid to log-parameter units: H_grid^-1 h². Approximate the weighted-likelihood
    sandwich by multiplication with Σ w² n / Σ w n, where n counts active trials; track strong-reset weights exactly.
    This scalar assumes comparable information per trial and is not a calibrated covariance under nonstationarity.
    The existing corrected-mode fallback (squared grid half-width, not statistical variance) is retained for all
    ill-conditioned, boundary, or non-PD fits; record flags (condition > 10^4). The pre-run synthetic check
    revealed spurious local curvature for a constant quote distance. Also reject a rank-deficient exposure Gram
    matrix using the same threshold (nominal k, forgetting-weighted active quote-distance moments). This is
    a structural rank safeguard, not exact Fisher information. No wider-grid tuning.
  - Count clipping and relative excess for σ, A, k, plus unidentified blocks and non-finite active quotes on both sides.
    Sparse noisy volatility estimation remains as specified in A4; it is intentionally not corrected in A6.
  - The stateful engine offers a suspension-off flag solely for analytic validation at zero liquidation charge;
    all primary experiments preserve the common suspension and liquidation layer. Physical duration of cap
    suspension is scaled in finer-grid diagnostics. H2 effect threshold uses the same-scenario reference as §6.3.
  - The H6 fixed perturbation cells share common random numbers and are not independent Bernoulli draws; report
    the pre-specified fraction and median descriptively, with nominal sign-test p labelled invalid for inference.
    Include H6 conservatively as p=1 in the nine-entry BH family; do not infer significance from the nominal p.
    Retain the original H6 descriptive threshold. B5 vs B2/B3/B4/B6 intervals are exploratory.
