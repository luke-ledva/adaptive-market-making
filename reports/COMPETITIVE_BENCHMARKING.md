# Competitive benchmarking (item 5)

**Scope.** This note compares directly comparable capabilities against public projects and
papers. **No code from the projects below was run in this study.** Comparisons rest on
public documentation, README material and abstracts, and are labelled as such. Claims about
those projects should be checked against their current source before citation.

## Projects and papers reviewed

This review was updated after the A6 correction; the comparison is research scope, not relative trading performance.

**HftBacktest** (github.com/nkaz001/hftbacktest; PyPI `hftbacktest` 2.3.0)
- Rust core with Python bindings. Tick-level limit-order-book backtesting with latency
  modelling.
- Fill models include probabilistic fills on L2 data and FIFO queue-position simulation on
  L3 data.
- Requires the user's own tick data. Does not ship market data.
- Closest to this project's execution realism. It models queue position and latency, which
  this project does not.

**market-maker-rs** (github.com/joaquinbejar/market-maker-rs)
- Rust implementation of Avellaneda–Stoikov and GLFT (finite-horizon and closed form),
  with adaptive spread, order-book features, risk controls, backtesting and an RL interface.
- Overlaps both the analytic model and some adaptive functionality; the A6 research question is
  uncertainty and identification, not claiming to be the first adaptive market-making system.

**ABIDES** (Byrd, Hybinette, Balch; arXiv:1904.12066; ACM DOI 10.1145/3384441.3395986;
github.com/abides-sim/abides)
- Agent-based discrete-event market simulator with many interacting agents, exchange
  messaging and latency.
- Suited to studying market-level dynamics with heterogeneous agents. It is not designed
  around a single market maker's parameter estimation.
- Forks and derivatives exist (e.g. github.com/GabrieleDiCorato/abides-ng); their status
  was not verified.

**Adaptive market-making research (arXiv)**
- arXiv:2409.02025: regret from learning the order-arrival parameter κ in an ergodic
  Avellaneda–Stoikov setting. Closest published analogue to learning fill intensity online.
- arXiv:1902.01157: market making under partial information with a hidden Markov regime.
  Relevant to regime-aware control.
- arXiv:2407.17393: competition-aware fill model.
- Other adaptive Avellaneda–Stoikov-type regime papers were found; the identifiers and dates
  reported by the search tool were not all verified and are not cited here.

## Directly comparable capabilities

| Capability | This project | HftBacktest | ABIDES | Learning-κ literature |
|---|---|---|---|---|
| Closed-form benchmark (GLFT, A–S) with analytic validation | Yes, with analytic convergence study | Not the focus | Not the focus | Yes (A–S) |
| Pre-registered design, frozen configuration, locked final set | Initial frozen design; audit-amended A6 evaluated on a new seed (not blind) | Not documented as such | Not documented as such | Varies |
| Common random numbers and paired bootstrap | Yes | Not documented as such | Not documented | Varies |
| Online estimation of fill intensity with identification diagnostics | Yes (A6 corrected; weak identification remains) | Not a built-in estimator | Not a built-in estimator | Yes |
| Queue position and latency | **No** | Yes | Yes (latency) | No |
| Real-data fill calibration | **No** (recordings do not contain own fills) | Supports user data | Synthetic | Varies |
| Multi-agent market dynamics | No | No | Yes | No |
| Regime detection (Bayesian change-point) | Yes (BOCPD) | No | No | Yes (HMM variants) |

## Defensible differentiating contribution

The combination emphasized in this project (not a claim of literature-wide novelty):

1. A pre-registered evaluation protocol with a frozen specification, an original locked evaluation, its audited correction on a new seed, and a documented amendment trail.
2. Paired, common-random-number comparisons of controllers across scenarios, with
   bootstrap inference and multiple-testing control.
3. Analytic validation of the benchmark dynamics, with a stated convergence order.
4. Explicit identification diagnostics for the fill estimator, and disclosure of the defects
   found in it.

What it does not offer, and should not be presented as offering: queue-position or latency
realism, order-book reconstruction, or any calibrated claim about fill probabilities from
real execution.

## Honest positioning

For a practitioner needing realistic execution simulation, HftBacktest is the more
appropriate tool. For market-level agent interaction, ABIDES is. This project is a controlled
testbed for whether an uncertainty-aware controller changes risk-adjusted outcomes relative
to fixed-parameter models, under a stated and pre-registered design.

In the corrected A6 evaluation (`RESULTS.md`), uncertainty-aware B5 exceeds naive B4 in eight of eight primary
scenarios and 48/48 related fixed-grid cells, but loses to static B2 in all eight and static B3 in seven.
The sole B3 win is a noisy-observation scenario with frequent clipping, not evidence of reliable regime inference.
The earlier comparison report is legacy and does not support claims about A6.
