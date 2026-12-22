"""Bootstrap coverage check and one-at-a-time sensitivity analyses (DESIGN section 7.4, section 8.3).

EXPLORATORY. Seeds: 40,000 onward, a block disjoint from D, V and L. Nothing here changes the frozen configuration
or any pre-registered result. Outputs: results/exploratory/coverage.json and results/exploratory/sensitivity.json.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from amm.controllers import AdaptiveConfig, make_controller  # noqa: E402
from amm.engine import simulate  # noqa: E402
from amm.hypotheses import paired_index_bootstrap  # noqa: E402
from amm.metrics import risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build  # noqa: E402

OUT = Path("results/exploratory")
OUT.mkdir(parents=True, exist_ok=True)
M = MarketParams()
BASE_SEED = 40_000
cfg = yaml.safe_load(Path("configs/frozen.yaml").read_text())


def env(gamma: float = 0.1, c_liq: float = 0.05) -> EnvConfig:
    return EnvConfig(dt=0.000125, c_liq=c_liq, gamma=gamma)


def coverage() -> dict[str, object]:
    """Coverage of the paired bootstrap 95% CI for RA(B3) - RA(B2) and RA(B1) - RA(B3) in S0 at 300 paths.

    The true difference is taken from a 60,000-path run with an independent seed block. Coverage is the fraction of
    replications whose CI contains the true value; a nominal 95% level should give roughly 0.93 to 0.97 (Monte Carlo
    error on 200 replications is about ±0.015).
    """
    e = env()
    scn = build("S0", e, M)
    truth_pnl = {p: simulate(make_controller(p, e, M, 60_000), scn, e, 60_000, 90_000).pnl for p in ["B1", "B2", "B3"]}
    pairs = [("B3", "B2"), ("B1", "B3")]
    truth = {f"{a}-{b}": risk_adjusted(truth_pnl[a], 0.1) - risk_adjusted(truth_pnl[b], 0.1) for a, b in pairs}
    reps = 200
    n = 300
    hits = {k: 0 for k in truth}
    widths = {k: [] for k in truth}
    for r in range(reps):
        seed = BASE_SEED + 1000 * r
        p = {pol: simulate(make_controller(pol, e, M, n), scn, e, n, seed).pnl for pol in ["B1", "B2", "B3"]}
        for a, b in pairs:
            key = f"{a}-{b}"
            _, lo, hi = _ci_for(p[a], p[b])
            hits[key] += int(lo <= truth[key] <= hi)
            widths[key].append(hi - lo)
    return {
        "replications": reps,
        "paths_per_replication": n,
        "nominal_level": 0.95,
        "truth": truth,
        "coverage": {k: v / reps for k, v in hits.items()},
        "mean_ci_width": {k: float(np.mean(v)) for k, v in widths.items()},
        "note": "bootstrap B=1000 per replication; paired over path index; exploratory",
    }


def _ci_for(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    draws, point, _ = paired_index_bootstrap(a, b, "ra", 0.1, n_boot=1000, seed=int(a.sum() * 1e3) % 100000)
    return point, float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def sensitivity() -> dict[str, object]:
    """One-at-a-time sensitivity to gamma, c_liq and eta. Policies B3, B4, B5 in S0, S2 and S5, 1,000 paths."""
    b4 = AdaptiveConfig(**cfg["B4"])
    b5 = AdaptiveConfig(**cfg["B5"])
    settings = [
        ("base", {}),
        ("gamma=0.01", {"gamma": 0.01}),
        ("gamma=0.5", {"gamma": 0.5}),
        ("c_liq=0", {"c_liq": 0.0}),
        ("c_liq=0.2", {"c_liq": 0.2}),
        ("eta=0", {"eta": 0.0}),
        ("eta=0.4", {"eta": 0.4}),
    ]
    out: dict[str, object] = {}
    for label, kw in settings:
        gamma = kw.get("gamma", 0.1)
        c_liq = kw.get("c_liq", 0.05)
        eta_override = kw.get("eta")
        e = env(gamma, c_liq)
        row: dict[str, object] = {}
        for scn_name in ["S0", "S2", "S5"]:
            scn = build(scn_name, e, M)
            if eta_override is not None:
                scn = replace(scn, eta=eta_override)
            pn: dict[str, np.ndarray] = {}
            for pol in ["B3", "B4", "B5"]:
                c = None if pol == "B3" else (b4 if pol == "B4" else b5)
                pn[pol] = simulate(make_controller(pol, e, M, 1000, c), scn, e, 1000, BASE_SEED).pnl
            row[scn_name] = {
                "RA": {k: risk_adjusted(v, gamma) for k, v in pn.items()},
                "B5_minus_B3": float(risk_adjusted(pn["B5"], gamma) - risk_adjusted(pn["B3"], gamma)),
                "B4_minus_B3": float(risk_adjusted(pn["B4"], gamma) - risk_adjusted(pn["B3"], gamma)),
                "B5_minus_B4": float(risk_adjusted(pn["B5"], gamma) - risk_adjusted(pn["B4"], gamma)),
            }
            print(label, scn_name, {k: round(v, 2) for k, v in row[scn_name]["RA"].items()}, flush=True)  # type: ignore[index]
        out[label] = row
    return out


if __name__ == "__main__":
    cov = coverage()
    (OUT / "coverage.json").write_text(json.dumps(cov, indent=2, default=float))
    print("coverage", cov["coverage"], flush=True)
    sens = sensitivity()
    (OUT / "sensitivity.json").write_text(json.dumps(sens, indent=2, default=float))
    print("wrote sensitivity", flush=True)
