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

Settings for B4 and B5 are in `configs/frozen.yaml`, selected on development seeds only (`results/tuning/tuning.json`).
The risk layer, inventory bound, suspension rule and liquidation rule are the same for all policies (DESIGN §7.5).
