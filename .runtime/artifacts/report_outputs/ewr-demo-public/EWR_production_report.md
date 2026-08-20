# Executable World Resolution Production Report

## Executive Summary

- Study id: `ewr-demo-public`
- Flagship pass: `True`
- Matched pairs: `10`
- Max EWR divergence: `26.868199`
- Max excess divergence over benchmarks: `26.538478`
- Mean contamination improvement: `0.788168`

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

- `2026-04-01` vs `2026-05-06`: EWR divergence `26.868199`, benchmark divergence `0.422172`, label flips `2`
- `2026-04-08` vs `2026-05-06`: EWR divergence `26.765900`, benchmark divergence `0.227422`, label flips `2`
- `2026-04-01` vs `2026-04-29`: EWR divergence `26.659020`, benchmark divergence `0.410680`, label flips `2`
- `2026-04-08` vs `2026-04-29`: EWR divergence `26.556720`, benchmark divergence `0.651690`, label flips `2`
- `2026-04-15` vs `2026-05-06`: EWR divergence `26.526741`, benchmark divergence `1.032966`, label flips `2`

## Failure and Falsification Status

- `benchmark_equivalence`: `CLEARED` | metric `26.538478063238063` | threshold `0.25`
- `no_flat_rank_divergence`: `CLEARED` | metric `26.8681992849932` | threshold `0.75`
- `chart_instability`: `CLEARED` | metric `1.0` | threshold `0.9`
- `quote_instability`: `CLEARED` | metric `2.720952189278554e-05` | threshold `0.2`
- `contamination_cap_failure`: `CLEARED` | metric `0.7881680443134589` | threshold `0.05`
- `duplication_invariance_failure`: `CLEARED` | metric `0.0` | threshold `1e-06`
- `failure_state_suppression`: `CLEARED` | metric `0.0` | threshold `0.0`

## Snapshot Diagnostics

- `2026-04-01`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 2 accept, 1 reroute, 1 kill, 0 unidentified`
- `2026-04-08`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 3 accept, 0 reroute, 1 kill, 0 unidentified`
- `2026-04-15`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 3 accept, 0 reroute, 1 kill, 0 unidentified`
- `2026-04-22`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 3 accept, 0 reroute, 1 kill, 0 unidentified`
- `2026-04-29`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 2 accept, 1 reroute, 1 kill, 0 unidentified`
- `2026-05-06`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 2 accept, 1 reroute, 1 kill, 0 unidentified`
- `2026-05-13`: instruments `19`, worlds `9`, identified `True`, headline `SPX 5d EWR memo: 1 accept, 1 reroute, 2 kill, 0 unidentified`

## Artifact Outputs

- Figure book: `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/book/EWR_figure_book.pdf`
- Figure manifest: `cd4cb973d78577e378601faf02ec83bccc6e0d57451fbf2b96527f5a7b32438f`

- `Figure 1` `The EWR Object` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_1_figure_01_object.pdf`
- `Figure 2` `Flagship Matched-Date Plate` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_2_figure_02_flagship.pdf`
- `Figure 3` `Decision Consequence of EWR` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_3_figure_03_decision_consequence.pdf`
- `Figure 4` `Benchmark Defeat` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_4_figure_04_benchmark_defeat.pdf`
- `Figure 5` `Contamination Control Inside the Feasible Set` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_5_figure_05_contamination.pdf`
- `Figure 6` `Stress Coarsening Without Contract Loss` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_6_figure_06_stress.pdf`
- `Figure 7` `Atlas Stability and Identification` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_7_figure_07_stability.pdf`
- `Figure 8` `Institutional Governance Surface` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/main/figure_8_figure_08_governance.pdf`
- `Appendix Figure A1` `Full Pairwise Matrix Library` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a1_figure_a1_matrix_library.pdf`
- `Appendix Figure A2` `Budget Partition Atlas` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a2_figure_a2_partition_atlas.pdf`
- `Appendix Figure A3` `Matched-Date Gallery` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a3_figure_a3_matched_gallery.pdf`
- `Appendix Figure A4` `Menu Expansion Value` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a4_figure_a4_menu_expansion.pdf`
- `Appendix Figure A5` `Falsification and Failure Rules` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a5_figure_a5_failure_rules.pdf`
- `Appendix Figure A6` `Public Source Lineage and Validation` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a6_figure_a6_lineage.pdf`
- `Appendix Figure A7` `Memo Appendix Set` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/figure_outputs/ewr-demo-public/appendix/appendix_figure_a7_figure_a7_memo_book.pdf`
