"""Tune B4 and B5 on development seeds only (DESIGN.md section 9.2). Writes results/tuning/tuning.json."""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from amm.controllers import AdaptiveConfig, make_controller  # noqa: E402
from amm.engine import simulate  # noqa: E402
from amm.metrics import risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build  # noqa: E402

GRID = yaml.safe_load(Path("configs/tuning_grid.yaml").read_text())
ENV = EnvConfig(dt=0.000125, c_liq=0.05, gamma=0.1)
M = MarketParams()
GAMMA = 0.1


def configs(name: str) -> list[AdaptiveConfig]:
    out = []
    if name == "B4":
        for hv, hf in itertools.product(GRID["B4"]["half_life_vol"], GRID["B4"]["half_life_fill"]):
            out.append(AdaptiveConfig(half_life_vol=hv, half_life_fill=hf, **GRID["fixed"]))
    else:
        b5 = GRID["B5"]
        for hv, hf, c, (lo, hi) in itertools.product(
            b5["half_life_vol"], b5["half_life_fill"], b5["shrink_c"], b5["thresholds"]
        ):
            out.append(
                AdaptiveConfig(
                    half_life_vol=hv,
                    half_life_fill=hf,
                    shrink_c=c,
                    tau_lo=lo,
                    tau_hi=hi,
                    **GRID["fixed"],
                )
            )
    return out


def main() -> None:
    paths = int(GRID["paths"])
    seed = int(GRID["seed"])
    results: list[dict[str, object]] = []
    scns = {s: build(s, ENV, M) for s in GRID["objective_scenarios"]}
    for name in ["B4", "B5"]:
        for cfg in configs(name):
            per = {}
            for s, scn in scns.items():
                r = simulate(make_controller(name, ENV, M, paths, cfg), scn, ENV, paths, seed)
                per[s] = risk_adjusted(r.pnl, GAMMA)
            obj = float(np.mean(list(per.values())))
            results.append({"policy": name, "config": cfg.__dict__, "RA": per, "objective": obj})
            print(name, round(obj, 3), per, flush=True)
    best: dict[str, object] = {}
    for name in ["B4", "B5"]:
        cands = [r for r in results if r["policy"] == name]
        best[name] = max(cands, key=lambda r: float(r["objective"]))  # type: ignore[arg-type]
    out = {"grid": GRID, "results": results, "selected": best}
    Path("results/tuning").mkdir(parents=True, exist_ok=True)
    Path("results/tuning/tuning.json").write_text(json.dumps(out, indent=2, default=float))
    print("selected", {k: v["config"] for k, v in best.items()}, flush=True)


if __name__ == "__main__":
    main()
