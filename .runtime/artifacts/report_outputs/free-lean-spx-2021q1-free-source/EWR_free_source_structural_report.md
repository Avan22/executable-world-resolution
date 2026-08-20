# EWR Free-Source Structural Report

## Executive Summary

- Study id: `free-lean-spx-2021q1`
- Flagship pass: `False`
- Matched pairs: `0`
- Source artifacts in study package: `2`
- Yahoo cached snapshots: `1`

## Hard Conclusion

- The free-source bridge is now a first-class production path.
- It is strong enough for deterministic engineering, honest falsification, and real memo generation.
- It is not an honest full replacement for Cboe DataShop on the flagship historical SPX proof unless richer archived chain history is already in hand.

## Source Capability Matrix

| Source | Zero Cost | Automated | Historical Chain | Current Chain | Official Exchange | Flagship Grade | Equivalence Score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cboe DataShop | no | yes | yes | yes | yes | yes | 1.00 |
| LEAN Local Archives | yes | yes | yes | no | no | no | 0.64 |
| Yahoo Finance Cached Live Chain | yes | yes | no | yes | no | no | 0.46 |
| Barchart Manual Export | no | no | no | yes | no | no | 0.35 |
| Market Chameleon Manual Export | no | no | no | yes | no | no | 0.32 |
| Optionistics Manual Export | no | no | no | yes | no | no | 0.30 |

## Implemented Free-Source Adapters

- `ingest-free-spx-lean` and `run-free-spx-lean` for local LEAN/QuantConnect-style SPX minute archives.
- `cache-yahoo-spx` for deterministic caching of the live Yahoo Finance SPX chain into replayable artifacts.
- `ingest-yahoo-cached-spx` and `run-yahoo-cached-spx` for building studies from multiple cached Yahoo snapshots.
- `ingest-free-spx-generic-csv` and `run-free-spx-generic-csv` for manual SPX chain exports normalized from non-Cboe sources.

## Current Empirical Result

- Current flagship pass: `False`
- Max EWR divergence: `0.000000`
- Max excess divergence: `0.000000`
- Mean contamination improvement: `0.000000`

## Failure and Falsification Status

- `benchmark_equivalence`: `CLEARED` | metric `0.0` | threshold `0.25`
- `no_flat_rank_divergence`: `TRIGGERED` | metric `0.0` | threshold `0.75`
- `chart_instability`: `TRIGGERED` | metric `0.0` | threshold `0.9`
- `quote_instability`: `TRIGGERED` | metric `inf` | threshold `0.2`
- `contamination_cap_failure`: `TRIGGERED` | metric `0.0` | threshold `0.05`
- `duplication_invariance_failure`: `CLEARED` | metric `0.0` | threshold `1e-06`
- `failure_state_suppression`: `CLEARED` | metric `0.0` | threshold `0.0`

## Snapshot Diagnostics

- `2021-01-04`: instruments `4`, worlds `9`, identified `True`, memo `SPX 5d EWR memo: 2 accept, 0 reroute, 2 kill, 0 unidentified`
- `2021-01-14`: instruments `4`, worlds `9`, identified `False`, memo `SPX 5d EWR memo: 0 accept, 0 reroute, 0 kill, 4 unidentified`

## Source Artifact Inventory

- `lean_indexoption_minute` `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210104_quote_european.zip` -> snapshots `2021-01-04`
- `lean_indexoption_minute` `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210114_quote_european.zip` -> snapshots `2021-01-14`

## Yahoo Cache Inventory

- `2026-04-23` -> quote_count `19145.0` raw `/Users/avan22/Executable World Resolution/.runtime/artifacts/free_ingestion/yahoo-live-spx-daily/yahoo_cache/2026-04-23/raw_payload.json`

## Production Verdict

- The strongest zero-cost path is now native in the repo.
- The remaining non-code bottleneck is richer real historical SPX chain coverage, not architecture.
- The system no longer needs paid data to run honestly; it only needs richer data if the goal is full flagship-grade proof.

