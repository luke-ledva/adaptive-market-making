# Architecture

The system is a closed feedback loop. The controller observes, estimates, decides under risk limits, and the market
responds. Six components are kept separate, each with a narrow interface, so that a component can be tested, replaced or
ablated without touching the others.

```mermaid
flowchart LR
    subgraph Market["1. Market environment (true state, hidden)"]
        E[Simulator step:<br/>midprice, fills, adverse selection]
    end
    subgraph Obs["2. Observation layer"]
        O[Noisy/sparse mid<br/>own fills, own inventory]
    end
    subgraph Est["3. State & parameter estimator"]
        P[Point estimates<br/>σ̂, Â, k̂ with uncertainty]
        C[Change detector<br/>run-length posterior]
        S[Shrinkage toward nominal θ₀]
    end
    subgraph Ctl["4. Decision controller"]
        Q[GLFT quote solver<br/>on θ̃]
    end
    subgraph Risk["5. Risk layer"]
        R[Inventory cap, suspension,<br/>quote rate limit]
    end
    subgraph Eval["6. Evaluation & monitoring"]
        M[Metrics, paired CRN comparisons,<br/>control diagnostics]
    end
    E -- "true state (hidden)" --> E
    E --> O
    O --> P
    O --> C
    P --> S
    C --> S
    S --> Q
    Q --> R
    R -- "quotes (δᵇ, δᵃ)" --> E
    E -- "fills, mid" --> M
    R -- "decisions" --> M
```

## Information boundaries

The three objects of DESIGN.md section 3 map to separate types, so that an accidental leak is a type error rather than a
silent bug:

| Object | Type | Produced by | Read by |
|---|---|---|---|
| True state | `TrueState` (σ, A, k, μ, regime, S) | `market.environment` | `market.environment`, `oracle` policy, metrics (labelled) |
| Observation | `Observation` (noisy mid, fills, own inventory and cash, step index) | `market.observation` | `estimation.*`, `policies.*` |
| Estimate | `Estimate` (θ̂, θ̃, uncertainty, change probability) | `estimation.*` | `policies.*`, diagnostics |

Policies receive an `Observation` and an `Estimate`. Only the `oracle` policy is given a `TrueState`, and this is enforced
by its constructor signature (it is the only policy whose `decide` accepts `TrueState`). A test checks that no other policy
imports from `market.environment`.

## Components and modules

| # | Component | Module | Responsibility | Reused? |
|---|---|---|---|---|
| 1 | Market environment | `src/amm/market/` | Midprice dynamics, scenario schedules (σ_t, A_t, k_t, μ_t), fills, adverse-selection jumps, terminal liquidation. | Model formulas reused from `market-making-simulator` (MIT, attributed). Event loop is new. |
| 2 | Observation layer | `src/amm/observation/` | Noisy and sparse midprice sampling, fill reports, censoring of unobserved information. | New. |
| 3 | Estimator | `src/amm/estimation/` | Volatility EWMA, weighted Bernoulli MLE for (log A, k), uncertainty, shrinkage, change detector. | New. Change detector follows Adams & MacKay (2007). |
| 4 | Controller | `src/amm/policies/` | Benchmarks B1–B3, B4 (simple adaptive), B5 (proposed), B6 (oracle). GLFT solver and AS formulas. | GLFT and AS formulas reused and cross-checked against the existing simulator. |
| 5 | Risk layer | `src/amm/risk/` | Inventory cap, quote withdrawal at the limit, drawdown suspension, rate limit. Shared by all policies. | New. |
| 6 | Evaluation | `src/amm/evaluation/` | Financial and control metrics, paired bootstrap, BH correction, scenario-set handling. | Metric definitions reused from `market-making-simulator` (CE, bootstrap SE). |

Supporting packages:

- `src/amm/config/`: typed configuration (dataclasses loaded from YAML in `configs/`), configuration hashing.
- `src/amm/rng/`: seed management. Each path has seed `base + index`; each stream (price, fills, observation noise) has its own
  generator derived from the path seed, so adding a policy does not change the random numbers seen by the others.
- `src/amm/experiments/`: orchestration (scenario × policy × seed set), output writers, the final-run guard that refuses to
  overwrite `results/final/`.
- `src/amm/viz/` and `dashboard/`: plotting and the interactive dashboard (later milestone).

## Simulation loop (one path, one policy)

```
for k in 0..N-1:                       # t_k = k·dt
    obs  <- observe(true state at t_k) # noisy mid if sample step, own fills so far
    est  <- estimator.update(obs)      # uses data up to t_{k-1} (causal)
    quotes <- policy.decide(obs, est)  # δᵇ, δᵃ (risk layer applied)
    # market step: the same exogenous draws for every policy (common random numbers)
    S_{k+1} <- S_k + μ dt + σ_k √dt · Z_k
    fill_b <- U^b_k < 1 − exp(−A_k e^(−k_k δᵇ) dt)
    fill_a <- U^a_k < 1 − exp(−A_k e^(−k_k δᵃ) dt)
    apply fills (inventory, cash); apply adverse-selection jump if a fill occurred
terminal: liquidate at mid with cost c_liq·|q_T|; compute PnL
```

Policies differ only in `decide`. The price path and uniforms are shared, so each policy's fill decisions use the same random
numbers, and differences between policies come from their quotes rather than from different draws.

## Determinism and reproducibility

- Every run is determined by (configuration hash, seed set, code commit). `results/` records all three.
- Random streams are derived per path and per purpose (section above), so results are independent of policy order and of
  parallelism.
- Floating-point outputs are compared within tolerances in tests; RESULTS.md reports the commit.
- The final evaluation writes once to `results/final/` and records a checksum of every output file.

## Performance

The GLFT solution depends on the controller's current parameters, so a solver call cannot be shared across paths unless
the parameters coincide. The design uses a quantised cache (1% grid in log-parameters) and recomputes the solution only when
the grid cell changes. Costs are measured and reported (not assumed). Numba or other compiled code is considered only if
profiling shows that the loop is the bottleneck. This is a Phase 7 decision, not a Milestone 1 one.

## Interfaces (sketch)

```python
class Policy(Protocol):
    name: str
    def decide(self, obs: Observation, est: Estimate, risk: RiskState) -> Quotes: ...

class OraclePolicy:                     # the only policy allowed to see the true state
    def decide(self, obs: Observation, truth: TrueState, risk: RiskState) -> Quotes: ...

class Estimator(Protocol):
    def update(self, obs: Observation) -> Estimate: ...
```

Types are checked with mypy in strict mode for `src/`. Public functions have docstrings that state their causal assumptions.

## What is not in the architecture yet

Ticks, fees and latency (Phase 1 extension); queue position (not modelled, not claimed); live data (not used); dashboard
(Phase 8); compiled kernels (only if profiling shows a need).
