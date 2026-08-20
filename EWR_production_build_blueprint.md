# Production Objective

The production target is a timestamped market-state measurement system that emits, for each decision time `t` and horizon `H`, the installed ability of the current liquid derivatives menu to distinguish future worlds under deployable-capital constraints. The system is not a pricing library, a hedge recommender, or a forecast engine. It is an upstream research-governance instrument.

The daily production hierarchy should be fixed and layered:

1. The atomic object is the capital separation function `κ_t,H(ω,ω')`.
2. The first global object is the pairwise separation matrix `K_t,H` over a declared world library.
3. The first local object is the resolution tensor `G_t,H(z)` on an observable chart atlas around the current state.
4. The first governance object is the budget-indexed executable partition `Π_t,H(B)`.
5. The first decision object is the thesis scorecard: resolution, contamination, minimum capital-to-isolation, admissibility status, and dominant blocking constraints.
6. The primary user artifact is the institutional memo. The dashboard is secondary and must only support the memo.

Each production run must emit one memo per horizon and one machine-readable package. The memo is what the institutional user consumes. It must answer five questions without ambiguity:

- Which world distinctions are currently cheap to isolate?
- Which are expensive but still feasible?
- Which are blind under current menus and constraints?
- Which target theses are contaminated by nuisance directions even if their forecast scores are high?
- Which additional instruments would most refine the executable partition?

The core emitted object stack should therefore be all of the above, not one of them. A build that emits only `G`, only `κ`, or only the partition is incomplete. The correct production stack is `K -> G -> Π(B) -> thesis gates -> memo`.

# Core Emitted Objects

At each timestamp `t` and horizon `H`, the system emits the following persisted objects:

1. `K_t,H[a,b]`: minimum deployable capital required to separate world node `a` from world node `b` by one standardized unit of horizon liquidation value under current admissible constraints.
2. `G_t,H(z_0)`: local resolution tensor at the current state `z_0`, plus eigenvalues, eigenvectors, kernel estimate, and blind-subspace confidence scores.
3. `Π_t,H(B)` for a fixed institutional budget ladder `B in {250k, 500k, 1mm, 2.5mm, 5mm, 10mm}`: connected components of the unresolved graph under budget `B`.
4. `R_t(u) = u' G_t u` for every canonical thesis direction and every queued thesis.
5. `χ_t(u,v)` and cone-level nuisance contamination scores for each target direction against the declared nuisance library.
6. `C*_t(u,N)`: minimum capital-to-isolation for target direction `u` under nuisance cone `N`.
7. Thesis status labels:
- `ACCEPT`: target is executable and contamination-feasible.
- `REROUTE`: target is executable only with a different menu or horizon.
- `KILL`: target is non-separable or cap-infeasible under current constraints.
- `UNIDENTIFIED`: data quality or chart stability is insufficient to identify the object.
8. Constraint diagnostics:
- active liquidity caps
- active margin caps
- active concentration caps
- active contamination caps
- quote coverage failures
- solver instability flags
9. Menu refinement diagnostics:
- marginal partition refinement from adding each candidate contract family
- shadow price of missing strikes or maturities
- contract duplication invariance checks
10. Failure artifacts:
- chart under-resolved
- quote set too sparse
- admissible set empty
- tensor disagreement
- perturbation instability
- benchmark equivalence

The institutional user consumes one memo with three panels and one table:

- Panel 1: budget-indexed executable partition heatmap on the current world atlas.
- Panel 2: leading and trailing resolution eigenmodes with economic labels.
- Panel 3: thesis queue with accept, reroute, kill, or unidentified.
- Table 1: top executable distinctions, top blind distinctions, top contamination couplings, and the minimum menu expansion that would matter.

# Best First Market Domain

The best first market domain is `SPX listed options plus the front E-mini S&P future and cash financing`, run on an end-of-day replay with a primary horizon of `5 trading days`.

That is the correct first domain, not ETF options, not rates options, not FX, not VIX-first, and not a hybrid cross-asset menu.

Reasons this is the strongest first domain:

