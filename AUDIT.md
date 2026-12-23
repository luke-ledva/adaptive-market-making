# Audit record

This is a self-audit. It is not an independent review. Phase 11 of the brief asks for an independent adversarial audit,
which has **not** been done.

## Reproduction from a clean clone

Done. A fresh clone of the committed state (`git clone`) was installed into a new Python 3.12 environment with
`uv pip install -e ".[dev]"`. Results: 29 tests passed, `ruff check` clean, `mypy src/amm` clean.

The locked results in `results/l/` were produced by `scripts/evaluate.py --set L --paths 5000 --robust` from the frozen
configuration. The hypothesis file was then recomputed from the saved arrays (`--recompute`), which does not rerun any
simulation. The robustness file is unchanged since it was written.

## Checks performed

- Analytic GLFT: the closed-form optimum matches the reference project's 64.13 at γ = 0.1 (test). The matrix exponential
  matches the eigen-solution (test). The batch solver matches the single-parameter solver (test).
- Symmetric closed form: 68.635 at γ = 0.1, k = 1.5, A = 140 (test).
- Simulator: the uncapped symmetric policy matches its exact discrete-time value within three standard errors at every
  resolution (validation JSON).
- Inventory bound: no path leaves [−Q, Q] (test).
- Common random numbers: two policies with the same seed see the same draws (test).
- Oracle sanity: B6 equals B3 where the true parameters equal the nominal ones (S0, S4, S5, S7). Observed in the locked run.
- Certainty-equivalent standard error: matches a path bootstrap for a Gaussian sample; stable under a large location shift
  (tests/test_ce_se.py).
- Multiple testing: BH q-values reproduced by hand on a small example (test).
- Fit check: a quadratic refinement on a known ridge flagged every path as unidentified, as designed.

## Defects found during the audit and how they were handled

1. **CE standard error used the mean's SE.** Corrected to the delta method (amendment A3); validation rerun; same CE values
   (same seeds), new SE fields. The earlier file was overwritten, and DESIGN.md records that.
2. **Volatility history dropped the final block incorrectly.** The last row was never filled. Trimmed; documented in the
   engine.
3. **H5b drew two separate resamples for the interval and the p-value.** Both were valid resamples, but the code now uses
   one draw. The hypothesis files were recomputed from the saved arrays; the simulations are unchanged.
4. **H6 was left out of the Benjamini–Hochberg family.** It is now the ninth member, as the design specifies. The q-values
   were recomputed; every supported test stays supported.
5. **Recovery median for H5a is a tie in 10-step units.** Both policies recover in the same block for most paths. This is
   a genuine null at the frozen settings, not a bug. Checked against the raw volatility histories.
6. **A direct maximum-likelihood cross-check of the fit did not converge.** Not resolved. The surface fit was checked only
   qualitatively. This is an open check.
7. **`fills_per_day` is misnamed.** It is total fills per path over the horizon, which is one day in this model's units.
   Documented in DATA_DICTIONARY.md; not renamed, to keep the locked outputs unchanged.
8. **Divergence counter reads zero everywhere.** The clipping safeguard prevents non-finite offsets, so the counter is zero
   by construction. The number of blocks in which clipping was active was not recorded. This is a gap in the reporting.
9. **Lint and type findings** from new code were fixed before the locked run where possible and recorded in commit history.

## Open items

- Independent adversarial audit (Phase 11): not done.
- Bootstrap coverage check on a known difference (DESIGN §8.3): not done.
- Calibration to order-book data (Phase 5): not done.
- Dashboard (Phase 8): not built.
- Clipping-activation count (item 8 above): not recorded.

## Independent adversarial audit (post-run, commit bd533bd, re-checked at 754fbef)

Performed by a fresh agent with read-only access to a git export of the repository, scratch-only outputs, and no
change to repo files. Full scope and reproduction scripts are kept in the scratch area; the findings are summarised here.

### Critical

