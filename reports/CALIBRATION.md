# Empirical calibration from public order-book recordings (item 2)

Source: `scripts/calibrate_orderbook.py` → `results/calibration/calibration_summary.json`.
The script is read-only and descriptive. Raw recordings and derived tables are not
committed (`data/` and `*.parquet` are gitignored). The derived tables were read from a
scratch copy of the order-book repository's output, and no recorder directory was touched.

## Data

| Session | Duration (s) | Trades |
|---|---|---|
| verify_btc | 120 | 122 |
| btc_session_b | 483 | 757 |
| btc_session_a | 1069 | 1626 |
| btc_feed_1 | 884 | 1235 |

Total: about 0.71 hours of BTC/USD public feed data (Kraken). Trade rates were roughly
1.0–1.6 per second.

## Findings

**Spreads and liquidity.** The median quoted spread is $0.10, which is one tick in every
session. The relative spread is about 2.2e-6. The nominal model in this project assumes a
relative half-spread of about 1.3%, so the simulated venue is far less liquid than the
observed venue. This is a limitation of the nominal calibration and is reported as such.

Top-of-book depth is roughly 0.02–0.67 BTC on the bid and 0.2–0.47 BTC on the ask. The
top-10 imbalance is small and negative.

**Volatility.** Realised log-volatility is about 6–8.5e-5 per √second, or 0.0036–0.0054 per
√hour. Results are similar on 1-second and 10-second grids. The nominal σ = 2 on S₀ = 100
corresponds to 0.02 per unit time; mapping model time units to wall-clock time is an
assumption and is not established by these data.

**Trade sizes.** Median trade size is about 0.00037 BTC; the 90th percentile is about
0.022 BTC. The distribution is heavy-tailed.

**Regimes.** Each session contains at most 17 one-minute windows. Tercile persistence is
0.06 (session a) and 0.23 (feed 1). The lag-1 autocorrelation of log realised volatility
is about −0.3, which is not statistically meaningful at this sample length. These data do
not establish a regime structure.

## What these data cannot establish

- **Fill probabilities.** The recordings contain no orders of this strategy. Counterfactual
  fill probabilities at any quote distance cannot be estimated. Trade arrivals are not fill
  intensities for a passive quote: a trade at a price does not reveal whether a resting
  order at a different distance would have filled.
- **Adverse selection and queue position.** Queue position is not observable in the
  recordings used.
- **Duration and coverage.** Under one hour of data, one instrument, one venue.
- **Licensing.** Kraken's terms of use for redistributed or derived data were not verified.
  Derived tables are not published for this reason.

No execution, fill or P&L claim in the project depends on these calibration numbers. They
are descriptive context for the nominal parameter choices.
