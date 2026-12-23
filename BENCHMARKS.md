# Benchmarks

Every policy is run with the same engine, the same risk layer, the same seed and the same scenario, so every comparison is
paired (common random numbers).

| ID | Name | Information | Quote rule |
|---|---|---|---|
| B1 | Symmetric fixed spread | none | δ* = (1/γ) ln(1 + γ/k0) both sides, no skew |
| B2 | Static Avellaneda–Stoikov | nominal θ0 | reservation price and spread at θ0 |
| B3 | Static exact GLFT | nominal θ0 | exact finite-horizon GLFT at θ0 (the reference for H1 and H2) |
| B4 | Simple adaptive | observations | point estimates (σ̂, Â, k̂) fed into exact GLFT; no shrinkage, no change detection |
| B5 | Uncertainty-aware adaptive (proposed) | observations | shrunk estimates, change-gated adaptation, spread floor when uncertain |
| B6 | Oracle (informational) | true current θ_t | exact GLFT at the true current parameters |

A6 settings are in `configs/frozen_a6.yaml`; always pass them explicitly for B4/B5. The no-config legacy
controller default and `configs/frozen.yaml` are retained solely for reproducing the superseded run. Hyperparameters
were selected on development seeds using the legacy estimator and were not retuned after the A6 correction.
The risk layer, inventory bound, suspension rule and liquidation rule are the same for all policies (DESIGN §7.5).

A6 compares bundled policies: B4 and B5 have different fill-estimator memory lengths, B5 resets memory and enforces a nonnegative quote-offset minimum plus a higher uncertainty floor. The contrast does not identify shrinkage alone. See the separate reviewer section of AUDIT.md.
