# System Goal and Non-Negotiable Success Condition

The build exists to prove one thing and one thing only: on matched SPX dates where classical span diagnostics are flat, EWR changes materially, EWR changes thesis decisions, and those changed decisions line up with realized contamination outcomes in a way the strongest substitute benchmarks cannot reproduce.

If the system does not win that result, the project is not “early.” It is killed. The paper becomes the failure artifact.

# Top-Level Architecture

The production stack is a deterministic batch instrument with nine modules and one artifact spine.

1. `ingest` loads raw SPX option quotes, ES quotes, funding inputs, and series metadata for a single timestamp.
2. `normalize` converts raw records into deterministic normalized quotes with eligibility and quality flags.
3. `surface_world` fits the daily arbitrage-free surface, extracts the observable chart, builds the local atlas and historical medoid world set, then deterministically completes each world node into a full future surface.
4. `menu_compiler` converts normalized quotes and funding data into a deterministic admissible menu manifest after duplicate collapse, stale-quote filtering, and sign-specific eligibility checks.
5. `capital_constraints` compiles the conservative deployable-capital objective and all hard caps, including the contamination cone and nuisance-pair caps.
6. `optimization` solves pairwise LPs and thesis SOCPs with deterministic scaling, warm starts, dual extraction, and instability diagnostics.
7. `tensor_partition` constructs `K_t,H`, `G_t,H(z_0)`, and `Π_t,H(B)`, then produces topology summaries, blind-subspace diagnostics, and disagreement tests.
8. `evaluation` runs the adversarial benchmark stack, ablations, perturbation suite, flat-rank matched-date engine, realized contamination attribution, and kill tests.
9. `memo` renders the institutional memo and machine-readable memo JSON from the build outputs and failure artifacts.

The artifact spine persists every intermediate object with immutable hashes. No downstream stage is allowed to mutate upstream objects. Every stage receives explicit versioned inputs and emits explicit versioned outputs.

The data flow is:

`raw sources -> normalized quotes -> fitted close surface -> world nodes -> completed world surfaces -> menu manifest -> payoff and Jacobian cubes -> pairwise LP batch -> thesis SOCP batch -> tensor + partition -> benchmarks + falsification -> memo + artifact registry`

The team boundary is hard:

- production code lives in `src/ewr`
- research code may prototype in `research`
- nothing from `research` may generate primary artifacts
- promotion from research to production requires deterministic IO, tests, and manifest support

# Repository / Codebase Structure

The repository structure is fixed:

```text
Executable World Resolution/
├── README.md
├── pyproject.toml
├── configs/
│   ├── chart.yaml
│   ├── constraints.yaml
│   ├── phases.yaml
│   └── solver.yaml
├── docs/
│   └── EWR_master_execution_build.md
├── research/
│   └── README.md
├── src/
│   └── ewr/
│       ├── __init__.py
│       ├── cli.py
│       ├── contracts/
│       │   ├── common.py
│       │   ├── market_data.py
│       │   ├── world.py
│       │   ├── optimization.py
│       │   ├── thesis.py
│       │   └── artifacts.py
│       ├── falsification/
│       │   └── catalog.py
│       ├── pipeline/
│       │   └── phases.py
│       ├── registry/
│       │   ├── hash_utils.py
│       │   └── manifest.py
│       └── services/
│           ├── surface_world.py
│           ├── menu_compiler.py
│           ├── capital_constraints.py
│           ├── optimization.py
│           └── tensor_partition.py
└── tests/
    ├── test_manifest.py
    └── falsification/
        └── test_catalog.py
```

Implementation boundary rules:

- `contracts/` contains frozen, serialization-safe schemas only.
- `services/` contains deterministic service interfaces and later concrete implementations.
- `registry/` contains hashing, manifest construction, and artifact identity logic.
- `pipeline/` defines the non-negotiable phase order and go/no-go boundaries.
- `falsification/` contains the registered kill and warning tests; this folder is created before the feature set it judges.

Manifest strategy:

- every primary artifact has `artifact_id = sha256(canonical_json(payload_without_id))`
- every run has a `RunIdentity` fingerprint driven by timestamp, quote snapshot hash, menu manifest hash, chart version, payoff engine version, constraint hash, solver config version, and code commit
- downstream artifacts reference upstream artifact IDs, never mutable filenames

Research-versus-production separation:

