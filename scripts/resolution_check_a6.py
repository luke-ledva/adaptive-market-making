"""Post-A6 diagnostic: time-resolution robustness of corrected controller differences.

Physical time is held fixed: the quote interval and the estimator half-lives scale with 1/dt, so every resolution
uses the same real-time cadence and memory. Fresh diagnostic seed 843063, 2,000 paths.
No tuning or confirmatory inference.
Output: results/resolution/a6_resolution.json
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
from amm.hypotheses import ci, one_sided_p, paired_index_bootstrap  # noqa: E402
from amm.metrics import risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build  # noqa: E402

PRIMARY_DT = 0.000125
PRIMARY_RQ = 10
RESOLUTIONS = [PRIMARY_DT, 0.00025, 0.0000625]
PATHS = 2000
SEED = 843063
GAMMA = 0.1
N_BOOT = 1000
cfg = yaml.safe_load(Path("configs/frozen_a6.yaml").read_text())
M = MarketParams()
out: dict[str, object] = {"paths": PATHS, "seed": SEED, "resolutions": [],
                          "purpose": "exploratory numerical diagnostic", "config": "frozen_a6.yaml"}
for dt in RESOLUTIONS:
    factor = PRIMARY_DT / dt  # steps per unit of primary-grid steps
    env = EnvConfig(dt=dt, c_liq=0.05, gamma=GAMMA, quote_steps=int(round(PRIMARY_RQ * factor)),
                    cap_steps=int(round(200 * factor)))
    block: dict[str, object] = {"dt": dt, "quote_steps": env.quote_steps, "scenarios": {}}
    for scn_name in ["S0", "S2"]:
        scn = build(scn_name, env, M)
        pnl = {}
        for name in ["B3", "B4", "B5"]:
            if name == "B3":
                c = None
            else:
                base = AdaptiveConfig(**cfg[name])
                c = replace(
                    base,
                    half_life_vol=base.half_life_vol * factor,
                    half_life_fill=base.half_life_fill * factor,
                )
            pnl[name] = simulate(make_controller(name, env, M, PATHS, c), scn, env, PATHS, SEED).pnl
        rows = {}
        for a, b in [("B5", "B3"), ("B4", "B3"), ("B5", "B4")]:
            d, point, _ = paired_index_bootstrap(pnl[a], pnl[b], "ra", GAMMA, N_BOOT, seed=0)
            lo, hi = ci(d)
            rows[f"{a}-{b}"] = {"point": point, "ci95": [lo, hi], "p_one_sided_greater": one_sided_p(d, "greater")}
        block["scenarios"][scn_name] = {
            "RA": {k: risk_adjusted(v, GAMMA) for k, v in pnl.items()},
            "diffs": rows,
        }
        print(dt, scn_name, {k: round(v["point"], 3) for k, v in rows.items()}, flush=True)
    out["resolutions"].append(block)  # type: ignore[union-attr]
Path("results/resolution").mkdir(parents=True, exist_ok=True)
Path("results/resolution/a6_resolution.json").write_text(json.dumps(out, indent=2, default=float))
print("wrote results/resolution/a6_resolution.json", flush=True)
