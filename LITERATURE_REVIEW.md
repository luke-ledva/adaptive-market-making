# Literature review (preliminary)

Status: **preliminary.** The sources below were located and their bibliographic details checked by web search during Phase 0. Only the publication details listed here were checked. Full texts were not read in every case, and the specific formulas attributed to each paper have not all been verified against the paper. Entries are marked where that matters. This review is not a systematic survey, and no claim of novelty is made.

## 1. Foundations used in this project

**Avellaneda, M. & Stoikov, S. (2008). High-frequency trading in a limit order book. *Quantitative Finance* 8(3), 217–224.** ([NYU copy](https://math.nyu.edu/%7Eavellane/HighFrequencyTrading.pdf); [EconPapers](https://econpapers.repec.org/RePEc:taf:quantf:v:8:y:2008:i:3:p:217-224))
The reservation-price and spread formulas for a dealer facing inventory risk, with an exponential model of order intensity in the quote distance. This project uses the same intensity family. The paper's approximation is the static baseline (B2).

**Guéant, O., Lehalle, C.-A. & Fernandez-Tapia, J. (2013). Dealing with the inventory risk: a solution to the market making problem. *Mathematics and Financial Economics* 7(4), 477–507.** ([arXiv:1105.3115](https://arxiv.org/abs/1105.3115); [HAL](https://hal.archives-ouvertes.fr/hal-01393110))
The exact solution under inventory bounds, reduced to linear ODEs, and closed-form approximations. The paper's formulas are the source of the exact benchmark (B3). This project's simulator validates them numerically in Milestone 1.

**Cartea, Á., Jaimungal, S. & Penalva, J. (2015). *Algorithmic and High-Frequency Trading.* Cambridge University Press.** ([publisher page](https://www.cambridge.org/9781107091146)). Graduate textbook covering market making and execution. The affiliation listed for Cartea differs between sources, so it is not cited for that. Chapters were not read for this review, so the specific results used in the design are to be cross-checked before use.

## 2. Order flow and price impact

**Cont, R., Kukanov, A. & Stoikov, S. (2014). The price impact of order book events. *Journal of Financial Econometrics* 12(1), 47–88.** ([IDEAS](https://ideas.repec.org/a/oup/jfinec/v12y2014i1p47-88..html); [arXiv:1011.6402](https://arxiv.org/abs/1011.6402)). Order-flow imbalance (OFI) as the main short-horizon driver of price changes, with a slope inversely proportional to depth. The design uses OFI as an observable for the controller's information set, and the same definition is implemented independently in this project.

## 3. Learning-based and adaptive market making

**Spooner, T., Fearnley, J., Savani, R. & Koukorinis, A. (2018). Market making via reinforcement learning. *AAMAS 2018*, pp. 434–442.** ([arXiv:1804.04216](https://arxiv.org/abs/1804.04216)). Temporal-difference reinforcement learning with tile-coded value functions, trained on a simulated order book built from historical equity data. The paper reports outperformance against simple benchmarks and against an online-learning approach. The reward includes an inventory penalty. The present project differs in that its controller is model-based (a parametric fill model and an explicit parameter estimator), not model-free. It is designed to be interpretable and to isolate the value of adaptation.

**Guéant, O. & Manziuk, I. (2019). Deep reinforcement learning for market making in corporate bonds: beating the curse of dimensionality. *Applied Mathematical Finance* 26(5), 387–452.** ([arXiv:1910.13205](https://arxiv.org/abs/1910.13205)). A model-based actor-critic method for quoting across many bonds in an Avellaneda–Stoikov-style model. Relevant as a reference for solving high-dimensional quoting problems. The paper's full text is subscription-restricted; the arXiv version was the one located.

## 4. Change detection and online inference

**Adams, R. P. & MacKay, D. J. C. (2007). Bayesian online changepoint detection. arXiv:0710.3742.** ([arXiv](https://arxiv.org/abs/0710.3742)). An exact online algorithm for the posterior distribution of the run length since the last change point, by message passing. The design uses this family of methods for the probability of a regime change. Its application to market-making volatility is the project's choice, not the paper's claim.

## 5. What this review does not yet cover (to search before the design freeze)

These topics matter for the design and were **not** searched in Phase 0. Each must be checked before the corresponding component is built:

- Estimation of fill probabilities and queue-position effects from order-book data (for the censoring treatment in the fill estimator).
- Adaptive or Bayesian parameter learning in market making specifically, including any published work on uncertainty-aware or shrinkage-based quoting.
- Robust market making under model misspecification (for H6).
- Empirical studies of volatility and spread regime changes in crypto or equity limit order books (for scenario design).
- The original Ho–Stoll (1981) dealer model, as the classical reference for inventory-based spreads.

## 6. Where this project's question differs

The research question is whether a controller that **estimates** market parameters online, **weights its estimates by their uncertainty**, and **responds differently to strong versus weak evidence of change** outperforms (a) fixed-parameter models that are optimal under their own assumptions and (b) a simple adaptive controller. The published work above addresses the optimal-control problem under known parameters (Avellaneda–Stoikov; GLFT), learning value functions without explicit parameter estimation (Spooner et al.), or learning policies for specific settings (Guéant & Manziuk). The combination tested here (explicit estimation, uncertainty-weighted shrinkage, change-detection-gated adaptation, and a comparison against a simple adaptive controller and an oracle) is the design's contribution. Whether it has precedents in the unsearched literature is open; the design says so and does not claim novelty.