- prototypes may start in `research/`
- no notebook or ad hoc script may write directly into the artifact registry
- production promotion requires contract definition, deterministic serialization, hash stability, test coverage, and falsification hook registration

# Data Contracts

The data contracts are implemented in `src/ewr/contracts/`. The build uses contract objects, not loosely typed data frames, at module boundaries.

`OptionRawQuote`

- fields: snapshot timestamp, source, underlying, type, expiry, strike, bid, ask, last, volume, OI, quote timestamp, exchange, multiplier, currency
- source role: immutable ingestion record

`OptionNormalizedQuote`

- adds deterministic `instrument_id`, mid, width, width percent, stale flag, long and short eligibility, wing bucket, expiry bucket, delta proxy, and quality flags
- role: the only option quote object allowed past normalization

`SurfaceFitRecord`

- stores surface model, fit objective, parameter blob, arbitrage check results, and residual summaries
- role: auditable close-surface artifact for a date

`WorldNode`

- holds chart point in both raw observable and quantile coordinates, layer flag (`local` or `historical`), construction method, and parent snapshot
- role: node definition before completion

`CompletedSurfaceNode`

- stores the deterministically completed future surface for a node plus arbitrage checks and anchor-distance summary
- role: pricing and liquidation object used to value current instruments in future worlds

`MenuManifest`

- contains the complete admissible instrument list, dropped instrument reasons, chart version, market, and snapshot timestamp
- role: the single source of truth for tradable basis at a run

`ConstraintSet`

- stores the budget ladder, contamination parameters, and hard/soft limits
- role: frozen admissible set definition for all solves

`PairwiseSeparationRequest` and `ThesisIsolationRequest`

- encode the exact optimization payloads; optimization engines are not allowed to pull hidden state from globals

`OptimizationResult`

- stores feasibility, objective value, portfolio weights, dual values, diagnostics, solver name, and status
- role: first-class persisted solve output, never reduced to the objective alone

`PairwiseMatrixArtifact`, `TensorArtifact`, `PartitionArtifact`, `BenchmarkArtifact`, `AblationArtifact`, `MemoArtifact`

- store the primary machine-readable outputs used by evaluation, SSRN export, and memo generation

Schema policy:

- all contracts are frozen
- all enumerated statuses are explicit
- all floats are persisted in canonical decimal or IEEE-safe serialization
- all optional fields are deliberate and reviewed

# Surface and World Engine

Use eSSVI as the default daily close-surface model. The build may fit SSVI as a cross-check, but the production chart is anchored on eSSVI because it is flexible enough for SPX close surfaces while remaining tractable and arbitrage-testable.

Daily surface fitting:

- fit only to normalized, eligible SPX quotes
- solve under no-calendar-arbitrage and no-butterfly-arbitrage constraints
- reject fits that pass objective tolerances but fail arbitrage checks
- persist full parameter payload, fit objective, residual diagnostics, and failure reason

Coordinate extraction:

- `x`: 5-trading-day forward log return implied by spot and front funding assumptions
- `a`: 30-calendar-day ATM total variance from the fitted surface
- `s`: 25-delta put implied vol minus ATM implied vol
- `tau`: 60d minus 30d ATM total variance

Atlas construction:

- quantile-normalize each coordinate with a 1260-trading-day rolling empirical CDF
- clip at the outer 0.5% tails to stop a few crisis observations from dominating the local geometry
- use a sparse symmetric cross-polytope around the current quantile point with radial levels `0.25, 0.5, 0.75, 1.0`
- use 24 deterministic tangent probe directions for tensor estimation

Historical medoid selection:

- build a historical cloud from realized horizon states over the same 1260-day lookback
- cluster in quantile-chart space
- choose 48 medoids by minimizing within-cluster distortion
- persist cluster assignment and medoid selection score

Minimum-curvature completion:

- each world node is underdetermined by four coordinates alone
- complete it by minimizing the integrated second derivative of the residual surface relative to the conditional median residual surface for comparable atlas neighborhoods
- enforce static arbitrage constraints on the completed surface
- persist residual-anchor distance and arbitrage pass/fail flags

Chart perturbation suite:

- affine reparameterization of each coordinate
- quantile bandwidth shift
- alternative skew extraction definition
- local node resampling with the same radial budget

Under-resolution detection logic:

- if completion objectives vary materially across equivalent perturbations, mark `chart under-resolved`
- if acceptance-label agreement across chart perturbations falls below the pre-registered threshold, emit `primitive not identified`
- if probe-versus-analytic tensor disagreement exceeds tolerance, emit `UNIDENTIFIED`

