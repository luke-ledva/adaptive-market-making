"""Post-audit A6 evaluation on a fresh seed, with restartable, atomic per-cell checkpoints."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluate import GAMMA, POLICIES, SCENARIOS, hypotheses, load_config, summarise  # noqa: E402

from amm.controllers import make_controller  # noqa: E402
from amm.engine import simulate  # noqa: E402
from amm.hypotheses import bh_adjust, ci, paired_index_bootstrap, sign_test_p  # noqa: E402
from amm.metrics import risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build, perturbed  # noqa: E402


def atomic_json(path: Path, obj: object) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=float, allow_nan=False))
    os.replace(tmp, path)


def digest() -> str:
    h = hashlib.sha256()
    files = sorted((ROOT / "src" / "amm").glob("*.py"))
    files += [ROOT / "scripts" / "evaluate_a6.py", ROOT / "scripts" / "evaluate.py",
              ROOT / "configs" / "frozen_a6.yaml"]
    for file in files:
        h.update(str(file.relative_to(ROOT)).encode())
        h.update(file.read_bytes())
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=843062)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "a6")
    ap.add_argument("--smoke", action="store_true", help="two scenarios, no inference; use a separate output and seed")
    args = ap.parse_args()
    if args.smoke and (args.seed == 843062 or args.out == ROOT / "results" / "a6"):
        ap.error("smoke must use a separate output and seed")
    out = args.out
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    meta = {"paths": args.paths, "seed": args.seed, "smoke": args.smoke, "source_sha256": digest()}
    manifest = out / "manifest.json"
    if manifest.exists() and json.loads(manifest.read_text()) != meta:
        raise RuntimeError("checkpoint manifest differs; use a new directory, never overwrite a frozen run")
    atomic_json(manifest, meta)
    cfgs = load_config(ROOT / "configs" / "frozen_a6.yaml")
    env = EnvConfig(dt=0.000125, c_liq=0.05, gamma=GAMMA)
    m = MarketParams()
    summary = {}
    store = {}
    scenarios = ["S0", "S7"] if args.smoke else SCENARIOS
    for scn_name in scenarios:
        scn = build(scn_name, env, m)
        summary[scn_name] = {}
        for pol in POLICIES:
            key = f"{scn_name}__{pol}"
            file = raw / (key + ".npz")
            if not file.exists():
                r = simulate(make_controller(pol, env, m, args.paths, cfgs.get(pol)), scn, env, args.paths, args.seed)
                data = {"pnl": r.pnl, "summary": np.array(json.dumps(summarise(r, pol, scn_name)))}
                if r.sigma_hist is not None:
                    if scn_name in {"S0", "S2"}:
                        data["sigma"] = r.sigma_hist.astype(np.float32)
                    # Raw (unclipped) volatility, all block-path samples, for clipping diagnosis.
                    info = json.loads(str(data["summary"]))
                    info["raw_sigma_median"] = float(np.median(r.sigma_hist))
                    data["summary"] = np.array(json.dumps(info))
                if r.strong_hist is not None and scn_name in {"S0", "S2"}:
                    data["strong"] = r.strong_hist.astype(np.uint8)
                tmp = file.with_suffix(".tmp.npz")
                np.savez_compressed(tmp, **data)
                os.replace(tmp, file)
            with np.load(file, allow_pickle=False) as z:
                summary[scn_name][pol] = json.loads(str(z["summary"]))
                store[key] = z["pnl"]
                for extra in ("sigma", "strong"):
                    if extra in z:
                        store[key + "__" + extra] = z[extra]
            print("A6", scn_name, pol, round(summary[scn_name][pol]["RA"], 3), flush=True)
            atomic_json(out / "summary.json", summary)
    if args.smoke:
        return
    comparisons = []
    for scn in SCENARIOS:
        for ref in ("B2", "B3", "B4", "B6"):
            d, point, _ = paired_index_bootstrap(store[f"{scn}__B5"], store[f"{scn}__{ref}"],
                                                "ra", GAMMA, 2000, args.seed)
            comparisons.append({"scenario": scn, "reference": ref, "point": point, "ci95": ci(d)})
    atomic_json(out / "comparisons_exploratory.json", comparisons)
    h = hypotheses(store, args.paths, args.seed, amended=True)
    # Preserve pre-grid statistics; full family is only computed after all 48 cells complete.
    atomic_json(out / "hypotheses_partial.json", h)
    rows = []
    for base in ("S0", "S2"):
        for sm in (0.5, 1.5):
            for am in (0.7, 1.3):
                for km in (0.7, 1.3):
                    for obs in (0.0, 0.5, 1.0):
                        file = raw / f"robust_{base}_{sm}_{am}_{km}_{obs}.json"
                        if file.exists():
                            row = json.loads(file.read_text())
                        else:
                            scn = perturbed(build(base, env, m), sigma_mult=sm, A_mult=am, k_mult=km, obs_sd=obs)
                            ra = {}
                            for pol in ("B4", "B5"):
                                r = simulate(make_controller(pol, env, m, args.paths, cfgs[pol]), scn, env,
                                             args.paths, args.seed)
                                ra[pol] = risk_adjusted(r.pnl, GAMMA)
                            row = {"base": base, "sigma_mult": sm, "A_mult": am, "k_mult": km, "obs_sd": obs,
                                   "RA_B4": ra["B4"], "RA_B5": ra["B5"], "RA_B5_minus_B4": ra["B5"] - ra["B4"]}
                            atomic_json(file, row)
                        rows.append(row)
                        print("A6 robustness", len(rows), "/48", row, flush=True)
                        atomic_json(out / "robustness_partial.json", rows)
    diffs = np.array([r["RA_B5_minus_B4"] for r in rows])
    positive = int((diffs > 0).sum())
    med = float(np.median(diffs))
    supported = positive / len(rows) >= 0.75 and med > 0
    nominal_p = sign_test_p(positive, len(rows))
    robust = {"cells": rows, "positive": positive, "total": len(rows), "fraction_positive": positive / len(rows),
              "median_diff": med, "nominal_sign_test_p": nominal_p, "supported_descriptive": supported,
              "note": "Fixed grid with common seeds; nominal binomial p is not valid independent evidence."}
    atomic_json(out / "robustness.json", robust)
    tests = h["tests"]
    assert isinstance(tests, list)
    tests.append({"hid": "H6", "scenario": "fixed grid", "comparison": "fraction B5>B4", "point": positive / len(rows),
                  "ci95": None, "p_value": 1.0, "threshold": 0.75, "supported": supported,
                  "note": "Descriptive threshold; conservative p=1 in nine-member BH family; nominal sign p separate."})
    for t, q in zip(tests, bh_adjust([t["p_value"] for t in tests]), strict=True):
        t["q_bh"] = q
    assert len(tests) == 9
    atomic_json(out / "hypotheses.json", h)
    print("A6 COMPLETE", out, flush=True)


if __name__ == "__main__":
    main()
