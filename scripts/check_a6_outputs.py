"""Separate arithmetic cross-check of A6 artifacts; no rerun or model changes."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "results" / "a6"


def main() -> None:
    s = json.loads((P / "summary.json").read_text())
    h = json.loads((P / "hypotheses.json").read_text())
    c = json.loads((P / "comparisons_exploratory.json").read_text())
    r = json.loads((P / "robustness.json").read_text())
    meta = json.loads((P / "manifest.json").read_text())
    from evaluate_a6 import digest

    assert meta["source_sha256"] == digest()
    paths = meta["paths"]
    assert paths == 5000 and len(s) == 8 and len(c) == 32 and len(h["tests"]) == 9
    for sc, row in s.items():
        assert len(row) == 6
        for b, summary in row.items():
            with np.load(P / "raw" / f"{sc}__{b}.npz", allow_pickle=False) as z:
                assert json.loads(str(z["summary"])) == summary
                x = z["pnl"]
                assert x.shape == (paths,) and np.isfinite(x).all()
                mean = float(sum(x) / paths)
                var = float(sum((x - mean)**2) / (paths - 1))
                assert np.isclose(mean - .05 * var, summary["RA"], atol=1e-9, rtol=0)
                assert np.isclose(np.mean(np.partition(x, 250)[:250]), summary["ES5"])
                assert np.isclose(mean, summary["mean"])
                assert np.isclose(np.sqrt(var), summary["sd"])
    for a in c:
        row = s[a["scenario"]]
        assert np.isclose(a["point"], row["B5"]["RA"] - row[a["reference"]]["RA"])
    for t in h["tests"]:
        sc, comp = t["scenario"], t["comparison"]
        if comp.startswith("ES5("):
            assert np.isclose(t["point"], s[sc]["B5"]["ES5"] - s[sc]["B4"]["ES5"])
        if comp.startswith("RA("):
            a, b = comp[3:5], comp[10:12]
            assert np.isclose(t["point"], s[sc][a]["RA"] - s[sc][b]["RA"])
    pvals = np.array([t["p_value"] for t in h["tests"]])
    order = np.argsort(pvals)
    adjusted = np.minimum.accumulate((pvals[order] * len(pvals) / np.arange(1, len(pvals) + 1))[::-1])[::-1]
    assert np.allclose(np.minimum(adjusted, 1), np.array([t["q_bh"] for t in h["tests"]])[order])
    assert len(r["cells"]) == 48
    for row in r["cells"]:
        key = ('base', 'sigma_mult', 'A_mult', 'k_mult', 'obs_sd')
        name = 'robust_' + '_'.join(str(row[k]) for k in key) + '.json'
        assert json.loads((P / "raw" / name).read_text()) == row
        assert np.isclose(row["RA_B5_minus_B4"], row["RA_B5"] - row["RA_B4"])
    d = [v["RA_B5_minus_B4"] for v in r["cells"]]
    assert sum(v > 0 for v in d) == r["positive"] == 48 and np.isclose(np.median(d), r["median_diff"])
    print("PASS: 48 primary checkpoints, 32 comparison points, RA/ES5/mean/SD, "
          "H1–H4 points, BH arithmetic, source digest, 48 robustness rows")


if __name__ == "__main__":
    main()
