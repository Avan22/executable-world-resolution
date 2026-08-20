# EWR Free-Data Advancement Report

## Verdict
- stress-study flagship study: `ewr-synthetic-stress-2020-2025`
- matched pairs: `6`
- hard fails: `0`
- max EWR divergence: `25.851918001246485`
- max excess divergence: `24.868125489469676`

## Real-data studies
- `free-lean-merged`: matched_pairs=`0`, hard_fails=`4`, pass_flag=`False`
- `free-lean-spx-2021q1`: matched_pairs=`0`, hard_fails=`4`, pass_flag=`False`
- `real-spx-archive-2021q1`: matched_pairs=`0`, hard_fails=`4`, pass_flag=`False`

## LEAN audit
- snapshots audited: `3`
- `2021-01-04` raw `17` -> menu `12` fit `SUCCESS` under_resolved=`False`
- `2021-01-14` raw `4` -> menu `4` fit `UNDER_RESOLVED` under_resolved=`True`
- `2023-06-26` raw `4` -> menu `3` fit `SUCCESS` under_resolved=`False`

## Yahoo audit
- snapshots audited: `1`
- study candidate ready now: `False`
- `2026-04-23` raw `19034` -> menu `17069`

## Generic CSV template
# Generic SPX CSV Template

## Required fields
- `quote_date` or a filename date
- `underlying_symbol` with `^SPX` or `SPX`
- Either `root` or `contract_symbol` / `option_symbol`
- `expiration`, `strike`, `option_type`
- `bid`, `ask`

## Strongly preferred fields
- `quote_datetime` for exact close/intraday alignment
- `volume`, `open_interest`
- `underlying_bid` and `underlying_ask`, or `active_underlying_price`

## Forward-anchor rule
- A run is admissible only if each snapshot has futures, underlying bid/ask, active underlying price, or matched call-put pairs for parity anchoring.

## Expected operator
- `ewr run-free-spx-generic-csv --artifact-root <root> --study-id <id> --source <csv1> <csv2> ... --source-label market_chameleon`

## Notes
- The parser accepts alternate column names such as `contractsymbol`, `contract_symbol`, `symbol`, `option_symbol`, `oi`, `trade_volume`, `last_price`, `mark`, and `spot`.
- The template rows are examples only and must be replaced with real exports.


## Paper skeleton
# Executable World Resolution SSRN Skeleton

## Title Page
- Working title: `Executable World Resolution: Capital Separation Under Real Menus and Frictions`
- Subtitle: `A pre-forecast governance instrument for executable thesis identification`

## Abstract
- Lead with the capital separation function `κ_t,H(ω,ω')` as the primitive.
- State the flagship synthetic result immediately: max EWR divergence `25.851918001246485`, benchmark divergence `1.368667647014892`, excess divergence `24.868125489469676`.
- State that classical completeness is the frictionless limiting case.
- State the provenance split explicitly: synthetic flagship plus free-source real-data audit.
- Figure assignment: `Figure 2` flagship matched-date plate.

## 1. Introduction
- Claim: the missing object upstream of forecasting is executable world separability under real constraints.
- Claim: signal quality and payoff span do not answer whether a thesis is executable cleanly now.
- Claim: the institutional endpoint is a memo that accepts, reroutes, kills, or leaves unidentified a research thesis.
- Figure assignment: `Figure 1` object stack.

## 2. Theory and Object Definition
### 2.1 Capital Separation Function
- Define pairwise minimum deployable capital under the admissible set.
- State pairwise object, tensor, partition, and thesis-gate hierarchy.
- Figure assignment: pairwise matrix inset from `Figure 1`.

### 2.2 Frictionless Limiting Case
- Show that with zero frictions, unconstrained financing, and complete menus, EWR collapses toward classical completeness/rank objects.
- Show exactly what information is lost once frictions and admissibility return.
- No new figure required; keep this theorem/proposition-heavy.

### 2.3 Contamination as an Admissibility Condition
- State the nuisance cone and nuisance-pair cap inside the feasible set.
- Explain why post-hoc purity screening is not equivalent.
- Figure assignment: `Figure 5` contamination-cap implementation.

## 3. System Construction
### 3.1 Observable Atlas and World Completion
- Define `x, a, s, tau` and deterministic completion.
- State identification and UNIDENTIFIED logic.
- Figure assignment: `Figure 7` atlas stability and identification.

### 3.2 Instrument Menu and Admissible Set
- State SPX/SPXW + ES first-domain build, quality screens, financing, margin, and concentration caps.
- Explicitly note the root-distinction fix for `SPX` vs `SPXW` contracts.

### 3.3 Optimization Stack
- LP for pairwise separation, SOCP for thesis isolation, memo as endpoint artifact.

## 4. Data and Provenance
- Synthetic flagship study:
  - `ewr-synthetic-stress-2020-2025` with `30` dated snapshots and `6` matched pairs.
- Real-data free-source audit:
- `free-lean-merged`: matched_pairs=`0`, hard_fails=`4`, pass_flag=`False`
- `real-spx-archive-2021q1`: matched_pairs=`0`, hard_fails=`4`, pass_flag=`False`
- `free-lean-spx-2021q1`: matched_pairs=`0`, hard_fails=`4`, pass_flag=`False`
- Make clear that free sources are not claimed equivalent to DataShop.

## 5. Empirical Design
### 5.1 Matched-Date Study
- Same-menu, same classical-rank, different EWR.
- Pre-register exact divergence and falsification thresholds.
- Figure assignment: `Figure 2` and `Figure 4`.

### 5.2 Realized Contamination Evaluation
- Compare cone portfolios to no-cone portfolios on realized nuisance-to-target decomposition.
- Figure assignment: `Figure 3` and `Figure 5`.

### 5.3 Stability, Failure States, and Kill Rules
- Report all seven hard kills and first-class failure artifacts.
- Figure assignment: `Figure 7` plus appendix failure plates.

## 6. Results
### 6.1 Flagship Synthetic Result
- Lead subsection with the matched-date plate.
- Then benchmark defeat, contamination improvement, and governance consequence.

### 6.2 Free-Source Real Data Status
- Show LEAN archive density limits and Yahoo history constraint separately.
- Treat the data bottleneck as a finding, not a footnote.

## 7. Benchmarks, Ablations, and Falsification
- Strong benchmark stack only: span rank, Jacobian rank, Greek rank, no-cone, naive friction, pairwise proxy.
- Appendix carries full ablations and failure-state plates.

## 8. Limitations
- Synthetic flagship is not a substitute for dense official historical chain data.
- Free-source real-data bridge proves architecture and honest failure handling, not full external validity.
- Historical Yahoo study requires persistent collection over time because only same-day live chain snapshots are free.

## 9. Conclusion
- Frame EWR as the missing pre-forecast governance layer.
- State that the memo is the product and failure states are valid outputs.
- End with the free-data bottleneck honestly and the collection path forward.

## Figure Map
- `Figure 1`: object stack and core emitted objects.
- `Figure 2`: flagship matched-date plate.
- `Figure 3`: decision consequence and realized cleanliness.
- `Figure 4`: benchmark defeat.
- `Figure 5`: contamination cone inside the feasible set.
- `Figure 6`: stress coarsening without contract loss.
- `Figure 7`: atlas stability and identification.
- `Figure 8`: governance artifact and memo surface.
- `Appendix A1-A14`: full matrices, partitions, matched-pair gallery, ablations, failure artifacts, lineage.


