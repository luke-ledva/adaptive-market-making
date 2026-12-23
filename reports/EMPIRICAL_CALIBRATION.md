# E1: Empirical volatility calibration

The first bridge from synthetic market-making simulations to independently recorded market data is a **training-only midpoint variance forecasting diagnostic**, not a market-making P&L test.

Data: BTC/USD receipt-clock replay, December 21 2026 04:35–10:35 UTC. 1,380,505 reconstructed books including 238,531 pre-window warmup observations. 21,599 of 21,600 one-second grid observations valid. 120 calibration and 240 subsequent comparison minutes met the coverage rule. Neither the old predictive holdout nor the new prospective interval was inspected.

| Statistic | Value |
|---|---:|
| Calibration volatility (bps / sqrt second) | 0.6335 |
| Comparison realized volatility (bps / sqrt second) | 0.7383 |
| Realized minute volatility, 10th / 50th / 90th percentile | 0.3331 / 0.5462 / 0.9916 |
| Static QLIKE loss (lower is better) | 0.4451 |
| Adaptive QLIKE loss | 0.2870 |
| Static squared-error loss | 0.9832 |
| Adaptive squared-error loss | 1.0687 |

The simple lagged EWMA improves QLIKE, which penalizes relative variance forecast errors, but worsens squared-error loss (about 8.7%). These are mixed descriptive findings rather than proof of a superior market-making controller. One forecast clipped at the predetermined bound. No parameters were tuned on the comparison period.

An independent review found that returns with two individually fresh endpoints could cross resynchronizations or intervening receipt gaps. A continuity gate now excludes those returns; the review independently reproduced the corrected estimates and verified provenance. Earlier development output remains private. Detailed hashes and aggregates are in [calibration_e1.json](../results/empirical/calibration_e1.json).

E1 does not calibrate own-order execution intensity, latent diffusion volatility, queue position, or venue fees. Midpoint variance is only a noisy observable proxy. The next stage must test static and volatility-adaptive quotes against identical market scenarios, and explicitly model inventory, latency, fees, counterfactual fills and terminal valuation without borrowing the old simulation conclusions.

The expected manifest hash and filtered table-content fingerprints identify the input used; this does not independently reconstruct the raw replay or cryptographically prove its link to the raw manifest. A separate raw re-replay would be required for that stronger check.