- It has the deepest and cleanest listed option surface in the public domain.
- The strike and expiry lattice is dense enough that algebraic span metrics are often flat while frictional expressibility still changes sharply.
- European cash-settled index options avoid borrow, early exercise, dividend microstructure, hard-to-borrow contamination, and ETF creation-redemption noise.
- The front ES future gives a cheap linear delta anchor so the options menu is not forced to carry level exposure inefficiently.
- Public delayed data is feasible and auditable.
- The domain is already institutionally legible to macro-vol and index-option desks.
- It is the best setting to prove the key claim: EWR moves on dates when classical span metrics are flat.

Why the alternatives lose:

- `ETF plus options` loses because borrowability, creation-redemption frictions, and American exercise contaminate the primitive before the category is proven.
- `Rates options` loses because public-data quality, OTC substitution, and model dependence are too high for the first decisive demonstration.
- `FX options` loses because the real menu is OTC and institution-specific.
- `Listed vol products first` loses because settlement mechanics and path-dependent interpretations create unnecessary fragility before the core object is validated.
- `Hybrid cross-asset menus first` lose because they create chart-arbitrariness risk and dilute the flagship result.

The first production market state should therefore be: current SPX option surface from roughly `10 to 60 DTE`, current front ES future, current funding curve, and a five-day horizon liquidation state.

# Minimum Viable Build

The minimum viable build must still be capable of a decisive empirical result. The right MVP is narrow but severe:

- Market: SPX options with `10-60 DTE`, plus front ES future.
- Timestamp: end-of-day official close snapshot.
- Primary horizon: `H = 5 trading days`.
- World chart: four observable coordinates at horizon `H`.
- Canonical theses: four fixed directions.
- Optimization: LP pairwise engine plus SOCP contamination-constrained thesis engine.
- Data: public delayed quotes, contract metadata, rates, and public margin-rule emulator.

The exact MVP world chart is:

- `x`: SPX forward log return over the next five trading days.
- `a`: 30-calendar-day ATM implied total variance at horizon `H`.
- `s`: 25-delta downside skew at horizon `H`, defined as put-wing implied vol minus ATM implied vol.
- `tau`: 60d minus 30d ATM total variance at horizon `H`.

That chart is small enough to stabilize and rich enough to prove the category. Do not add relative-growth, rates, credit, or VIX state to the MVP.

The canonical thesis library for the MVP is fixed and non-negotiable:

- Pure downside without vol regime shift.
- Pure short-end vol repricing without spot crash.
- Pure skew steepening at roughly unchanged ATM vol.
- Pure term-slope steepening at roughly unchanged spot and ATM vol.

The MVP instrument menu is:

- SPX weeklies and monthlies from `10 to 60 DTE`.
- Delta buckets between `0.05` and `0.95`.
- ES front future.
- No OTC instruments.
- No path-dependent exotics.
- No VIX products in MVP.

The MVP admissibility layer must already include:

- entry spread crossing
- exit spread reserve
- open-interest-based size caps
- volume-based size caps
- concentration caps by expiry and strike bucket
- public margin-rule emulator for shorts and spreads
- financing carry on premium and margin
- contamination cap inside the feasible set

The MVP data filters should be hard:

- both bid and ask present for short eligibility
- positive bid for short eligibility
- quoted width less than `15%` of mid for ATM region and less than `25%` of mid for wings
- open interest at least `500` for short eligibility
- trailing daily volume at least `50` for short eligibility
- long-only eligibility allowed for some wing options if ask quality passes
- stale quote rejection if timestamp deviates materially from the official close snapshot

The MVP must already produce:

- pairwise separation matrix on a declared local scenario atlas
- local tensor and eigensystem
- budget-indexed partition
- thesis gating memo
- flat-rank divergence study on matched dates
- failure artifacts when identification fails

Anything less is not an MVP for this project. It is a toy.

# Thesis-Grade Build

The thesis-grade build expands only after the MVP has won the flagship result.

The thesis-grade menu expansion path is:

