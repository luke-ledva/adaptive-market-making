# ruff: noqa: E501 — generated Markdown tables and prose retain complete lines.
"""Generate the A6 results report and figures from frozen, completed outputs; no simulation or tuning."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "results" / "a6"
F = ROOT / "reports" / "figures"


def main() -> None:
    s = json.loads((P / "summary.json").read_text())
    h = json.loads((P / "hypotheses.json").read_text())
    r = json.loads((P / "robustness.json").read_text())
    c = json.loads((P / "comparisons_exploratory.json").read_text())
    assert len(s) == 8 and all(len(v) == 6 for v in s.values()) and len(h["tests"]) == 9 and r["total"] == 48
    lines = ["# Results — amended A6 evaluation", "", "**Model-based findings, not evidence of tradable profitability.**",
             "", "A6 uses fresh seed 843062, 5,000 paths per cell and the frozen legacy hyperparameters with corrected",
             "covariance/identification logic. It is a post-audit amended experiment, not a new blind hypothesis test.",
             "The legacy findings are preserved in [reports/LEGACY_RESULTS.md](reports/LEGACY_RESULTS.md).", "",
             "The independent AI audit identified specification deviations: B5 has distinct fill-estimator memory,",
             "reset logic and a nonnegative quote-offset minimum, with a higher conditional uncertainty floor.",
             "A6 compares bundled implemented policies; it does not isolate the causal effect of shrinkage or",
             "change detection. S1 gradual drift was not evaluated. See [AUDIT.md](AUDIT.md).", "",
             "## Executive findings", "",
             "- B5 beats naive adaptive B4 in all eight primary scenarios and all 48 fixed robustness cells.",
             "- B5 loses to static Avellaneda–Stoikov B2 in all eight scenarios, and to static GLFT B3 in seven.",
             "- H1 non-inferiority fails; B5 mitigates the costs of naive adaptation but is not superior to static models.",
             "- H3 and H4 support relative improvement against B4; H5a does not show faster recovery.",
             "- S7/S7p remain noisy-volatility design failures: the controller clips most volatility quotes.", "",
             "![Corrected primary outcomes](reports/figures/a6_ra_by_scenario.png)", "",
             "## Primary risk-adjusted objective", "", "RA = mean(PnL) − γ/2 × sample variance(PnL); γ = 0.1.", "",
             "| Scenario | B1 | B2 | B3 | B4 | B5 | B6 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for sc, row in s.items():
        lines.append("| " + sc + " | " + " | ".join(f"{row[b]['RA']:.2f}" for b in ('B1','B2','B3','B4','B5','B6')) + " |")
    lines += ["", "## Hypotheses", "", "Paired path bootstrap, 2,000 resamples. Intervals are percentile intervals.",
              "A reported zero p-value means no resampled tail events (not a literal probability of zero).",
              "H6 is descriptive; p=1 conservatively enters the nine-member BH calculation rather than treating correlated",
              "fixed-grid cells as independent Bernoulli draws. BH does not establish external predictive validity.", "",
              "| Hypothesis | Scenario | Point | 95% interval | Decision |", "|---|---|---:|---|---|"]
    for t in h["tests"]:
        ci = t["ci95"]
        interval = f"[{ci[0]:.3f}, {ci[1]:.3f}]" if ci is not None else "descriptive only"
        decision = "supported" if t["supported"] else "not supported"
        if t["hid"] == "H6":
            decision = "descriptive threshold met; not inferential"
        lines.append(f"| {t['hid']} | {t['scenario']} | {t['point']:.3f} | {interval} | {decision} |")
    lines += ["", "## B5 compared with alternatives (exploratory, unadjusted intervals)", "",
              "| Scenario | B5−B2 | B5−B3 | B5−B4 | B5−B6 |", "|---|---:|---:|---:|---:|"]
    for sc in s:
        lookup = {a["reference"]: a for a in c if a["scenario"] == sc}
        lines.append("| " + sc + " | " + " | ".join(f"{lookup[b]['point']:+.2f}" for b in ('B2','B3','B4','B6')) + " |")
    lines += ["", "The only B3 improvement occurs in S7p, an observation-noise scenario in which both adaptive",
              "controllers are heavily clipped. It is not evidence of reliable market-regime estimation.", "",
              "## Robustness", "", f"B5 exceeds B4 in {r['positive']}/{r['total']} cells; median improvement {r['median_diff']:+.3f}.",
              f"Range: {min(x['RA_B5_minus_B4'] for x in r['cells']):+.3f} to {max(x['RA_B5_minus_B4'] for x in r['cells']):+.3f}.",
              "The grid reuses common random numbers: this is a descriptive stress-test count, not 48 independent confirmations.",
              "", "![Corrected robustness grid](reports/figures/a6_robustness.png)", "", "## Identification and clipping", "",
              "| Scenario | Policy | Median raw σ estimate | Mean clipped σ quote blocks (/800) | Mean unidentified update blocks (/799) |",
              "|---|---|---:|---:|---:|"]
    for sc in ('S0','S2','S7','S7p'):
        for b in ('B4','B5'):
            x = s[sc][b]
            lines.append(f"| {sc} | {b} | {x['raw_sigma_median']:.2f} | {x['clip_sigma_blocks_mean']:.2f} | {x['unidentified_blocks_mean']:.2f} |")
    lines += ["", "S7 truth is σ=2; S7p changes between 2 and 3. The noisy observed differences inflate variance;",
              "clipping at σ=8 is frequent. The original volatility model was intentionally retained in A6, so no claim of",
              "successful noise-aware estimation is warranted. The fill-side covariance correction and rank safeguard",
              "do not resolve all weak-identification problems; fallback variances are heuristic.", "",
              "## Validation and reproducibility", "", "Inventory-bounded GLFT (Q=10), with suspension and liquidation disabled: simulated CE=63.945, analytic CE=64.128 (0.286% gap).",
              "With the common risk layer enabled, that analytic optimum is not the evaluation target.",
              "The B2/B3 ranking reversal is explained by suspension in a controlled diagnostic.",
              "See `results/validation/a6_stateful.json` and [AUDIT.md](AUDIT.md).", "",
              "Machine-readable sources: `results/a6/manifest.json`, `summary.json`, `hypotheses.json`,",
              "`comparisons_exploratory.json`, `robustness.json`. Full simulated path arrays remain local/ignored.",
              "The previous convergence and ablation figures describe legacy controllers, not the A6 controller.", ""]
    (ROOT / "RESULTS.md").write_text("\n".join(lines))
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = np.arange(len(s))
    for i, (b, label, color) in enumerate([("B2", "B2 static AS", "#567b9e"), ("B3", "B3 static GLFT", "#17365d"),
                                          ("B4", "B4 naive adaptive", "#d49c52"), ("B5", "B5 A6", "#17836a")]):
        ax.bar(x + (i-1.5)*0.19, [v[b]["RA"] for v in s.values()], .19, label=label, color=color)
    ax.set_xticks(x, list(s))
    ax.set_ylabel("Risk-adjusted P&L (model units)")
    ax.set_title("A6: uncertainty-aware adaptation improves on B4, not B2")
    ax.legend(ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(F / "a6_ra_by_scenario.png", dpi=170)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 3.7))
    diffs = [v["RA_B5_minus_B4"] for v in r["cells"]]
    ax.bar(np.arange(1,49), diffs, color=["#17836a" if i < 24 else "#597c9c" for i in range(48)])
    ax.axhline(0, color="black", linewidth=.9)
    ax.axhline(r["median_diff"], color="#c47c24", linestyle="--", label="Median improvement")
    ax.set_xlabel("Fixed perturbation cell (S0 first, S2 second)")
    ax.set_ylabel("RA(B5) − RA(B4)")
    ax.set_title("A6: positive differences across all 48 related stress cells")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(F / "a6_robustness.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
