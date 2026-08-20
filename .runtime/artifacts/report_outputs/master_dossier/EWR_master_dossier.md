# Executable World Resolution Master Dossier

## Executive Verdict

- Flagship study selected for hero treatment: `ewr-synthetic-stress-2020-2025`
- Total persisted studies: `5`
- Passing studies: `2`
- This dossier is the top-to-bottom production report for the current EWR codebase and persisted artifact state.

## Production Hierarchy

- `κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> institutional memo`

## MVP Configuration

- Chart version: `ewr-spx-v1`
- Surface model: `essvi`
- Horizon: `5` trading days
- Budget ladder: `[250000, 500000, 1000000, 2500000, 5000000, 10000000]`
- LP solvers: `highs, gurobi, mosek`
- SOCP solvers: `clarabel, mosek, gurobi`

## Study Inventory

### ewr-demo-public
- pass_flag: `True`
- matched_pairs: `10`
- snapshots: `7`
- max_ewr_divergence: `26.868199`
- max_excess_divergence: `26.538478`
- mean_contamination_improvement: `0.788168`

### ewr-synthetic-stress-2020-2025
- pass_flag: `True`
- matched_pairs: `6`
- snapshots: `30`
- max_ewr_divergence: `25.851918`
- max_excess_divergence: `24.868125`
- mean_contamination_improvement: `0.378862`

### free-lean-merged
- pass_flag: `False`
- matched_pairs: `0`
- snapshots: `3`
- max_ewr_divergence: `0.000000`
- max_excess_divergence: `0.000000`
- mean_contamination_improvement: `0.000000`

### free-lean-spx-2021q1
- pass_flag: `False`
- matched_pairs: `0`
- snapshots: `2`
- max_ewr_divergence: `0.000000`
- max_excess_divergence: `0.000000`
- mean_contamination_improvement: `0.000000`

### real-spx-archive-2021q1
- pass_flag: `False`
- matched_pairs: `0`
- snapshots: `2`
- max_ewr_divergence: `0.000000`
- max_excess_divergence: `0.000000`
- mean_contamination_improvement: `0.000000`

## Phase Register

- `phase_0` `deterministic_harness`: Bit-identical replay of menu, surface fit, and payoff cube. | go/no-go `bit_identical_replay`
- `phase_1` `local_tensor`: Stable local tensor with low analytic-versus-probe disagreement. | go/no-go `tensor_stability`
- `phase_2` `pairwise_partition`: Stable pairwise LP engine and executable partition. | go/no-go `duplication_and_quote_stability`
- `phase_3` `contamination_gating`: Feasible-set contamination control changes real portfolio decisions. | go/no-go `feasible_set_contamination_control`
- `phase_4` `flagship_empirical_proof`: Flat-rank divergence with realized contamination validation. | go/no-go `benchmark_substitution_defeat`
- `phase_5` `menu_expansion_value`: Rank the marginal value of executable menu blocks on the same dated snapshot. | go/no-go `expansion_refines_resolution`
- `phase_6` `public_spx_ingestion`: Deterministic ingestion and replay of official public SPX snapshot files at study scale. | go/no-go `public_file_replay_and_lineage`
- `phase_7` `free_source_bridge`: Deterministic bridge for zero-cost local archives, cached live chains, and manual SPX chain exports with explicit provenance limits. | go/no-go `honest_free_source_lineage_without_false_equivalence`

## Flagship Evidence

- hero pair: `2020-03-05` vs `2020-03-06`
- ewr_divergence: `25.851918`
- benchmark_divergence: `1.122547`
- label_flips: `2.000000`

## Real-Data Failure and Falsification Status