- `SPX + ES` as the core
- add `VIX futures and options`
- add `NDX/QQQ options` for relative growth and dispersion structure
- add `RUT` if small-cap spread matters
- add `SOFR/Treasury futures options` for front-end and curve shocks
- add `HYG/LQD options` or institutional credit derivatives for spread state

The thesis-grade world chart becomes an eight-dimensional observable atlas:

- broad equity level
- relative growth versus broad market
- short-end ATM vol
- downside skew
- vol term slope
- front-end rate level
- curve slope
- credit spread proxy

The thesis-grade engine adds:

- intraday replay mode
- full historical state cloud
- dynamic menu-expansion counterfactuals
- richer nuisance cones
- portfolio-level house-margin plugin
- cross-horizon consistency checks across `5d`, `10d`, and `21d`
- menu-value decomposition for additional contract families

The thesis-grade infrastructure is a deterministic research instrument, not a monolithic notebook:

- data ingestion service
- quote normalization and quality service
- scenario-atlas builder
- arbitrage-free surface completion engine
- payoff cube builder
- constraint compiler
- convex solve farm
- memo generator
- dashboard renderer
- artifact registry and run manifest store

The thesis-grade SSRN package should be three linked artifacts released together:

- Main paper: category, theory, and flagship flat-rank divergence result.
- Online appendix: full optimization definitions, falsification suite, nulls, ablations, and kill tests.
- Reproducibility package: pinned manifests, code commit hash, solver configs, sampled public-data snapshots where licensing permits, and SHA-256 artifact trail.

Do not submit a theory-first SSRN draft before the flagship empirical result exists. The paper should land only when the empirical object can survive hostile substitution tests.

# World Representation

The correct first-build world is not a terminal cash-flow state. It is a `future market state at horizon H sufficient to conservatively liquidate the current listed menu`.

For the SPX-first build, the horizon state is represented by four observable coordinates:

- `x`: forward log-return
- `a`: 30d ATM total variance
- `s`: downside skew
- `tau`: 60d-30d ATM total variance slope

This choice solves the ontology problem. It matches what matters for the liquidation value of current SPX options held for five trading days. It avoids arbitrary latent-factor state space. It is observable, economically interpretable, and tied directly to the listed menu.

The chart stability problem is solved by using an `observable atlas with deterministic surface completion`, not a raw strike grid and not a free-form latent model.

The build should use this exact world-construction procedure:

1. Fit an arbitrage-free SSVI or eSSVI surface to each daily SPX close snapshot.
2. Extract the four chart observables from the fitted surface.
3. Transform each coordinate into quantile-normalized atlas coordinates using the rolling empirical CDF from a long historical sample.
4. Build local scenario nodes in quantile space around the current state using a sparse symmetric design.
5. Map each node back to observable coordinates.
6. Complete the full future surface by solving a deterministic minimum-curvature arbitrage-free completion problem that matches the target observables and remains as close as possible to the conditional median residual surface.

The completion problem is essential. Without it, the chart is underdetermined. With it, every world node corresponds to a unique arbitrage-feasible surface and therefore to a unique liquidation value for every listed option in the current menu.

The scenario library must have two layers:

- `Local atlas`: dense nodes around the current state for tensor estimation and thesis gating.
- `Historical cloud`: medoids of realized horizon states from prior years for long-range pairwise separation and partition topology.

The nuisance library must also be fixed and explicit:

- all canonical directions other than the target
- the local blind-subspace estimate
- basis perturbations corresponding to pure spot, pure vol, pure skew, and pure slope
- one residual-surface nuisance direction capturing completion-model slack

Do not let the system invent nuisance directions opportunistically after seeing results. The nuisance basis must be versioned up front.

The invariance requirement is operational:

- smooth reparameterizations of the chart are allowed
- acceptance decisions must be computed in chart-invariant tangent space
- tensor estimates must be cross-checked by finite-direction probes
- if chart replacements change decisions materially, the memo must say `primitive not identified`

# Instrument Menu and Constraints