1. **Covariance scale in `fit_surface` (src/amm/estimators.py:78-80).** The inverse information is divided by h²
   instead of multiplied by h², overstating variance by 1/h⁴ = 256. The inverse of the forgetting-weighted information
   also overstates variance by (1+ρ) ≈ 2. Consequence: median cov_kk = 64 (non-PD fallback), so the B5 shrinkage weight
   on k is about 0.01 and k stays at its nominal value. With corrected scaling (400-path diagnostic, seed 20000), B5−B3
   moves from +0.74 to −2.87 in S0 and from +1.89 to −1.36 in S2; B5−B4 in S7 falls from +3.1 to +1.4. The H1
   non-inferiority margin is 1.19 RA units, so H1 is at risk. **The locked results use the legacy (defective) mode.**
   Correcting this requires a pre-registered amendment and a new locked run; it is not an edit to the locked results.
2. **H3/H6 interpretation under sparse observation (S7).** Median σ̂ is about 19 for B4 and 19 for B5 against a true
   value of 2. The stability clip at 8 binds in 96–99% of blocks, so both controllers quote with σ = 8. The S7 B5−B4 gain
   therefore runs through the fill-side channel (finding 1), not through uncertainty-aware volatility estimation. This
   was not disclosed in RESULTS.

### Major

3. **Analytic validation covers a different simulator.** `scripts/validate_simulator.py` uses `simulate_table`, which
   has no suspension, adverse selection or observation. The engine that produces all B1–B6 results gives CE = 43.51
   against 64.13 analytic at c_liq = 0 (−32%). Disabling the suspension rule gives 63.90. The validation claim applies
   only to `simulate_table`.
4. **The explanation of the B2 > B3 RA ranking in S0 is wrong.** With suspension disabled at c_liq = 0.05, B3 RA = 63.60
   and B2 = 60.86; with suspension enabled, B3 = 59.88 and B2 = 60.80. The reversal comes from the risk layer's
   suspension rule, not from the liquidation charge or CE optimality.
5. **BH family count.** `evaluate.py` says nine primary tests, but `hypotheses()` produces eight. H6 was appended to
   `results/l/hypotheses.json` after the run (q = 7.6e-8). Recomputing from the locked raw arrays gives eight rows. No
   conclusion changes; this is a reproducibility/documentation defect.
6. **Identification flag not implemented.** DESIGN §5.1 requires flagging a condition number above 1e4. The committed
   code has no such flag. RESULTS §4 states that the synthetic check flagged every path; that cannot be reproduced from
   the committed code. (The flag in `scripts/estimator_validation.py` is variance-based and exploratory.)

### Minor

7. Quadratic refinement differs systematically from exact weighted MLE (−0.06 in log k, −0.09 in log A; SD of difference
   0.04). Small relative to estimator SD.
8. Variance of log σ̂ uses 1/(2 n_eff) instead of 1/(2 R_q n_eff). Effect on the weight is negligible.
9. The H5a recovery band (±20% within a fixed window) is not in DESIGN §6.3. The median B4−B5 difference moves with band
   width; the mean difference is negative for all bands, so "not supported" is robust.
10. `resolution_check.py` docstring says physical time is fixed, but the step cap (200) and per-step counters are not
    scaled; whether the cap binds was not verified.
11. Documentation nits: CONVERGENCE table cell "16,000 steps" should be a mean; RESULTS gives frozen commit f3a13ed while
    `frozen.yaml` gives 422cd25; `fills_per_day` is total fills per path over T = 1; DESIGN §8.3 says "nine".
12. Full-observation realised variance excludes adverse-selection jumps (documented as A4(10)).
13. The exploratory coverage check takes its truth from a 60k-path run with its own Monte Carlo error, not accounted for.

### Checked and correct

GLFT matrix and offsets (independent HJB numerical check to 5e-9); batch solver vs scalar (3e-16); eigendecomposition vs
matrix exponential (≤1e-10); log-sum-exp CE, ddof=1 risk-adjusted, delta-method SE (0.067 vs bootstrap 0.071); paired
bootstrap shares path indices; BH; sign test (H6 p = 5.0e-8 for 42/48); block likelihood; engine ordering and
common-random-number design; the B4 S0 reproduction (50.6989); test suite (29 pass on the audited export).

### Overall

