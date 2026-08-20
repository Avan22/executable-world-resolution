# Executable World Resolution Production Report

## Executive Summary

- Study id: `free-lean-merged`
- Flagship pass: `False`
- Matched pairs: `0`
- Max EWR divergence: `0.000000`
- Max excess divergence over benchmarks: `0.000000`
- Mean contamination improvement: `0.000000`

## Production Hierarchy

- `κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> institutional memo`

## Phase Status

- `phase_0` `deterministic_harness`: Bit-identical replay of menu, surface fit, and payoff cube. | go/no-go `bit_identical_replay`
- `phase_1` `local_tensor`: Stable local tensor with low analytic-versus-probe disagreement. | go/no-go `tensor_stability`
- `phase_2` `pairwise_partition`: Stable pairwise LP engine and executable partition. | go/no-go `duplication_and_quote_stability`
- `phase_3` `contamination_gating`: Feasible-set contamination control changes real portfolio decisions. | go/no-go `feasible_set_contamination_control`
- `phase_4` `flagship_empirical_proof`: Flat-rank divergence with realized contamination validation. | go/no-go `benchmark_substitution_defeat`
- `phase_5` `menu_expansion_value`: Rank the marginal value of executable menu blocks on the same dated snapshot. | go/no-go `expansion_refines_resolution`
- `phase_6` `public_spx_ingestion`: Deterministic ingestion and replay of official public SPX snapshot files at study scale. | go/no-go `public_file_replay_and_lineage`
- `phase_7` `free_source_bridge`: Deterministic bridge for zero-cost local archives, cached live chains, and manual SPX chain exports with explicit provenance limits. | go/no-go `honest_free_source_lineage_without_false_equivalence`

## MVP Configuration

- Chart version: `ewr-spx-v1`
- Surface model: `essvi`
- Horizon: `5` trading days
- LP solver order: `highs, gurobi, mosek`
- SOCP solver order: `clarabel, mosek, gurobi`
- Budget ladder: `[250000, 500000, 1000000, 2500000, 5000000, 10000000]`
- Contamination rho: `0.35`

## Empirical Findings


## Failure and Falsification Status

- `benchmark_equivalence`: `CLEARED` | metric `0.0` | threshold `0.25`
- `no_flat_rank_divergence`: `TRIGGERED` | metric `0.0` | threshold `0.75`
- `chart_instability`: `TRIGGERED` | metric `0.0` | threshold `0.9`
- `quote_instability`: `TRIGGERED` | metric `inf` | threshold `0.2`
- `contamination_cap_failure`: `TRIGGERED` | metric `0.0` | threshold `0.05`
- `duplication_invariance_failure`: `CLEARED` | metric `0.0` | threshold `1e-06`
- `failure_state_suppression`: `CLEARED` | metric `0.0` | threshold `0.0`

## Snapshot Diagnostics

- `2021-01-04`: instruments `12`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 2 accept, 0 reroute, 2 kill, 0 unidentified`
- `2021-01-14`: instruments `4`, worlds `9`, identified `False`, headline `SPX 5d EWR memo: 0 accept, 0 reroute, 0 kill, 4 unidentified`
- `2023-06-26`: instruments `3`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 1 accept, 0 reroute, 3 kill, 0 unidentified`

## Artifact Outputs

- Figure book: `not generated for failed or unmatched study`
- Figure manifest: `not generated`

