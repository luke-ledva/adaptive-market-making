# Notices and attribution

This project's own code is MIT-licensed (see `LICENSE`).

**Reused formulas.** The Avellaneda–Stoikov and Guéant–Lehalle–Fernandez-Tapia quote formulas and the closed-form
symmetric benchmark in `src/amm/glft.py` and `src/amm/policies/` are re-implemented from the same published sources
used in the author's `market-making-simulator` repository (MIT, copyright 2026 Luke Ledva). Code was not copied
verbatim; the formulas were re-derived and checked against that project's published numbers.

**Not reused.** `order-book-alpha-research` has no licence file and no code is taken from it. The order-flow imbalance
is implemented from Cont, Kukanov & Stoikov (2014).

**Third-party data.** No third-party data are included in this repository. See `DATA_FEASIBILITY.md`.
