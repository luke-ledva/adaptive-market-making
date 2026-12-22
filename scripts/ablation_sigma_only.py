"""Exploratory ablation (not a pre-registered test): B4 and B5 with volatility adaptation only (A, k held nominal).

Runs on the validation seed set V with the frozen settings, so it cannot change the frozen configuration.
Output: results/v/ablation_sigma_only.json
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from amm.controllers import AdaptiveConfig, make_controller  # noqa: E402
from amm.engine import simulate  # noqa: E402
from amm.metrics import risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build  # noqa: E402

cfg = yaml.safe_load(Path("configs/frozen.yaml").read_text())
ENV = EnvConfig(dt=0.000125, c_liq=0.05, gamma=0.1)
M = MarketParams()
PATHS = 2000
SEED = 10_000
out: dict[str, dict[str, float]] = {}
for scn_name in ["S0", "S2", "S3"]:
    scn = build(scn_name, ENV, M)
    row: dict[str, float] = {}
    for name in ["B3", "B4", "B5"]:
        c = None if name == "B3" else AdaptiveConfig(**cfg[name])
        row[name] = risk_adjusted(simulate(make_controller(name, ENV, M, PATHS, c), scn, ENV, PATHS, SEED).pnl, 0.1)
    for name in ["B4", "B5"]:
        c = replace(AdaptiveConfig(**cfg[name]), estimate_fill=False)
        pnl = simulate(make_controller(name, ENV, M, PATHS, c), scn, ENV, PATHS, SEED).pnl
        row[f"{name}_sigma_only"] = risk_adjusted(pnl, 0.1)
    out[scn_name] = {k: float(v) for k, v in row.items()}
    print(scn_name, {k: round(v, 3) for k, v in out[scn_name].items()}, flush=True)
Path("results/v/ablation_sigma_only.json").write_text(json.dumps(out, indent=2))