# Instrument Menu Compiler

The menu compiler operates after quote normalization and before any optimization.

Eligibility logic:

- zero-bid options are never short-eligible
- both bid and ask must be present for short eligibility
- long-only wings are allowed only if ask quality passes width and staleness gates
- short eligibility additionally requires minimum OI and minimum daily volume thresholds

Duplicate collapse rules:

- collapse duplicate records by `(underlying, type, expiry, strike, multiplier)` after source prioritization
- if two sources survive with identical economics, keep the higher-priority official source and log the dropped duplicate
- no duplicate economic exposure may pass into optimization

Stale quote logic:

- quote timestamp deviation greater than the configured close-window tolerance marks the record stale
- stale options may remain in raw storage but are excluded from the admissible menu

Width logic:

- ATM region uses the tighter width percent cap
- wings use the wider cap
- width logic is sign aware: wide options may still be long-eligible but not short-eligible

Strike and expiry bucketing:

- expiry buckets: `10-16`, `17-24`, `25-35`, `36-45`, `46-60` DTE
- strike buckets are formed by moneyness relative to the fitted forward: deep downside wing, downside wing, near ATM, upside wing, deep upside wing

Deterministic menu manifest:

- menu manifest ordering is lexicographic by instrument ID
- each dropped instrument receives one canonical reason code
- manifest hash is computed before any optimization starts

# Capital and Constraint Engine

Use the capital formula:

`C_t(w) = long_premium + entry_spread + impact_reserve + initial_margin + financing_reserve - haircut_short_credit`

Exact treatment:

- `long_premium`: ask price times long quantity times multiplier
- `entry_spread`: half-spread for top liquidity tier, full spread for lower tiers and shorts
- `impact_reserve`: convex piecewise-linear reserve in the max of ADV-share and OI-share space
- `initial_margin`: maximum of public strategy-based short-option margin floor and stress-reserve loss
- `financing_reserve`: horizon-scaled funding on premium plus posted margin using SOFR plus fixed spread
- `haircut_short_credit`: only 50% recognition of short premium inflow in the MVP

Hard constraints:

- per-contract position cap as a fixed ratio of OI
- per-expiry gross vega cap
- per-strike gross notional cap
- nearest-expiry gross gamma cap
- total gross premium cap
- total gross margin cap
- minimum lot size
- compliance family restrictions when activated

Soft constraints:

- none in the MVP objective
- any soft diagnostic appears only as a memo warning, never as a hidden optimizer preference

Contamination cone encoding:

- target local exposure is `u' J(z_0)' w`
- nuisance exposure is `N' J(z_0)' w`
- enforce `||W_N^{1/2} N' J(z_0)' w||_2 <= rho * u' J(z_0)' w`
- use `rho = 0.35` as the MVP default

Nuisance-pair cap construction:

- for each explicit nuisance pair `(ω_j^+, ω_j^-)`, enforce `|(P(ω_j^+) - P(ω_j^-))' w| <= c_j`
- set `c_j` as a fixed fraction of the standardized target unit
- nuisance pairs include the three non-target canonical thesis directions, blind-subspace probes, and one completion-slack direction

Hard versus soft rule:

- contamination cone is hard
- nuisance-pair caps are hard
- failure to meet them means the view is inadmissible, not merely contaminated

# Optimization Layer

Use LP for pairwise separation and SOCP for thesis isolation. Do not collapse them into one generic optimizer abstraction at the expense of diagnostics.

LP form for pairwise separation:

Variables:

- `w_i^+ >= 0`, `w_i^- >= 0` for each instrument
- epigraph variables for impact, margin, gross premium, gross gamma, and gross vega when needed

Objective:

- minimize conservative deployable capital

Constraints:

- `(P_a - P_b)' (w^+ - w^-) >= 1`
- all hard position, concentration, margin, and financing constraints
- long and short eligibility masks
- compliance masks

SOCP form for thesis isolation:

Variables:

- same position variables and epigraphs

Objective:

- minimize conservative deployable capital

Constraints:

- `u' J(z_0)' (w^+ - w^-) >= 1`
- `||W_N^{1/2} N' J(z_0)' (w^+ - w^-)||_2 <= rho * u' J(z_0)' (w^+ - w^-)`
- all nuisance-pair caps
- all hard admissibility constraints