The production menu and admissible set must be specified in the same document version as the world chart. No silent hand edits.

Instrument menu for the first build:

- SPX calls and puts with `10-60 DTE`
- front ES future
- cash account with funding curve

Instrument eligibility:

- both bid and ask required for short eligibility
- long-only eligibility allowed if ask quality passes
- zero-bid options can never be short-eligible
- open interest and volume thresholds must be sign-specific
- stale quotes are excluded
- duplicated contracts are collapsed before optimization

The deployable-capital objective must be conservative. Use:

`C_t(w) = long_premium + entry_spread + impact_reserve + initial_margin + financing_reserve - haircut_short_credit`

with the short-credit haircut strictly less than one. Do not let short premium fund the book one-for-one.

The cost terms should be defined as follows:

- `long_premium`: ask times long quantity
- `entry_spread`: one-way half-spread to full-spread crossing depending on liquidity tier
- `impact_reserve`: convex piecewise-linear function of size relative to open interest and daily volume
- `initial_margin`: max of rule-based short-option margin and stress-scenario portfolio loss reserve
- `financing_reserve`: SOFR plus house add-on on premium and margin over horizon `H`
- `haircut_short_credit`: capped recognition of short premium proceeds

The admissible set must include:

- per-contract max size from open interest
- per-expiry gross vega cap
- per-strike concentration cap
- gross gamma cap in the nearest expiry bucket
- total gross premium cap
- total gross margin cap
- minimum lot sizes
- allowed strategy families if compliance requires them

The contamination cap must live inside the admissible set. This is one of the three make-or-break upgrades.

For a target local direction `u` with nuisance basis matrix `N`, use a relative SOCP contamination constraint:

`||W_N^{1/2} N' J(z_0)' w||_2 <= rho * u' J(z_0)' w`

where `rho` is the maximum tolerated nuisance-to-target exposure ratio and `W_N` weights the nuisance directions by institutional seriousness.

This is the correct implementation because:

- it makes contamination a feasibility condition rather than a post-trade comment
- it is convex
- it scales with target strength
- it handles multi-direction nuisance cones rather than one nuisance vector at a time

The local cap is necessary but not sufficient. Add a global scenario cap on explicit nuisance pairs:

`|(P(omega_j^+) - P(omega_j^-))' w| <= c_j` for all nuisance pairs `j`

This prevents portfolios from looking locally clean while creating large off-chart nuisance exposures.

The first-build margin engine should be a public deterministic emulator:

- strategy-based short-option margin floor
- stress scenario reserve across spot and vol shocks
- spread recognition for capped-risk structures

The thesis-grade margin engine upgrades to:

- house portfolio margin plugin
- cross-product offsets
- concentration add-ons
- liquidity add-ons by size

Borrow constraints are irrelevant in the SPX-first build and must not be invented to appear complete. Add borrow only when ETF or single-name menus enter later.

# Optimization Engine

The production engine should be a staged `LP + SOCP` architecture.

Exact global pairwise separation is solved by linear programming because the first-build cost and admissibility set are polyhedral after standard epigraph reformulations.

For world pair `(a,b)`, solve two sign-specific LPs and take the minimum:

Minimize `C_t(w)`

Subject to:

- `(P_a - P_b)' w >= 1`
- liquidity caps
- concentration caps
- margin epigraph constraints
- financing and premium definitions
- compliance constraints

Use long-short split variables, explicit epigraphs for margin and impact, and a fixed deterministic tolerance regime.

For thesis gating with nuisance control, solve an SOCP:

Minimize `C_t(w)`

Subject to:

- `u' J(z_0)' w >= 1`
- `||W_N^{1/2} N' J(z_0)' w||_2 <= rho * u' J(z_0)' w`
- global nuisance-pair caps
- liquidity, margin, concentration, and compliance constraints

This engine yields `C*_t(u,N)`, the minimum capital required to isolate target direction `u` against nuisance cone `N`.

The budget-indexed partition is built from pairwise LP outputs:

