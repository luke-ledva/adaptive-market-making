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