### free-lean-merged
- `benchmark_equivalence`: `CLEARED` | metric `0.000000` | threshold `0.250000`
- `no_flat_rank_divergence`: `TRIGGERED` | metric `0.000000` | threshold `0.750000`
- `chart_instability`: `TRIGGERED` | metric `0.000000` | threshold `0.900000`
- `quote_instability`: `TRIGGERED` | metric `Infinity` | threshold `0.200000`
- `contamination_cap_failure`: `TRIGGERED` | metric `0.000000` | threshold `0.050000`
- `duplication_invariance_failure`: `CLEARED` | metric `0.000000` | threshold `0.000001`
- `failure_state_suppression`: `CLEARED` | metric `0.000000` | threshold `0.000000`

### free-lean-spx-2021q1
- `benchmark_equivalence`: `CLEARED` | metric `0.000000` | threshold `0.250000`
- `no_flat_rank_divergence`: `TRIGGERED` | metric `0.000000` | threshold `0.750000`
- `chart_instability`: `TRIGGERED` | metric `0.000000` | threshold `0.900000`
- `quote_instability`: `TRIGGERED` | metric `Infinity` | threshold `0.200000`
- `contamination_cap_failure`: `TRIGGERED` | metric `0.000000` | threshold `0.050000`
- `duplication_invariance_failure`: `CLEARED` | metric `0.000000` | threshold `0.000001`
- `failure_state_suppression`: `CLEARED` | metric `0.000000` | threshold `0.000000`

### real-spx-archive-2021q1
- `benchmark_equivalence`: `CLEARED` | metric `0.000000` | threshold `0.250000`
- `no_flat_rank_divergence`: `TRIGGERED` | metric `0.000000` | threshold `0.750000`
- `chart_instability`: `TRIGGERED` | metric `0.000000` | threshold `0.900000`
- `quote_instability`: `TRIGGERED` | metric `Infinity` | threshold `0.200000`
- `contamination_cap_failure`: `TRIGGERED` | metric `0.000000` | threshold `0.050000`
- `duplication_invariance_failure`: `CLEARED` | metric `0.000000` | threshold `0.000001`
- `failure_state_suppression`: `CLEARED` | metric `0.000000` | threshold `0.000000`

## Source Capability Matrix

| Source | Zero Cost | Automated | Historical Chain | Current Chain | Official Exchange | Flagship Grade | Equivalence Score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cboe DataShop | no | yes | yes | yes | yes | yes | 1.00 |
| LEAN Local Archives | yes | yes | yes | no | no | no | 0.64 |
| Yahoo Finance Cached Live Chain | yes | yes | no | yes | no | no | 0.46 |
| Barchart Manual Export | no | no | no | yes | no | no | 0.35 |
| Market Chameleon Manual Export | no | no | no | yes | no | no | 0.32 |
| Optionistics Manual Export | no | no | no | yes | no | no | 0.30 |

## Artifact Inventory

### ewr-demo-public
- summary_markdown: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/ewr-demo-public/exports/study_summary.md`
- failure_appendix: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/ewr-demo-public/exports/failure_appendix.md`
- figure_book: `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/book/EWR_figure_book.pdf`

### ewr-synthetic-stress-2020-2025
- summary_markdown: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/ewr-synthetic-stress-2020-2025/exports/study_summary.md`
- failure_appendix: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/ewr-synthetic-stress-2020-2025/exports/failure_appendix.md`
- figure_book: `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-synthetic-stress-2020-2025/book/EWR_figure_book.pdf`

### free-lean-merged
- summary_markdown: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/free-lean-merged/exports/study_summary.md`
- failure_appendix: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/free-lean-merged/exports/failure_appendix.md`

### free-lean-spx-2021q1
- summary_markdown: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/free-lean-spx-2021q1/exports/study_summary.md`
- failure_appendix: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/free-lean-spx-2021q1/exports/failure_appendix.md`

### real-spx-archive-2021q1
- summary_markdown: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/real-spx-archive-2021q1/exports/study_summary.md`
- failure_appendix: `/Users/avan22/Executable World Resolution/.runtime/artifacts/studies/real-spx-archive-2021q1/exports/failure_appendix.md`