1. Compute `K_t,H[a,b]` on the world graph.
2. Form the unresolved graph with edges where `K_t,H[a,b] > B`.
3. Take connected components as the cells of `Π_t,H(B)`.

The local tensor must not rely on one fragile estimator. Use a dual-estimator design.

Estimator A is analytic:

- regularize the local cost with a small smooth quadratic component
- construct local metric `M_t`
- compute `G_analytic = J' M_t^{-1} J`

Estimator B is probe-based:

- choose a spherical design of tangent directions `u_k`
- solve local isolation costs `C*_t(u_k,N=0)` for small standardized displacements
- fit the PSD matrix `G_probe` so that `u_k' G_probe u_k` matches the inverse-squared local separation costs

The production tensor is accepted only if the disagreement score is small:

`d_G = ||G_analytic - G_probe||_F / ||G_analytic||_F`

If `d_G` breaches threshold, emit `tensor disagreement` and treat the local object as unidentified.

What is solved offline:

- historical surface fitting
- chart quantile maps
- conditional median residual-surface completion templates
- stress scenario library
- benchmark and null calibration

What is solved online each run:

- quote filtering and menu manifest
- payoff cube at current world library
- pairwise LP batch
- local SOCP thesis solves
- tensor probe solves
- partition graph
- memo generation

What must be cached:

- payoff cube by menu hash and scenario hash
- Jacobians
- stress exposure matrices
- warm starts by neighboring date
- historical matched-date candidate pairs

Numerical instability monitoring must include:

- primal feasibility
- dual feasibility
- duality gap
- active-set churn across nearby dates
- one-tick perturbation sensitivity
- chart-node resampling sensitivity

If the engine cannot pass these checks, the artifact is a failure artifact, not a smoothed estimate.

# Flagship Empirical Result

The flagship result is:

`Matched-date flat-rank divergence with ex-post contamination validation in SPX.`

That is the single empirical result the entire build should be optimized around.

The exact study design is:

1. Build a library of matched SPX dates with:
- nearly identical strike-expiry menu Jaccard similarity
- identical or near-identical algebraic span rank
- identical Greek-space rank at the current surface
- similar instrument-count and notional summaries
2. On each matched date pair, compute EWR for the four canonical thesis directions.
3. Measure the change in minimum capital-to-isolation, contamination-feasible status, and smallest eigenvalues of the tensor.
4. Build standardized minimum-capital thesis portfolios on each date.
5. Score their realized five-day P&L decomposition into target component and nuisance component using realized horizon state moves.
6. Test whether EWR predicts cleanliness of expression when rank, contract count, and naive cost screens do not.

The key charts are:

- matched-pair scatter: `Delta log capital-to-isolation` versus `Delta span rank`
- time series of trailing minimum eigenvalues around major event windows
- before-after executable partitions for selected matched dates
- boxplots of realized nuisance-to-target P&L ratio by EWR quintile
- confusion matrix for thesis accept or kill decisions against ex-post contamination outcome

The exact statistics should be:

- median matched-pair change in `log C*_t(u,N)` for canonical theses
- fraction of matched pairs where EWR changes by more than `2x` while span rank is unchanged
- out-of-sample AUC for predicting clean versus contaminated thesis outcomes
- incremental explanatory power over the strongest benchmark stack

The flagship result passes only if all of the following hold:

- there exist many matched dates where span rank is flat but EWR changes materially
- those EWR changes alter accept or kill decisions
- those altered decisions line up with realized contamination outcomes
- the strongest substitutes do not replicate this performance

If the system cannot win this result, do not expand the build. The category has not yet been proven.

# Other Critical Empirical Modules

The candidate empirical modules should be ranked as follows:

1. Flat-rank divergence with ex-post contamination validation.
2. Stress coarsening without contract-loss.
3. Contamination-cap inside-feasible-set versus post-hoc purity screens.
4. Menu-expansion value and marginal partition refinement.
5. Chart-atlas stability and coordinate invariance.
6. Forecast-queue gating value over forecast-only triage.

The production-critical three are `1`, `2`, and `3`.