Solid: GLFT derivation and implementation, analytic CE, the engine's CRN design, the paired bootstrap, BH and sign tests,
and the arithmetic of the reported tables. Robust: B4 is below B3 in S2 and S3 (H2 not supported), and that finding does
not depend on the covariance defect. **Not supported as stated:** the headline that uncertainty-aware B5 beats B3 and
B4. Its gains (H1 in S0, H3 and H4 under noise and stress, the H6 cell pattern, and the S2 edge over B3) run through the
covariance defect and the σ clip. Publication claims about B5 need a pre-registered amendment (A6) and a locked rerun.
The locked files were not edited.

### Re-audit addendum (HEAD b93a57a)

- The σ-only comparison in `reports/B5_COMPARISON.md` cannot separate the volatility and fill channels. Under the
  covariance defect the fill side is pinned at nominal, so full B5 is expected to match σ-only B5 by construction. The
  claim that the S2 gain is "volatility channel" is therefore unsupported.
- Under sparse observation (S7), median σ̂ is about 19 for both B4 and B5 against a true value of 2, and the clip at 8
  binds in 96–99% of blocks. This was not discussed in the reports before this addendum.
- The identification flag in `scripts/estimator_validation.py` is variance-based, not the condition-number rule in
  DESIGN §5.1. It is a documented deviation, not the pre-registered rule.
- RESULTS.md still carries the original headline B5 claims. It must not be cited for B5 until the amendment and rerun
  are done.

### A6 correction work (local working clone; amended evaluation not yet complete)

- Original locked outputs preserved at `results/l/` and in source commit `de46684`; the original B5 claims are superseded.
- Grid covariance transform corrected in A6, including the weighted-trial scalar sandwich factor; new tests
  compare exact quadratic curvature at two grid widths. The flag rejects poorly conditioned local information
  and a structurally ill-conditioned active-exposure Gram matrix. Grid-boundary fallback is a heuristic, not
  calibrated uncertainty. The independent numerical fit on the high-variation synthetic dataset agrees approximately
  (objective gap 0.0395); weak variation can yield a boundary MLE despite an interior approximate fit.
- Stateful validation at primary dt, 100,000 paths, zero liquidation charge, suspension off: CE 63.9449 vs
  analytic 64.1285 (0.286% relative discrepancy, within the original 0.5% criterion). With suspension on the
  comparison is not an analytic optimality check.
- A6 tracks raw clipping frequency and magnitude and identification flags. S7 noise contamination remains a
  pre-specified design limitation, not silently fixed. The dashboard defaults to A6 and labels the legacy option.
- H6 is a descriptive robustness grid; nominal binomial p assumes independent cells and is not inferentially valid
  with this fixed grid and common seeds. A6 uses p=1 for H6 in the full nine-test BH arithmetic family.
- Run checkpoints are bound to code and configuration SHA-256, preserve separate output paths, and can resume.
- Fresh external adversarial audit and results-level publication review remain open until the amended run finishes.
- B2/B3 reversal verified on 20,000 diagnostic paths, with liquidation charge fixed at 0.05: without suspension,
  B2 RA 60.993 and B3 RA 63.782; with suspension, B2 RA 60.909 and B3 RA 59.654. This isolates the risk-layer
  effect rather than attributing it to the objective or liquidation charge. Machine-readable validation is
  `results/validation/a6_stateful.json`.

### A6 completed evaluation and reporting cross-check (23 December 2026)

- The 48 primary policy/scenario checkpoints and 48 robustness cells completed on the frozen code and seed
  843062. `scripts/check_a6_outputs.py` verifies the source digest, primary checkpoint summaries, independently
  recomputed mean/SD/RA/ES5, 32 comparison points, H1–H4 points, BH arithmetic and robustness summaries.
  This is a separate arithmetic check by the implementing assistant, not a fresh external adversarial audit.
- Corrected B5 exceeds B4 in all eight primary scenarios and all 48 robustness cells, but never exceeds B2
  and exceeds B3 in only one noise-contaminated scenario. The stationary non-inferiority claim fails.
  Relative stress-risk improvement is not evidence of beating the static alternatives.
- S7 and S7p volatility estimates remain severely inflated and the volatility cap binds in most blocks.
  These are unresolved limitations, not evidence of robust volatility inference.
