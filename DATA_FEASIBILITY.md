# Data feasibility (Phase 0)

Question: does the locally recorded order-book data support the calibration tasks in the design, and what can it not support?

Sources reviewed: the `order-book-alpha-research` repository (its `RECORDING.md`, `AUDIT.md`, `src/obalpha/`, and the session files under `data/raw/sessions/`), read-only. The live recorders were not touched. Nothing was copied into this repository.

## 1. What exists

**Live feeds (still recording).** Two independent Kraken Spot BTC/USD feeds (`btc_feed_1`, `btc_feed_2`), run by macOS LaunchAgents from `~/Library/Application Support/obalpha/`. At the time of this review each feed had about 25 hourly `records_*.jsonl.gz` files, covering roughly one day (from 2026-12-20 23:31 local). The newest file is still being written. Each hourly file is 3 to 11 MB compressed.

**Pilot sessions (in the order-book repository).** Three short sessions. Their compressed files are truncated at the end (the sessions were stopped by SIGTERM, as `RECORDING.md` describes), so the final records of each are unreadable.

| Session | Duration covered | Book updates | Trades | File complete? |
|---|---|---|---|---|
| `verify_btc` | 0.03 h (about 2 min) | 10,556 | 122 | yes |
| `btc_session_b` | 0.13 h (about 8 min) | 26,598 | 757 | no (truncated) |
| `btc_session_a` | 0.30 h (about 18 min) | 63,672 | 1,602 | no (truncated) |

Durations were measured from the `rx_ns` receipt timestamps in this review.

**Discrepancy to note.** `order-book-alpha-research/AUDIT.md` refers to "an 8-hour pilot". The pilot files in that repository cover 0.03 to 0.30 hours. The eight-hour material is presumably the live feeds, but that was not verified here, so this document does not rely on it.

## 2. Record structure

Each line is a JSON object with a `kind` field.

- `book`: top-of-book fields (`bid1`, `bid1_qty`, `ask1`, `ask1_qty`, `mid`, `spread`) and depth volumes over the top 1, 5 and 10 levels (`bv1`, `bv5`, `bv10`, `av1`, `av5`, `av10`). `resync` and `checksum_checked` flag book reconstruction state. The order-book project uses the depth volumes for imbalance features, so they are read as volumes over those levels.
- `trade`: `price`, `qty`, `side`, `trade_id`, and a `snapshot` flag.
- `status`, `subscribe`, `heartbeat`: session bookkeeping.
- Timestamps: `ts_ns` (exchange time) and `rx_ns` (receipt time). Receipt lags exchange time by about 55 ms median and 210 ms at the 99th percentile, according to the order-book project's audit.

## 3. What the data can support

| Calibration task | Supported? | Basis |
|---|---|---|
| Midprice volatility (realised, by horizon, by hour) | **Yes** | Dense `mid` series with receipt times. Session durations are short, so only intraday patterns are reliable. |
| Spread distribution and persistence | **Yes** | `spread` at every book update. |
| Trade arrival rate and trade size | **Yes** | `trade` records with side and quantity. |
| Top-of-book and depth imbalance dynamics | **Yes** | `bv`/`av` depth fields. |
| Regime persistence (volatility regimes over hours) | **Partially** | Needs several days of live data. One day is enough for a demonstration, not for a regime-transition estimate. |
| Own-order fill intensity λ(δ) and k | **No** | No order identifiers and no queue information. Trades at a price indicate that a passive order at that price could have been hit, but not whether one would have been. |
| Queue position, counterfactual executions, actual market-making P&L | **No** | Not recorded. Excluded from all claims. |

Trade-through events (a trade at or beyond a hypothetical quote) could give a lower bound on fill opportunities. They are a diagnostic only, not an estimate of fill intensity.

## 4. Quality issues

1. **Truncated pilot files.** The final records of each pilot session are unreadable. Readers must tolerate `EOFError` and report the loss. Only complete files should be used.
2. **Receipt delay.** State must be indexed by receipt time, never by exchange time, to avoid look-ahead (the order-book audit's defect 11).
3. **Millisecond timestamps.** Some book updates share a timestamp with a neighbour, so event ordering within a millisecond is undefined.
4. **Feed gaps.** The live feeds log gaps in `gaps.jsonl`. Gaps must be handled explicitly, not interpolated silently.
5. **Live data change.** The live feeds keep writing. Any calibration must use a frozen copy with a recorded file list and SHA-256 hashes, so results are reproducible.

## 5. Licensing and redistribution

- The Kraken WebSocket data are public market data, but the terms of use were **not verified** in this review. Before any redistribution, the user should check the current Kraken terms.
- Raw recordings must not be committed to this repository. Only aggregate statistics derived from them (for example, a fitted volatility level) may be published, and their provenance must be documented.
- The `order-book-alpha-research` repository has **no LICENSE file**. Its code is the user's own work, but it has no stated licence. This project therefore does not copy any code from it. The order-flow imbalance is reimplemented from Cont, Kukanov and Stoikov (2014), and the book-checksum logic is not reused.
- The `market-making-simulator` repository is MIT-licensed (copyright 2026, Luke Ledva). Its model formulas (`model.py`) may be reused with attribution.

## 6. Verdict

- **Feasible:** calibrating market-state parameters (volatility level and horizon structure, spread, trade rate and size, imbalance) to recorded BTC/USD data, using a frozen copy and chronological splits.
- **Not feasible:** estimating own-order fill intensity or any counterfactual execution from these data. Fill-model parameters (A and k) will therefore be set in the simulator and tested by sensitivity analysis, not calibrated to the feed.
- **Blockers:** none that stop the project. The fill-intensity limitation is a permanent scope restriction, stated in `LIMITATIONS.md`.

## 7. Evidence levels (as applied here)

1. Theoretical validation (closed-form and exact solutions, dt-convergence).
2. Synthetic simulation experiments (all policy comparisons).
3. Empirically calibrated simulation (market-state parameters from recorded data; fill parameters not calibrated).
4. Historical replay: **not claimed** in this project, because the data cannot establish counterfactual fills.
5. Real execution evidence: outside scope. No live trading, no exchange credentials, no order placement.