Module `2` should show that the executable partition coarsens in disorder windows even when nominal contract abundance remains high. The exact output is:

- time series of cell counts at fixed budgets
- time series of smallest nonzero eigenvalues
- event-window comparison around CPI, FOMC, and stress days
- contract-count and span-rank overlays showing that nominal menu richness stays flat

Module `3` should prove that contamination caps must be inside the admissible set. The exact comparison is:

- post-hoc cheapest-separation portfolio
- contamination-constrained isolation portfolio
- realized nuisance-to-target P&L ratio over subsequent five-day windows
- feasibility rate under each method

The expected result is that post-hoc purity screens look clean on paper but fail materially more often ex post.

Module `4` should quantify the marginal value of new instrument families. The exact outputs are:

- reduction in average pairwise separation cost after adding a menu block
- reduction in blind-subspace dimension
- partition refinement count at fixed budgets
- shadow price of the missing menu block

This is how EWR becomes useful for security-design or product-listing decisions later, but it is not the first proof.

Module `5` is the scenario-chart stability program. The exact outputs are:

- acceptance-label agreement across atlas variants
- tensor principal-angle stability
- partition-graph edit distance under chart perturbation
- local probe-versus-analytic tensor disagreement

Module `6` is the governance test. Feed the same research queue through two gates:

- forecast-only gate
- forecast-plus-EWR gate

Then compare ex-post contamination, trade abandonment quality, and reroute quality. This matters, but it comes after the object itself is proven.

# Benchmarks and Ablations

EWR must be compared against strong substitutes, not strawmen.

The benchmark stack should be:

- global payoff span rank on the declared world library
- local payoff Jacobian rank
- Greek-space rank using delta, gamma, vega, vanna, and vol-slope exposures
- cheapest-hedge cost without nuisance caps
- superhedging proxy under simplified constraints
- naive friction screen using spread, OI, volume, and margin summaries
- forecast-quality metrics for the same canonical theses

Each benchmark should be asked the same question: can it reproduce the accept, reroute, and kill decisions and the ex-post contamination ordering?

The decisive evaluation protocol is:

1. Use matched-date SPX pairs where menu richness and rank are fixed.
2. Train nothing that could hide substitution through overfitting.
3. Use standardized thesis directions and deterministic portfolio constructors.
4. Evaluate out of sample on later dates and event windows.

The mandatory ablations are:

- remove spreads
- remove margin
- remove concentration caps
- remove contamination cap
- replace the observable atlas with a raw strike-grid chart
- force a terminal-state-only world definition
- long-only restriction
- no exit spread reserve

Expected ablation outcomes:

- removing spreads and margin should materially increase apparent resolution
- removing contamination caps should produce cheaper but dirtier portfolios
- raw strike-grid charts should be less stable than the observable atlas
- terminal-state-only worlds should miss vol and skew distinctions almost entirely

Ground-truth surrogates should be explicit:

- realized nuisance-to-target P&L ratio
- realized sign retention of target expression
- realized need for reroute or abandonment after trade construction
- marginal benefit from menu additions in subsequent matched periods

The benchmark win condition is not a t-stat alone. EWR must improve decision relevance beyond the full benchmark stack.

# Falsification and Kill Criteria

Hard kill conditions:

- `Benchmark equivalence`: the strongest benchmark stack reproduces EWR thesis labels or ex-post contamination ordering with near-perfect fidelity.
- `No flat-rank divergence`: matched dates with flat span metrics do not exhibit material EWR movement.
- `Chart instability`: approved chart perturbations flip more than `10%` of thesis labels or materially alter partition topology.
- `Quote instability`: one-tick perturbations create more than `20%` coefficient-of-variation in key separation costs for a material share of canonical theses.
- `Contamination-cap failure`: contamination-constrained portfolios do not materially reduce realized nuisance contamination relative to cheaper post-hoc alternatives.
- `Duplication failure`: duplicating perfectly collinear contracts changes cell counts, tensor eigenvalues, or thesis labels.
- `Failure suppression`: the pipeline emits confident outputs when chart quality or quote quality gates should force `UNIDENTIFIED`.

