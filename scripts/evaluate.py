"""Run the policy comparison on a seed set and compute the pre-registered tests (DESIGN.md sections 6, 8, 9).

Usage:
  python scripts/evaluate.py --set V --paths 2000 --config configs/frozen.yaml
  python scripts/evaluate.py --set L --paths 5000 --config configs/frozen.yaml --robust
Seeds: V = 10,000 onward, L = 20,000 onward (DESIGN section 7.2). Raw arrays go to results/<set>/raw (not committed).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from amm.controllers import AdaptiveConfig, make_controller  # noqa: E402
from amm.engine import R_Q, simulate  # noqa: E402
from amm.hypotheses import TestResult, bh_adjust, ci, one_sided_p, paired_index_bootstrap, sign_test_p  # noqa: E402
from amm.metrics import certainty_equivalent, certainty_equivalent_se, expected_shortfall, risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build, perturbed  # noqa: E402

GAMMA = 0.1
SCENARIOS = ["S0", "S2", "S3", "S4", "S5", "S6", "S7", "S7p"]
POLICIES = ["B1", "B2", "B3", "B4", "B5", "B6"]
BASE_SEED = {"V": 10_000, "L": 20_000, "D": 0}
N_BOOT = 2000


def load_config(path: Path) -> dict[str, AdaptiveConfig]:
    cfg = yaml.safe_load(path.read_text())
    return {
        "B4": AdaptiveConfig(**cfg["B4"]),
        "B5": AdaptiveConfig(**cfg["B5"]),
    }


def summarise(r: object, name: str, scn_name: str) -> dict[str, float]:
    from amm.engine import SimResult

    assert isinstance(r, SimResult)
    pnl = r.pnl
    out = {
        "RA": risk_adjusted(pnl, GAMMA),
        "CE": certainty_equivalent(pnl, GAMMA),
        "CE_se_delta": certainty_equivalent_se(pnl, GAMMA),
        "mean": float(pnl.mean()),
        "sd": float(pnl.std(ddof=1)),
        "ES1": expected_shortfall(pnl, 0.01),
        "ES5": expected_shortfall(pnl, 0.05),
        "max_dd_median": float(np.median(r.max_drawdown)),
        "max_dd_p95": float(np.quantile(r.max_drawdown, 0.95)),
        "mean_abs_q": float(r.mean_abs_q.mean()),
        "fills_per_day": float(np.mean(r.fills_bid + r.fills_ask)),
        "liquidation_cost": float(r.liquidation_cost.mean()),
        "suspended_steps": float(r.suspended_steps.mean()),
    }
    if r.divergent_blocks is not None:
        out["divergent_block_mean"] = float(r.divergent_blocks.mean())
    if r.unidentified_blocks is not None:
        out["unidentified_blocks_mean"] = float(r.unidentified_blocks.mean())
    if r.clip_counts is not None and r.clip_excess is not None:
        for j, name in enumerate(("sigma", "A", "k")):
            out[f"clip_{name}_blocks_mean"] = float(r.clip_counts[:, j].mean())
            out[f"clip_{name}_nominal_excess_sum_mean"] = float(r.clip_excess[:, j].mean())
    return out


def run_set(set_name: str, paths: int, cfgs: dict[str, AdaptiveConfig], out: Path, robust: bool) -> None:
    env = EnvConfig(dt=0.000125, c_liq=0.05, gamma=GAMMA)
    m = MarketParams()
    seed = BASE_SEED[set_name]
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    summary: dict[str, dict[str, dict[str, float]]] = {}
    pnl_store: dict[str, FloatArray] = {}  # noqa: F821
    keep_hist = {"S0", "S2"}
    for scn_name in SCENARIOS:
        scn = build(scn_name, env, m)
        summary[scn_name] = {}
        for pol in POLICIES:
            ctrl = make_controller(pol, env, m, paths, cfgs.get(pol))
            r = simulate(ctrl, scn, env, paths, seed)
            summary[scn_name][pol] = summarise(r, pol, scn_name)
            pnl_store[f"{scn_name}__{pol}"] = r.pnl
            if pol in {"B4", "B5"} and scn_name in keep_hist and r.sigma_hist is not None:
                pnl_store[f"{scn_name}__{pol}__sigma"] = r.sigma_hist.astype(np.float32)
            if pol == "B5" and scn_name in keep_hist and r.p_hist is not None:
                pnl_store[f"{scn_name}__{pol}__p"] = r.p_hist.astype(np.float32)
                pnl_store[f"{scn_name}__{pol}__strong"] = r.strong_hist.astype(np.uint8)  # type: ignore[union-attr]
            print(set_name, scn_name, pol, round(summary[scn_name][pol]["RA"], 3), flush=True)
    np.savez_compressed(raw / "pnl_and_histories.npz", **pnl_store)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    hyp = hypotheses(pnl_store, paths, seed)
    (out / "hypotheses.json").write_text(json.dumps(hyp, indent=2, default=float))
    if robust:
        robust_grid(cfgs, out, paths, seed)


FloatArray = np.ndarray


def _pnl(store: dict[str, FloatArray], scn: str, pol: str) -> FloatArray:
    return store[f"{scn}__{pol}"]


def hypotheses(store: dict[str, FloatArray], paths: int, seed: int, *, amended: bool = False) -> dict[str, object]:  # noqa: C901
    tests: list[TestResult] = []
    b3_s0 = _pnl(store, "S0", "B3")
    ra_b3 = risk_adjusted(b3_s0, GAMMA)
    # H1: non-inferiority of B5 vs B3 on S0, margin 2% of |RA(B3)|
    d, point, _ = paired_index_bootstrap(_pnl(store, "S0", "B5"), b3_s0, "ra", GAMMA, N_BOOT, seed)
    margin = 0.02 * abs(ra_b3)
    p1 = float(np.mean(d <= -margin))
    lo, hi = ci(d)
    tests.append(TestResult("H1", "S0", "RA(B5)-RA(B3)", point, (lo, hi), p1, -margin, bool(lo > -margin),
                            "non-inferiority, margin 2% of |RA(B3)|"))
    # H2: adaptation value B4 vs B3 on S2, S3
    for scn in ["S2", "S3"]:
        d, point, _ = paired_index_bootstrap(_pnl(store, scn, "B4"), _pnl(store, scn, "B3"), "ra", GAMMA, N_BOOT, seed)
        lo, hi = ci(d)
        p = one_sided_p(d, "greater")
        eff = 0.01 * abs(risk_adjusted(_pnl(store, scn, "B3"), GAMMA)) if amended else 0.01 * abs(ra_b3)
        tests.append(TestResult("H2", scn, "RA(B4)-RA(B3)", point, (lo, hi), p, eff,
                                bool(p < 0.05 and point >= eff and lo > 0)))
    # H3: uncertainty awareness, B5 vs B4 on S7 and S7p
    for scn in ["S7", "S7p"]:
        d, point, _ = paired_index_bootstrap(_pnl(store, scn, "B5"), _pnl(store, scn, "B4"), "ra", GAMMA, N_BOOT, seed)
        lo, hi = ci(d)
        p = one_sided_p(d, "greater")
        eff = 0.01 * abs(risk_adjusted(_pnl(store, scn, "B4"), GAMMA))
        tests.append(TestResult("H3", scn, "RA(B5)-RA(B4)", point, (lo, hi), p, eff,
                                bool(p < 0.05 and point >= eff and lo > 0)))
    # H4: tail loss, ES5 of B5 vs B4 on S6 (mean of worst 5%, higher is better)
    d, point, _ = paired_index_bootstrap(_pnl(store, "S6", "B5"), _pnl(store, "S6", "B4"), "es5", GAMMA, N_BOOT, seed)
    lo, hi = ci(d)
    p = one_sided_p(d, "greater")
    tests.append(TestResult("H4", "S6", "ES5(B5)-ES5(B4)", point, (lo, hi), p, 0.0, bool(p < 0.05 and lo > 0)))
    # H5a: recovery after the abrupt change in S2 (first block in [0.5, 0.75) with |sigma_hat - 3|/3 <= 0.2)
    sig4 = store["S2__B4__sigma"].astype(float)
    sig5 = store["S2__B5__sigma"].astype(float)
    rec_t = np.arange(sig4.shape[0]) * R_Q * 0.000125 + R_Q * 0.000125
    window = (rec_t >= 0.5) & (rec_t < 0.75)
    steps_window = int(window.sum() * R_Q)

    def recovery_steps(sig: FloatArray) -> FloatArray:
        ok = (np.abs(sig - 3.0) / 3.0 <= 0.2) & window[:, None]
        first = np.where(ok.any(axis=0), ok.argmax(axis=0), -1)
        idx_block = np.where(first >= 0, first - np.argmax(window), 0)
        return np.where(first >= 0, idx_block * R_Q, steps_window).astype(float)

    rs4 = recovery_steps(sig4)
    rs5 = recovery_steps(sig5)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, rs4.shape[0], size=(N_BOOT, rs4.shape[0]))
    med_diff = np.median(rs4[idx], axis=1) - np.median(rs5[idx], axis=1)
    point = float(np.median(rs4) - np.median(rs5))
    lo, hi = ci(med_diff)
    p = one_sided_p(med_diff, "greater", null=20.0)  # H0: difference <= 20 steps
    tests.append(TestResult("H5a", "S2", "median recovery steps B4 - B5", point, (lo, hi), p, 20.0,
                            bool(p < 0.05 and lo > 20.0), "faster by at least 20 steps"))
    # H5b: false alarm rate of strong detections in S0, limit 1 per 1000 steps (one set of path-level resamples)
    strong = store["S0__B5__strong"].astype(float)
    rate_per_path = strong.mean(axis=0) * (1000.0 / R_Q)
    rate_draws = rng.choice(rate_per_path, size=(N_BOOT, rate_per_path.shape[0])).mean(axis=1)
    lo, hi = ci(rate_draws)
    p_h5b = float(np.mean(rate_draws > 1.0))
    tests.append(TestResult("H5b", "S0", "false strong detections per 1000 steps", float(rate_per_path.mean()),
                            (lo, hi), p_h5b, 1.0, bool(hi <= 1.0), "limit: at most 1 per 1000 steps"))
    # Benjamini–Hochberg over the nine primary tests (H1, H2×2, H3×2, H4, H5a, H5b, H6 handled in robust grid)
    primary = [t for t in tests]
    qvals = bh_adjust([t.p_value for t in primary])
    rows = []
    for t, q in zip(primary, qvals, strict=True):
        rows.append({**t.__dict__, "q_bh": q})
    return {"seed": seed, "paths": paths, "ra_b3_s0": ra_b3, "tests": rows}


def robust_grid(cfgs: dict[str, AdaptiveConfig], out: Path, paths: int, seed: int) -> None:
    env = EnvConfig(dt=0.000125, c_liq=0.05, gamma=GAMMA)
    m = MarketParams()
    rows = []
    for base in ["S0", "S2"]:
        b = build(base, env, m)
        for sm in [0.5, 1.5]:
            for am in [0.7, 1.3]:
                for km in [0.7, 1.3]:
                    for obs in [0.0, 0.5, 1.0]:
                        scn = perturbed(b, sigma_mult=sm, A_mult=am, k_mult=km, obs_sd=obs)
                        r4 = simulate(make_controller("B4", env, m, paths, cfgs["B4"]), scn, env, paths, seed)
                        r5 = simulate(make_controller("B5", env, m, paths, cfgs["B5"]), scn, env, paths, seed)
                        diff = risk_adjusted(r5.pnl, GAMMA) - risk_adjusted(r4.pnl, GAMMA)
                        rows.append({"base": base, "sigma_mult": sm, "A_mult": am, "k_mult": km, "obs_sd": obs,
                                     "RA_B5_minus_B4": float(diff)})
                        print("robust", base, sm, am, km, obs, round(diff, 3), flush=True)
    diffs = np.array([r["RA_B5_minus_B4"] for r in rows])
    positives = int((diffs > 0).sum())
    result = {
        "cells": rows,
        "positive": positives,
        "total": len(rows),
        "fraction_positive": positives / len(rows),
        "median_diff": float(np.median(diffs)),
        "p_sign_test": sign_test_p(positives, len(rows)),
        "supported": bool(positives / len(rows) >= 0.75 and float(np.median(diffs)) > 0),
    }
    (out / "robustness.json").write_text(json.dumps(result, indent=2))


def recompute(set_dir: Path) -> None:
    """Recompute hypotheses.json from saved raw arrays, without rerunning any simulation."""
    z = np.load(set_dir / "raw" / "pnl_and_histories.npz")
    store = {k: z[k] for k in z.files}
    meta = json.loads((set_dir / "hypotheses.json").read_text())
    hyp = hypotheses(store, int(meta["paths"]), int(meta["seed"]))
    (set_dir / "hypotheses.json").write_text(json.dumps(hyp, indent=2, default=float))
    print("recomputed", set_dir / "hypotheses.json", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recompute", type=Path, default=None, help="recompute hypotheses.json from a set's raw arrays")
    ap.add_argument("--set", choices=["V", "L", "D"])
    ap.add_argument("--paths", type=int, default=0)
    ap.add_argument("--config", type=Path, default=Path("configs/frozen.yaml"))
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--robust", action="store_true")
    args = ap.parse_args()
    if args.recompute is not None:
        recompute(args.recompute)
        return
    cfgs = load_config(args.config)
    out = args.out or Path("results") / args.set.lower()  # type: ignore[union-attr]
    out.mkdir(parents=True, exist_ok=True)
    run_set(args.set, args.paths, cfgs, out, args.robust)  # type: ignore[arg-type]
    print("done", out, flush=True)


if __name__ == "__main__":
    main()
