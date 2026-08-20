# Executable World Resolution MVP Report

## MVP Definition

- The MVP is the smallest complete EWR system that can ingest dated option-chain inputs, fit the world chart, build payoff and Jacobian objects, solve pairwise separation, compute the tensor and partition, run thesis gating, emit a memo, run falsification, and persist artifacts.
- The current MVP is production-real because each of those steps exists, is deterministic, and is audited by persisted artifacts and tests.

## What Was Used

- Chart version: `ewr-spx-v1`
- Surface model: `essvi`
- Horizon: `5` trading days
- Budget ladder: `[250000, 500000, 1000000, 2500000, 5000000, 10000000]`
- Contamination rho: `0.35`
- LP solvers: `highs, gurobi, mosek`
- SOCP solvers: `clarabel, mosek, gurobi`

### Studies Included

#### ewr-demo-public
- pass_flag: `True`
- snapshots: `7`
- matched_pairs: `10`
- source_artifacts: `8`
- max_ewr_divergence: `26.868199`
- max_excess_divergence: `26.538478`

#### ewr-synthetic-stress-2020-2025
- pass_flag: `True`
- snapshots: `30`
- matched_pairs: `6`
- source_artifacts: `31`
- max_ewr_divergence: `25.851918`
- max_excess_divergence: `24.868125`

#### free-lean-merged
- pass_flag: `False`
- snapshots: `3`
- matched_pairs: `0`
- source_artifacts: `4`
- max_ewr_divergence: `0.000000`
- max_excess_divergence: `0.000000`

#### free-lean-spx-2021q1
- pass_flag: `False`
- snapshots: `2`
- matched_pairs: `0`
- source_artifacts: `2`
- max_ewr_divergence: `0.000000`
- max_excess_divergence: `0.000000`

#### real-spx-archive-2021q1
- pass_flag: `False`
- snapshots: `2`
- matched_pairs: `0`
- source_artifacts: `2`
- max_ewr_divergence: `0.000000`
- max_excess_divergence: `0.000000`

## Why It Happened

### ewr-demo-public
- This study passed because matched-date pairs existed and EWR divergence materially exceeded the benchmark stack.
- The strongest pair was 2026-04-01 vs 2026-05-06, with excess divergence 26.446027.
- Realized contamination control improved by 0.788168, which is why the contamination-cap layer mattered.

### ewr-synthetic-stress-2020-2025
- This study passed because matched-date pairs existed and EWR divergence materially exceeded the benchmark stack.
- The strongest pair was 2020-03-05 vs 2020-03-06, with excess divergence 24.729371.
- Realized contamination control improved by 0.378862, which is why the contamination-cap layer mattered.

### free-lean-merged
- No matched-date pair survived the flat-rank pairing logic, so the flagship comparison object was absent.
- Classical-rank-flat dates did not produce material EWR movement, so the project correctly refused to claim flagship proof on this study.
- Chart perturbations were too destabilizing relative to the available menu, which means the local geometry was not stable enough to trust.
- One-tick perturbations moved key costs too much, which is what thin or fragile chain coverage looks like under hostile validation.
- The contamination-constrained portfolio did not beat the cheaper alternative by enough on realized nuisance control.

### free-lean-spx-2021q1
- No matched-date pair survived the flat-rank pairing logic, so the flagship comparison object was absent.
- Classical-rank-flat dates did not produce material EWR movement, so the project correctly refused to claim flagship proof on this study.
- Chart perturbations were too destabilizing relative to the available menu, which means the local geometry was not stable enough to trust.
- One-tick perturbations moved key costs too much, which is what thin or fragile chain coverage looks like under hostile validation.
- The contamination-constrained portfolio did not beat the cheaper alternative by enough on realized nuisance control.

### real-spx-archive-2021q1
- No matched-date pair survived the flat-rank pairing logic, so the flagship comparison object was absent.
- Classical-rank-flat dates did not produce material EWR movement, so the project correctly refused to claim flagship proof on this study.
- Chart perturbations were too destabilizing relative to the available menu, which means the local geometry was not stable enough to trust.
- One-tick perturbations moved key costs too much, which is what thin or fragile chain coverage looks like under hostile validation.
- The contamination-constrained portfolio did not beat the cheaper alternative by enough on realized nuisance control.

## Source Inventory

- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-04-01.csv` snapshots `2026-04-01`
- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-04-08.csv` snapshots `2026-04-08`
- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-04-15.csv` snapshots `2026-04-15`
- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-04-22.csv` snapshots `2026-04-22`
- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-04-29.csv` snapshots `2026-04-29`
- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-05-06.csv` snapshots `2026-05-06`
- `ewr-demo-public` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/spx_2026-05-13.csv` snapshots `2026-05-13`
- `ewr-demo-public` `future_sidecar_csv` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-demo-public/es_sidecar.csv` snapshots `2026-04-01, 2026-04-08, 2026-04-15, 2026-04-22, 2026-04-29, 2026-05-06, 2026-05-13`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-02.csv` snapshots `2020-03-02`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-03.csv` snapshots `2020-03-03`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-04.csv` snapshots `2020-03-04`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-05.csv` snapshots `2020-03-05`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-06.csv` snapshots `2020-03-06`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-09.csv` snapshots `2020-03-09`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-10.csv` snapshots `2020-03-10`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-11.csv` snapshots `2020-03-11`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-12.csv` snapshots `2020-03-12`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-13.csv` snapshots `2020-03-13`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-16.csv` snapshots `2020-03-16`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-17.csv` snapshots `2020-03-17`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-18.csv` snapshots `2020-03-18`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-19.csv` snapshots `2020-03-19`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2020-03-20.csv` snapshots `2020-03-20`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-02.csv` snapshots `2025-04-02`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-03.csv` snapshots `2025-04-03`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-04.csv` snapshots `2025-04-04`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-07.csv` snapshots `2025-04-07`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-08.csv` snapshots `2025-04-08`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-09.csv` snapshots `2025-04-09`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-10.csv` snapshots `2025-04-10`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-11.csv` snapshots `2025-04-11`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-14.csv` snapshots `2025-04-14`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-15.csv` snapshots `2025-04-15`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-16.csv` snapshots `2025-04-16`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-17.csv` snapshots `2025-04-17`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-18.csv` snapshots `2025-04-18`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-21.csv` snapshots `2025-04-21`
- `ewr-synthetic-stress-2020-2025` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/spx_2025-04-22.csv` snapshots `2025-04-22`
- `ewr-synthetic-stress-2020-2025` `future_sidecar_csv` -> `/Users/avan22/Executable World Resolution/.runtime/artifacts/demo_inputs/ewr-synthetic-stress-2020-2025/es_sidecar.csv` snapshots `2020-03-02, 2020-03-03, 2020-03-04, 2020-03-05, 2020-03-06, 2020-03-09, 2020-03-10, 2020-03-11, 2020-03-12, 2020-03-13, 2020-03-16, 2020-03-17, 2020-03-18, 2020-03-19, 2020-03-20, 2025-04-02, 2025-04-03, 2025-04-04, 2025-04-07, 2025-04-08, 2025-04-09, 2025-04-10, 2025-04-11, 2025-04-14, 2025-04-15, 2025-04-16, 2025-04-17, 2025-04-18, 2025-04-21, 2025-04-22`
- `free-lean-merged` `lean_indexoption_minute` -> `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210104_quote_european.zip` snapshots `2021-01-04`
- `free-lean-merged` `lean_indexoption_minute` -> `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210114_quote_european.zip` snapshots `2021-01-14`
- `free-lean-merged` `lean_indexoption_minute` -> `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spxw/20210104_quote_european.zip` snapshots `2021-01-04`
- `free-lean-merged` `lean_indexoption_minute` -> `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spxw/20230626_quote_european.zip` snapshots `2023-06-26`
- `free-lean-spx-2021q1` `lean_indexoption_minute` -> `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210104_quote_european.zip` snapshots `2021-01-04`
- `free-lean-spx-2021q1` `lean_indexoption_minute` -> `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210114_quote_european.zip` snapshots `2021-01-14`
- `real-spx-archive-2021q1` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/real_spx_from_archives/spx_20210104.csv` snapshots `2021-01-04`
- `real-spx-archive-2021q1` `datashop_option_eod_summary` -> `/Users/avan22/Executable World Resolution/.runtime/real_spx_from_archives/spx_20210114.csv` snapshots `2021-01-14`

## Commands Used

- `run-public-spx-eod`
- `run-public-spx-intervals`
- `run-free-spx-lean`
- `run-free-spx-generic-csv`
- `cache-yahoo-spx`
- `run-yahoo-cached-spx`
- `build-figure-book`
- `build-production-report`
- `build-free-source-report`
- `build-master-dossier`

## Phase Register

- `phase_0` `deterministic_harness`: Bit-identical replay of menu, surface fit, and payoff cube. | go/no-go `bit_identical_replay`
- `phase_1` `local_tensor`: Stable local tensor with low analytic-versus-probe disagreement. | go/no-go `tensor_stability`
- `phase_2` `pairwise_partition`: Stable pairwise LP engine and executable partition. | go/no-go `duplication_and_quote_stability`
- `phase_3` `contamination_gating`: Feasible-set contamination control changes real portfolio decisions. | go/no-go `feasible_set_contamination_control`
- `phase_4` `flagship_empirical_proof`: Flat-rank divergence with realized contamination validation. | go/no-go `benchmark_substitution_defeat`
- `phase_5` `menu_expansion_value`: Rank the marginal value of executable menu blocks on the same dated snapshot. | go/no-go `expansion_refines_resolution`
- `phase_6` `public_spx_ingestion`: Deterministic ingestion and replay of official public SPX snapshot files at study scale. | go/no-go `public_file_replay_and_lineage`
- `phase_7` `free_source_bridge`: Deterministic bridge for zero-cost local archives, cached live chains, and manual SPX chain exports with explicit provenance limits. | go/no-go `honest_free_source_lineage_without_false_equivalence`

## MVP Verdict

- Strongest study in the current artifact set: `ewr-demo-public`
- The MVP is complete as a system.
- The limiting factor for real flagship proof is external data richness, not missing implementation blocks.