Scaling strategy:

- normalize the target separation unit to one standardized dollar of five-day liquidation differential
- scale payoff columns to comparable norms before optimization
- undo scaling before persistence

Warm-start policy:

- cache basis and primal starts by neighboring date and neighboring world node
- use warm starts only if the menu manifest hash matches exactly
- never reuse a warm start across different admissible sets

Caching policy:

- cache payoff cubes by `(menu_hash, world_hash, payoff_engine_version)`
- cache Jacobians by `(menu_hash, chart_hash)`
- cache stress matrices by `(menu_hash, stress_library_hash)`

Solver selection order:

- LP: `HiGHS` primary for reproducible open LP, `Gurobi` then `Mosek` as stronger institutional fallbacks
- SOCP: `Clarabel` primary for open reproducible conic solves, `Mosek` then `Gurobi` as institutional fallbacks

Numerical diagnostics:

- primal feasibility
- dual feasibility
- relative gap
- active-set churn across nearby dates
- one-tick perturbation sensitivity
- chart-node resampling sensitivity

Dual extraction:

- persist dual multipliers for target separation, contamination cone, margin cap, premium cap, vega cap, gamma cap, and concentration caps
- the memo uses these to explain why a thesis is blocked

Exact `UNIDENTIFIED` rule:

- emit `UNIDENTIFIED` if tensor disagreement exceeds threshold
- emit `UNIDENTIFIED` if pairwise cost coefficient of variation under one-tick perturbations exceeds threshold for a material share of canonical theses
- emit `UNIDENTIFIED` if chart perturbation agreement falls below threshold
- emit `UNIDENTIFIED` if completion under-resolution is detected

# Tensor and Partition Engine

Analytic metric estimation:

- build a local convex cost metric from the admissible set after smoothing the piecewise-linear capital function with a small deterministic quadratic regularizer
- compute `G_analytic = J' M^{-1} J`

Probe-direction design:

- 24 deterministic tangent directions from a spherical design over the four-dimensional unit sphere
- solve local isolation costs for each direction with nuisance cone turned off for pure geometry recovery
- fit the nearest PSD matrix `G_probe` to the recovered direction costs

Disagreement test:

- compute normalized Frobenius disagreement
- compare principal angles of the bottom-two and top-two eigenspaces
- failure of either test is a first-class artifact

Partition graph construction:

- nodes are the local atlas plus historical medoids
- edges join local neighbors and medoid-to-nearest-local nodes
- edge weight is pairwise separation cost
- unresolved graph at budget `B` keeps edges with cost above `B`
- connected components define `Π_t,H(B)`

Ladder selection:

- fixed ladder from the constraint config
- no date-specific ladder tuning

Topology summaries:

- component count by budget
- size of the giant unresolved component
- budget at first partition split
- persistence of cells across the ladder

Eigen diagnostics:

- smallest nonzero eigenvalue
- condition number on the identified subspace
- blind-subspace dimension estimate
- canonical-direction projection onto the blind subspace

# Canonical Thesis Library

First four thesis directions are fixed in the raw chart basis and then normalized in the quantile-tangent basis.

`downside_no_vol_shift`

- target: negative `x`
- nuisance basis: `a`, `s`, `tau`, blind-subspace estimate, completion slack

`vol_repricing_no_spot_crash`

- target: positive `a`
- nuisance basis: `x`, `s`, `tau`, blind-subspace estimate, completion slack

`skew_steepening_flat_atm`

- target: positive `s`
- nuisance basis: `x`, `a`, `tau`, blind-subspace estimate, completion slack

`term_steepening_flat_spot_vol`

- target: positive `tau`
- nuisance basis: `x`, `a`, `s`, blind-subspace estimate, completion slack

Standardization rules:

- convert raw chart directions into quantile-tangent coordinates using the local chart Jacobian
- scale each direction to unit norm in the local atlas metric before optimization

Portfolio construction rules for empirical evaluation:

- use the minimum-capital admissible optimizer solution
- freeze the portfolio at formation
- evaluate realized five-day liquidation value using the realized horizon surface

Decision thresholds:

- `ACCEPT`: feasible, identified, minimum capital below the thesis budget, contamination score below threshold
- `REROUTE`: feasible only under alternative budget tier or alternative menu block configured for the next expansion phase
- `KILL`: infeasible, contamination-cap-infeasible, or capital materially above the thesis budget
- `UNIDENTIFIED`: chart or numerical identification failure