Soft warnings:

- tensor disagreement frequently elevated but not catastrophic
- sensitivity to margin assumptions larger than expected
- local object stable but global partition fragile
- public-data quote sparsity driving many `UNIDENTIFIED` days

Not-yet-thesis-grade conditions:

- flagship result exists only on handpicked dates
- contamination program works only locally and not globally
- cross-horizon consistency is weak
- memo outputs are not yet stable enough for routine governance use

Concrete numerical kill thresholds should be pre-registered:

- less than `30%` reduction in realized nuisance-to-target ratio from contamination-constrained portfolios
- less than `0.03` out-of-sample AUC lift over the best substitute benchmark
- more than `10%` thesis-label instability under approved chart transforms
- more than `15%` median graph-edit rate in the budget partition under minor quote perturbations
- fewer than a convincing set of matched dates showing greater than `2x` EWR movement at unchanged rank

If those thresholds fail, the honest result is that EWR is elegant but not yet indispensable. That is a kill, not a limitation paragraph.

# Artifact and Lineage Design

Every run must be reproducible from hashes alone.

The run identifier should hash:

- timestamp
- market domain
- horizon set
- menu manifest hash
- quote snapshot hash
- chart-definition hash
- payoff-engine version
- constraint-file hash
- solver-config hash
- code commit hash

Persist the following artifacts per run:

- raw source snapshots
- normalized quotes
- contract metadata
- funding inputs
- menu manifest with eligibility decisions
- chart atlas version and node set
- surface fits and completion outputs
- payoff cube
- Jacobian cube
- stress exposure matrices
- LP and SOCP solve logs
- primal and dual solutions
- pairwise separation matrix
- partition graph for each budget
- tensor estimators and disagreement scores
- thesis queue inputs
- thesis queue outputs
- benchmark outputs
- ablation outputs
- falsification outputs
- failure artifacts
- institutional memo in PDF and machine-readable JSON

Storage format should be explicit:

- parquet for tables
- compressed numpy or arrow for dense matrices
- JSON for manifests and configs
- PDF and HTML for memos

The lineage layer must also persist negative evidence:

- infeasible solves
- unstable solves
- dropped quotes
- chart-completion failures
- benchmark wins over EWR on particular dates

Failure artifacts are first-class outputs and must be included in the SSRN appendix. Do not hide them in logs.

# Public-Data Build vs Institutional Build

The public-data build can prove the category if it wins the flagship result. It can prove:

- the primitive is computable and deterministic
- the object moves materially when span rank is flat
- contamination-aware gating adds decision value
- the observable atlas can be made stable enough for a real memo workflow

The public-data build cannot fully prove:

- true institutional execution quality at size
- house-specific margin and offset effects
- intraday state changes and quote fading
- full cross-asset separability where the true menu is OTC or RFQ-based

The most valuable institutional observables, in order, are:

- full intraday options NBBO and trade history
- size-conditioned execution-quality curves
- house margin and portfolio offset engine outputs
- richer live cross-asset options surfaces
- order-book depth or dealer-liquidity proxies
- portfolio eligibility and compliance constraint feeds

What matters most is not more theory. It is better observability of the cost and admissibility surface.

The institutional build should add:

- full-depth intraday replay
- live quote staleness modeling
- house-margin plugin
- execution-capacity modeling by notional size
- portfolio-level eligibility and concentration overlay

Do not wait for institutional data before proving the category. But do not overstate what the public build has proven.

# Phased Roadmap

Phase `0`: deterministic harness.

- Research question: can the system reconstruct the same menu, chart, and payoff cube every time?
- Inputs: SPX close snapshots, contract metadata, rates.
- Optimization object: none beyond surface fitting and payoff generation.
- Validation target: exact reproducibility and chart completeness.
- Go or no-go: zero nondeterministic drift across reruns.

Phase `1`: local tensor prototype.

