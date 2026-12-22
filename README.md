# Adaptive Market-Making Control System

A closed-loop study of market making. The question: can a controller detect regime changes, update its assumptions and
improve risk-adjusted performance relative to fixed-parameter models?

**Status:** locked final evaluation complete on the pre-registered design. Calibration to order-book data and the
dashboard are not done. An independent audit has not been done. See LIMITATIONS.md before reading any result.

## Headline findings (locked set L, 5,000 paths per cell)

- The simulator reproduces the exact GLFT certainty equivalent to 0.32% at the primary resolution (criterion met through
  the 0.5% branch; the 3-SE branch is not met). See `reports/CONVERGENCE.md`.
- The proposed uncertainty-aware controller (B5) is non-inferior to exact GLFT in a stationary market (H1 supported).
- B5 beats the simple adaptive controller (B4) under noisy, sparse observation (H3), in the tail under combined stress
  (H4), and in 42 of 48 perturbation cells (H6).
- The simple adaptive controller (B4) does worse than fixed quotes in the scenarios where it was supposed to help
  (H2 not supported). The cause is fill-intensity identification under the controller's own quoting, not volatility.
- Fast adaptation was not demonstrated: the change detector is slow at the frozen settings (H5a not supported).

Full results: [RESULTS.md](RESULTS.md). Limitations: [LIMITATIONS.md](LIMITATIONS.md).

## Layout

- `src/amm/` — simulator, GLFT and Avellaneda–Stoikov solutions, estimators, controllers, scenarios, hypotheses, metrics.
- `tests/` — 29 tests (formulas, simulator, delta-method SE, bootstrap, BH, batch solver).
- `scripts/` — `validate_simulator.py`, `tune.py`, `evaluate.py` (V and L sets, robustness grid), `resolution_check.py`,
  `ablation_sigma_only.py`.
- `configs/` — `tuning_grid.yaml` (set D tuning grid), `frozen.yaml` (frozen settings, hash in file header).
- `results/` — validation, tuning, V and L summaries, resolution checks, profiling. Raw path arrays are not committed.
- `DESIGN.md` — pre-registered design with amendments A1–A4 and the post-run record. `ARCHITECTURE.md`,
  `DATA_FEASIBILITY.md`, `LITERATURE_REVIEW.md`, `MATHEMATICAL_FOUNDATIONS.md`, `DATA_DICTIONARY.md`, `BENCHMARKS.md`,
  `AUDIT.md`, `LIMITATIONS.md`, `NOTICE.md`.

## Reproduce

```bash
make install     # creates .venv with pinned dependencies
make test        # 29 tests
make lint        # ruff
make typecheck   # mypy (strict on src/amm)
make validate    # analytic validation across four time steps (about 7 minutes)
```

The locked results need `scripts/evaluate.py --set L --paths 5000 --robust` (about 2.5 hours on one machine) and the
frozen configuration in `configs/frozen.yaml`. The Kraken recordings used for feasibility are not in this repository.

## Licence

MIT (see LICENSE). Formulas re-derived from the literature and from the `market-making-simulator` reference project; no
code copied from the order-book project, which has no licence file. No third-party market data is included.