# Flagship Empirical Study Design

Sample construction:

- use an SPX history long enough to generate at least several hundred eligible close dates after filtering
- exclude dates with incomplete menu manifests or failed surface fits

Date matching logic:

- match dates on strike-expiry menu Jaccard similarity, instrument count, expiry-bucket composition, and current-surface Greek-rank summaries
- require near-identical span rank and local Jacobian rank
- prefer matches separated in time to avoid trivial adjacent-day persistence

Span-flatness criteria:

- exact equality for discrete rank diagnostics where possible
- otherwise tolerance-bounded equality under identical numerical thresholding

EWR-divergence criteria:

- at least `2x` change in minimum capital-to-isolation for one or more canonical theses
- or a thesis-label flip between `ACCEPT` and `KILL`
- or a material change in the bottom eigenspace / partition topology

Realized evaluation logic:

- construct the minimum-capital admissible thesis portfolio on each matched date
- hold to the five-day horizon
- mark to the realized close surface at horizon
- decompose realized P&L into target-direction and nuisance-direction components using the realized local chart move and the stored local Jacobian approximation

Nuisance-to-target decomposition:

- target component is the projection of realized chart move onto the thesis direction times local target exposure
- nuisance component is the residual projection onto the nuisance basis and completion-slack direction
- realized contamination ratio is `|nuisance pnl| / max(|target pnl|, epsilon)`

Benchmark comparison design:

- run the entire benchmark stack on the same matched dates
- require benchmarks to produce comparable accept or kill surrogates, not just scalar scores
- evaluate incremental discrimination of realized contamination outcomes and thesis-label correctness

Pass/fail thresholds:

- many flat-rank matched pairs with material EWR divergence
- out-of-sample lift over the strongest benchmark stack
- contamination-constrained portfolios materially cleaner than cheapest no-cone substitutes
- if these thresholds fail, Phase 4 fails and the project is killed

# Other Empirical Modules

Ranked order:

1. stress coarsening without contract loss
2. contamination cone inside feasible set versus post-hoc purity
3. menu-expansion value
4. chart-atlas stability
5. governance value

Stress coarsening:

- event windows around CPI, FOMC, and stress days
- report cell counts, smallest identified eigenvalues, and giant-component size
- overlay constant contract counts and flat rank diagnostics

Contamination inside feasible set:

- compare SOCP isolation portfolios against cheapest LP separation portfolios without the nuisance cone
- evaluate realized contamination ratio and feasibility rate

Menu-expansion value:

- after the flagship result wins, add `VIX` first and measure marginal partition refinement, blind-subspace reduction, and cost compression

Chart stability:

- run the perturbation suite and report label agreement, partition edit distance, and tensor principal-angle stability

Governance value:

- feed the same thesis queue through forecast-only and forecast-plus-EWR gates
- compare ex-post thesis cleanliness and reroute quality

# Benchmark Stack and Ablations

Benchmark definitions must be strengthened, not weakened:

- `global span rank`: compute on the declared world library, not a toy payoff basis
- `local Jacobian rank`: thresholded singular-value rank on the same local chart
- `Greek-space rank`: delta, gamma, vega, vanna, and term-slope exposures from the same menu
- `cheapest hedge without nuisance caps`: same capital model, same hard caps, but remove contamination cone and nuisance-pair caps
- `simplified superhedging proxy`: same menu, same worlds, but claim-centric cost proxy
- `naive friction screen`: spread, OI, volume, margin summaries with heuristic filters

Mandatory ablations:

- remove spreads
- remove margin
- remove concentration caps
- remove contamination cone
- replace the observable atlas with a raw strike-grid chart
- force terminal-state-only worlds
- long-only restriction

Each ablation must report:

- label changes
- capital changes
- tensor changes
- partition changes
- realized contamination changes

# Falsification, Kill Tests, and Failure Artifact Policy

Hard kills are automated tests and registry artifacts. They are not optional judgment calls.

Hard kills:

- benchmark equivalence
- no flat-rank divergence
- chart instability
- quote instability
- contamination-cap failure
- duplication invariance failure
- failure-state suppression

Warning states:

- tensor disagreement elevated but below hard threshold
- public-data sparsity producing a high `UNIDENTIFIED` rate
- margin sensitivity larger than expected

Failure artifact policy:

- every failed run emits a machine-readable failure artifact with rule ID, triggering metric, threshold, source artifacts, and memo-facing explanation
- failure artifacts are persisted even when the run produces no memo
- SSRN export includes failed rules, not only passed rules

# Artifact Registry and Reproducibility Protocol

Hashing:

- use canonical JSON serialization
- all artifact hashes are SHA-256
- every downstream artifact carries upstream artifact IDs

Version pins:

- chart version
- constraint version
- solver config version
- payoff engine version
- code commit

Random seed policy:

- deterministic seed fixed in config for any stochastic helper used in research only
- production path avoids stochasticity entirely except where explicitly pre-approved and persisted

Deterministic replay:

- given identical raw inputs and versions, reruns must reproduce bit-identical normalized quotes, menu manifest, world set, payoff cube, and memo JSON
- PDF rendering may differ only in metadata, never in content hashes of the machine-readable memo

Memo-generation rules:

- memo can only read persisted artifacts
- memo may not call solvers or refit models
- memo must include failures and uncertainty status in the headline section

SSRN-grade export:

- export bundle contains memo set, machine-readable artifacts, run manifests, falsification results, benchmark outputs, ablations, and sampled source snapshots where licensing permits

# Phase-by-Phase Build Order

Phase 0:

- objective: deterministic replay harness
- inputs: raw quotes, metadata, funding inputs
- code to build: ingestion contracts, normalization pipeline, surface fit skeleton, hash registry
- outputs: raw-input hash, normalized quote artifact, fit artifact, run fingerprint
- tests: bit-identical replay, source drop-log stability
- go/no-go: exact replay success

Phase 1:

- objective: stable local tensor
- inputs: fitted surfaces and local atlas nodes
- code to build: chart extraction, quantile atlas, completion engine, analytic and probe tensor estimators
- outputs: tensor artifact, perturbation suite outputs
- tests: principal-angle stability, Frobenius disagreement, under-resolution detection
- go/no-go: tensor stable enough to trust canonical thesis directions

Phase 2:

- objective: pairwise LP and executable partition
- inputs: menu manifest, constraint set, completed worlds, payoff cube
- code to build: LP builder, payoff/Jacobian cube builders, partition graph engine
- outputs: pairwise matrix, partition artifact, duplication and quote-sensitivity diagnostics
- tests: duplication invariance, one-tick perturbation stability, partition persistence
- go/no-go: stable partition object

Phase 3:

- objective: contamination-constrained thesis gating
- inputs: tensor, menu, constraints, canonical thesis library, nuisance basis
- code to build: SOCP builder, thesis evaluator, memo decision rules
- outputs: thesis decisions, blocking-constraint duals, first production memo
- tests: compare against no-cone cheapest portfolios, check hard feasibility enforcement
- go/no-go: contamination layer changes decisions materially

Phase 4:

- objective: flagship empirical proof
- inputs: historical replay corpus
- code to build: date matcher, realized contamination attribution, benchmark stack, ablations, falsification harness
- outputs: flagship study tables, figures, memo panel set, kill-test results
- tests: full benchmark-substitution defeat and pre-registered thresholds
- go/no-go: pass or kill

# What Not To Build Early

Do not build these before the flagship result wins:

- intraday UI or dashboard polish
- full cross-asset menus
- VIX or NDX expansion
- path-dependent products
- dealer-inventory proxies
- institution-specific portfolio-margin exotica
- generalized strategy backtesting framework
- theory-first SSRN draft

Each of these is seductive because it feels like sophistication. In practice each one dilutes the only proof that matters.

# Final Execution Verdict

The exact implementation path with the highest probability of making EWR dominant is: deterministic SPX close-surface system first, four-coordinate observable atlas, pairwise LP plus thesis SOCP with the contamination cone hard inside the feasible set, dual-estimated tensor with automatic identification failure, then a historical matched-date engine built specifically to prove flat-rank divergence with realized contamination validation.

The single empirical win that matters most is the matched-date result where rank is flat, EWR moves, thesis labels change, and realized contamination outcomes follow EWR rather than the substitutes.

The most dangerous hidden weakness is chart under-identification disguised as a sophisticated surface-world engine. If the chart and completion logic are not tightly controlled, the system can look deep while merely replaying modeling choices.

The most likely failure mode is not optimization. It is failure to prove that EWR adds decision-relevant information beyond a fully strengthened benchmark stack. If that proof is weak, everything else is decoration.