- Research question: can the observable atlas generate a stable local resolution tensor?
- Inputs: SPX history and current close snapshots.
- Optimization object: local probe solves and analytic tensor.
- Validation target: low tensor disagreement and chart invariance.
- Go or no-go: local object stable enough for canonical thesis directions.

Phase `2`: pairwise separation and partition engine.

- Research question: can the LP engine produce a stable budget-indexed partition on the local and historical world graph?
- Inputs: filtered SPX menu plus ES.
- Optimization object: pairwise LP batch.
- Validation target: duplication invariance and quote-perturbation stability.
- Go or no-go: partition topology robust enough to interpret.

Phase `3`: contamination-constrained thesis gating.

- Research question: does putting contamination caps inside the feasible set materially change approved portfolios?
- Inputs: thesis library, nuisance library, pairwise and local objects.
- Optimization object: local SOCP isolation problem.
- Validation target: cheaper post-hoc portfolios differ materially from true isolation portfolios.
- Go or no-go: contamination layer changes real decisions, not just decimals.

Phase `4`: flagship empirical proof.

- Research question: does EWR move on matched dates when classical span metrics are flat, and do those moves matter ex post?
- Inputs: full historical replay.
- Optimization object: repeated LP and SOCP solves on matched dates.
- Validation target: benchmark-substitution defeat.
- Go or no-go: flagship result passes or project is killed.

Phase `5`: menu-expansion value.

- Research question: which added instrument block most refines the executable partition?
- Inputs: add VIX, then NDX/QQQ.
- Optimization object: counterfactual menu comparison.
- Validation target: measurable partition refinement and blind-subspace reduction.
- Go or no-go: only expand if marginal value is clear.

Phase `6`: cross-asset thesis-grade build.

- Research question: does the object generalize without losing identifiability?
- Inputs: rates, credit, and broader equity-vol blocks.
- Optimization object: multi-domain LP and SOCP engine.
- Validation target: same falsification suite at higher dimension.
- Go or no-go: stop expansion if chart stability collapses.

Each phase must produce a publishable or at least reusable artifact. Do not build phases that merely “set up” later value.

# Main Failure Modes

The system must not become:

- a generic derivative-replication toolkit
- a cheapest-hedge engine with fancier language
- a latent-factor PCA machine disguised as world geometry
- a dashboard-first product with weak underlying object identification
- an institution-specific execution simulator before the category is proven
- a cross-asset sprawl project that never wins the first decisive result

The most dangerous technical failure modes are:

- chart arbitrariness disguised as sophistication
- surface-completion dependence masquerading as market metrology
- cheap separation portfolios that are only cheap because nuisance risk is ignored
- apparent resolution that is really just contract-count abundance
- unstable tensor estimates presented as smooth heatmaps
- house-rule idiosyncrasies overwhelming the general object too early

The discipline rule is simple:

- if a component does not help prove flat-rank divergence, contamination-aware gating, or chart stability, it is not first-order work

# Final Verdict

The highest-probability path to a `10/10` empirical system is:

- start with SPX options plus ES
- fix the primary horizon at five trading days
- define worlds as future observable surface states, not terminal cash states
- solve pairwise separation by LP
- solve thesis isolation with an SOCP contamination cone inside the admissible set
- estimate the tensor with dual estimators and reject it when they disagree
- optimize the whole build around matched-date flat-rank divergence with ex-post contamination validation

The one flagship result must be:

- same menu class
- same span rank
- materially different EWR
- materially different accept or kill decisions
- materially different realized contamination outcomes

Do not waste early time on:

- path-dependent products
- fancy dashboards
- full cross-asset menus
- live intraday infrastructure
- broad theoretical extensions
- institution-specific margin exotica

Win the SPX flagship result first. Then expand.

If EWR clears that bar, it can become dominant in practice because it inserts a compulsory pre-forecast governance object that existing tools do not supply. If it fails that bar, it remains elegant theory. The idea can become dominant, but only if it proves that installed market expressibility changes decisively when classical span diagnostics say nothing and that those changes govern which theses are actually tradable without hidden nuisance exposure.