- All corrected result files are under `results/a6/`; `RESULTS.md` and README now foreground A6.
  `reports/LEGACY_RESULTS.md` retains the original report, and legacy ablations/convergence are explicitly labeled.
  No additional parameter tuning or result-driven simulations were performed during reporting.
- A6-specific controller-difference resolution robustness and a fresh independent audit are still open.
  Legacy resolution checks cannot substitute for amended-controller convergence.
  The original and amended evaluations are both observed; neither is a new blind confirmatory test.

### Supplemental reporting review (23 December 2026, same implementing assistant)

- Recomputed H5a from saved raw volatility histories: median recovery was 630 primary steps for both
  B4 and B5; 0% and 0.12% respectively did not recover within the window. H5b was independently computed
  as 0.546658 strong-flagged quote blocks per 1,000 simulation steps (not distinct regime-change episodes).
- The reported percentile-bootstrap tail proportions can equal zero. As a reporting sensitivity only,
  replacing zero by 1/2001 before BH gives q = 0.001124 for all four supported inferential rows, and
  leaves the other five rows at q = 1. This is not an exact or separately calibrated p-value test.
  The frozen inference files were left intact. Hypotheses and verdicts are unchanged.
- The comparative benchmarking report formerly referred to a superseded B5 result. It now cites A6,
  acknowledges overlap with market-maker-rs, and distinguishes the controlled research question from
  execution realism and claims of universal novelty. BENCHMARKS.md spells out the corrected configuration;
  legacy no-config defaults must not be used to reproduce the amended results.

### Completed A6 controller resolution diagnostic

- Fresh diagnostic seed 843063, 2,000 paths per policy and three time grids; physical time scales fixed.
  All six scenario/grid comparisons favor B5 over B4 and B3 over B5; paired percentile intervals exclude zero.
  B5−B4 ranges from +6.54 to +7.46. S0 B5−B3 varies from −2.62 to −3.79, so exact effect-size convergence
  is not established. Only S0 and S2 were tested; no B2 comparisons were made here.
- Results: `results/resolution/a6_resolution.json`; report: `reports/CONVERGENCE_A6.md`. This diagnostic
  does not alter the completed A6 experiment, and is not an independent adversarial audit.

### Separate AI reviewer — final pre-publication audit (23 December 2026)

Verdict: conditional pass as an exploratory post-audit comparison of the implemented bundled policies, not evidence that uncertainty handling alone causes the gain. Independent output consistency/source-digest checks and 34/34 tests passed; no material arithmetic error or reversal verified. The CI installation omitted dashboard dependencies; fixed without changing simulator code.

- B5 permanently floors quoted offsets at zero, with a higher conditional positive floor when uncertain. This was not explicit in the original design. The reviewer used fresh seed 917364, 400 paired paths at primary dt, and compared the implemented rule with a conditional-only floor. S0 and S6 had exactly zero change and no negative raw offsets; S7 difference +0.0484 (95% interval [-0.0502, +0.1481]), S7p +0.0450 ([-0.0638, +0.1402]). Negative offsets outside uncertainty occurred in 922 and 917 of 320,000 quote-path blocks respectively. These diagnostics do not establish equivalence or grid-wide harmlessness.
- B4 and B5 differ in fill half-life (8,000 vs 2,000), memory reset and quote floor; B5 is a bundled policy, not an isolated uncertainty ablation. Unidentified estimates use a heuristic fallback variance and may still adapt.
- S1 gradual drift was not evaluated. High-inventory suspension is absorbing because no fills can change inventory while suspended. S5/S6 volatility strips own fill jumps by construction; this is not generally observed in real markets. GLFT validation uses Q=10, no suspension, no liquidation, not unconstrained inventory.
- The four zero bootstrap tail proportions survive the conservative finite-resolution floor and even Bonferroni adjustment (9/2001 ≈ 0.0045); this is a reporting sensitivity only, not formal finite-sample calibration.
- Frozen executable source, manifest and research outputs untouched. Matched floor/memory/shrinkage ablations remain future work. A new locked rerun is not required to report the actual implemented policies with these qualifications.
