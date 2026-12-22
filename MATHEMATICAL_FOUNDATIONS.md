# Mathematical foundations

This document states the mathematics the code implements. Each item names the function that implements it. Results and
interpretation are in RESULTS.md; design rules are in DESIGN.md.

## 1. Market model

Midprice `S_t`, time-to-go `τ = T − t`, horizon `T = 1`, step `Δt = dt`.

- Diffusion: `dS = μ_t dt + σ_t dW`, with `μ_t` and `σ_t` set by the scenario (`amm.scenarios`).
- Fill intensity for a quote at distance `δ` from the mid: `λ(δ) = A_t · exp(−k δ)` per unit time.
- Per step and side, a fill occurs with probability `p = 1 − exp(−λ(δ) Δt)` (`amm.engine`). At most one fill per side per
  step.
- Adverse selection (S5, S6): on a bid fill the mid moves by `−η`, on an ask fill by `+η`.

Wealth: `X` is cash, `q` is inventory. A bid fill at offset `δ_b` changes `X ← X − (S − δ_b)` and `q ← q + 1`; an ask
fill changes `X ← X + (S + δ_a)` and `q ← q − 1`. Terminal wealth after liquidation is
`W_T = X_T + q_T S_T − c_liq |q_T|`, and `PnL = W_T` since the start wealth is zero.

## 2. Analytic benchmarks

**Symmetric quotes (B1).** A fixed half-spread `δ* = (1/γ) ln(1 + γ/k)` on both sides. The expected profit under the
continuous-time model is `2 λ(δ*) δ* T` with `λ(δ*) = A exp(−k δ*)`. At γ = 0.1, k = 1.5, A = 140, T = 1 this is 68.635
(`symmetric_depth`, tests/test_glft.py). The exact discrete-time value is `2 δ* N p` with `N = T/Δt` and
`p = 1 − exp(−λ Δt)`, which is the benchmark for the uncapped simulation (tests/test_simulate.py).

**Avellaneda–Stoikov (B2).** Reservation price `r(s, q, τ) = s − q γ σ² τ`. Spread `γ σ² τ + (2/γ) ln(1 + γ/k)`. Offsets
from the mid: bid `half + q γ σ² τ`, ask `half − q γ σ² τ`, where `half` is half the spread (`as_offsets`).

**Exact GLFT (B3, B6).** Under inventory bound `|q| ≤ Q`, let `α = k γ σ² / 2` and `η = A (1 + γ/k)^{−(1 + k/γ)}`. Define
the tridiagonal matrix `M` on `q ∈ {−Q, …, Q}` with `M_qq = α q²` and `M_{q,q±1} = −η`. Let `w(τ) = exp(−M τ) 1`. Then the
optimal offsets are

    δ_b(q) = (1/k) ln(w_q / w_{q+1}) + (1/γ) ln(1 + γ/k),
    δ_a(q) = (1/k) ln(w_q / w_{q−1}) + (1/γ) ln(1 + γ/k),

with the bid withdrawn at `q = Q` and the ask at `q = −Q`. The analytic certainty equivalent at `q = 0`, `τ = T` is
`CE* = (1/k) ln w_0(T)` (`glft_value_ce`). The matrix exponential is computed from the symmetric eigendecomposition,
checked against `scipy.linalg.expm` in tests/test_glft.py. `glft_offsets_batch` solves many parameter sets at once and is
checked against the single-parameter solver.

## 3. Performance measures

- Certainty equivalent: `CE_γ = −(1/γ) ln E[exp(−γ PnL)]`. Estimated with a log-sum-exp shift (`certainty_equivalent`).
- Delta-method standard error (amendment A3): with `w = exp(−γ PnL)` and `m = mean(w)`,
  `SE(CE) ≈ (1/γ) · sqrt(Var(w)/n) / m` (`certainty_equivalent_se`). Verified against a path bootstrap in
  tests/test_ce_se.py.
- Risk-adjusted P&L (primary outcome): `RA = mean(PnL) − (γ/2) Var(PnL)`.
- Expected shortfall at level `a`: mean of the worst `a` fraction of PnL (`expected_shortfall`).
- Paired bootstrap: resample path indices jointly for two policies and recompute the statistic (`paired_index_bootstrap`).

## 4. Estimators (B4, B5)

**Quote blocks.** Estimates update every `R_q` steps. Within a block the quoted distance on each side is fixed, so the
Bernoulli trials of one side share a success probability. The likelihood of a block with `n` trials and `y` fills is
exact in closed form:

    ℓ = y log(1 − e^{−u}) − (n − y) u,   u = A e^{−k δ} Δt.

**Forgetting.** The accumulated log-likelihood surface on a grid over `(log A, log k)` is `S ← ρ_b S + ℓ` per block,
with `ρ_b = 2^{−R_q/H_fill}` for a half-life `H_fill` in steps (`block_loglik`).

**Maximisation.** The grid maximum is refined by a quadratic fit to the 3 × 3 neighbourhood. The observed information is
the negative Hessian of that fit. The covariance is its inverse. A non-positive-definite information, or a maximum on the
grid edge, is flagged as unidentified (`fit_surface`).

**Volatility.** An exponentially weighted average of realised variance rates `v_b`, with block retention `λ_v =
2^{−R_q/H_vol}`: `σ̂² ← λ_v σ̂² + (1 − λ_v) v_b`. Under the Gaussian approximation the uncertainty of `log σ̂` is
`Var(log σ̂) ≈ 1/(2 n_eff)`, with `n_eff = (1 + λ_v)/(1 − λ_v)` (design section 5.2).

## 5. Shrinkage (B5)

For a parameter `θ̂` with estimated variance `s²`, nominal value `θ₀` and prior sd `τ = c |θ₀|`:

    w = τ² / (τ² + s²),    θ̃ = w θ̂ + (1 − w) θ₀.

This is the normal-normal posterior mean. For `k` the shrinkage is applied in levels with `Var(k̂) = k̂² Var(log k̂)`.

## 6. Change detection (B5)

Adams–MacKay Bayesian online change-point detection on the block observation `z_b = log(v_b / σ̂²_prev)`. Each run
length `r` carries Normal-Gamma parameters `(μ_r, κ_r, α_r, β_r)`. The predictive is a Student-t with `2α` degrees of
freedom, location `μ`, and scale `sqrt(β(κ + 1)/(ακ))` (`normal_gamma_predictive`). The hazard is constant at `h = 1/H`.
The run-length posterior is truncated at `R_max = 40` blocks and renormalised. The change probability is the posterior
mass on run lengths below `W = 5` blocks, i.e. 50 steps. Strong evidence (`p ≥ τ_hi`) resets the volatility estimate to
the current block, trusts σ fully and halves the fill memory. Uncertain evidence (`τ_lo ≤ p < τ_hi`) applies the spread
floor `(1/γ) ln(1 + γ/k0)`.

## 7. Hypothesis tests

Each test is one-sided at α = 0.05 unless the design says otherwise. Multiple testing across the nine primary tests uses
Benjamini–Hochberg (`bh_adjust`). The sign test for the robustness grid uses the exact binomial (`sign_test_p`).
