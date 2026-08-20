# EWR Current State Master

Updated: 2026-04-24  
Project root: `/Users/avan22/Executable World Resolution`

Latest artifact refresh: the figure books and report PDFs were regenerated on 2026-04-24 from the persisted studies after upgrading the plotting grammar to the current journal-style figure system. This refresh changed presentation artifacts only; it did not change study results, matched pairs, tensors, benchmark scores, or falsification outcomes.

## Executive Status

Executable World Resolution (EWR) is now a production-grade market-metrology system with deterministic lineage, LP/SOCP optimization, memo output, report generation, figure-book generation, local web delivery, free-source ingestion, and a live append-only Yahoo SPX daily cache path.

The build is strongest in synthetic empirical proof and production architecture:

- Synthetic flagship is strong and publication-grade.
- All 7 hard kill criteria clear on the stronger synthetic stress-regime study.
- Real free-data studies fail honestly when the data is too sparse.
- The Yahoo free-data path is now dense enough and has been automated for daily end-of-day accumulation.

The current honest state is:

- `architecture`: production-grade
- `determinism`: production-grade
- `synthetic flagship`: publication-grade
- `real free-data flagship`: not yet reached because dated Yahoo history has only started accumulating

## Primary Product

The primary product remains the institutional memo generated from the hierarchy:

`κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> institutional memo`

The memo is supported by:

- deterministic artifact lineage
- flagship empirical study engine
- falsification suite
- figure package
- report package
- web product

## Build Completion by Phase

### Phase 0: Deterministic Harness

Completed.

Delivered:

- deterministic manifests
- hash-based lineage
- replayable snapshot packaging
- reproducible report and figure exports

Key code:

- `src/ewr/registry/manifest.py`
- `src/ewr/registry/hash_utils.py`
- `src/ewr/registry/store.py`

### Phase 1: Surface / World Engine

Completed.

Delivered:

- forward extraction
- implied-vol inversion
- deterministic close-surface fitting
- observable atlas coordinates
- deterministic surface completion
- dual-estimated tensor path

Key code:

- `src/ewr/services/surface_world.py`
- `src/ewr/services/tensor_partition.py`

### Phase 2: Payoff Cube / Jacobian / Pairwise LP / Partition

Completed.

Delivered:

- real payoff cube from completed world nodes
- real Jacobian estimation
- pairwise LP separation
- executable partitions
- duplicate-exposure collapse

Key code:

- `src/ewr/services/payoff_cube.py`
- `src/ewr/services/optimization.py`

### Phase 3: Contamination-Constrained Thesis Gating

Completed.

Delivered:

- contamination cone inside the feasible set
- nuisance-pair constraints
- thesis labeling
- memo generation

Key code:

- `src/ewr/services/thesis.py`
- `src/ewr/services/memo.py`
- `src/ewr/services/optimization.py`

### Phase 4: Flagship Empirical Engine

Completed.

Delivered:

- matched-date flagship study engine
- benchmark defeat framework
- realized nuisance-vs-target attribution
- automated hard-kill artifacts

Key code:

- `src/ewr/services/empirical.py`

### Phase 5: Historical Runner / Menu Expansion

Completed.

Delivered:

- persisted historical study runner
- replay from stored artifacts
- menu-expansion study
- failure appendix export

Key code:

- `src/ewr/services/historical_runner.py`
- `src/ewr/services/menu_expansion.py`

### Phase 6: Public Ingestion / Web Product / Figure System

Completed.

Delivered:

- public-file ingestion
- figure book pipeline
- production report pipeline
- local website

Key code:

- `src/ewr/services/public_ingestion.py`
- `src/ewr/figures/*`
- `src/ewr/reports/*`
- `src/ewr/webapp.py`

### Phase 7: Free-Source Bridge / Yahoo Daily Automation

Completed and live.

Delivered:

- LEAN free-source bridge
- generic CSV bridge
- Yahoo live chain cache
- Yahoo free-data audit
- append-only daily Yahoo cache orchestrator
- valid-snapshot pool management
- automatic real-data study trigger once enough dated snapshots exist

Key code:

- `src/ewr/services/free_source_ingestion.py`
- `src/ewr/services/free_data_audit.py`
- `src/ewr/services/yahoo_daily_cache.py`
- `ewr_daily_cache.py`

## Core Empirical Results

### 1. Original Synthetic Flagship

Status: passed.

Headline result:

- same menu
- same classical rank
- materially different EWR
- benchmark divergence much smaller than EWR divergence

Historical headline from the earlier synthetic flagship:

- `EWR divergence = 26.87`
- `benchmark divergence = 0.42`
- `excess divergence = 26.54`

This result established the category proof.

### 2. Stronger Synthetic Stress-Regime Flagship

Status: passed and now serves as the strongest flagship study in the repo.

Study id:

- `ewr-synthetic-stress-2020-2025`

Coverage:

- March 2020 COVID regime
- April 2025 tariff-stress regime
- 30 dated snapshots

Summary metrics:

- `matched_pair_count = 6`
- `hard_fail_count = 0`
- `max_ewr_divergence = 25.851918`
- `max_benchmark_divergence = 1.368668`
- `max_excess_divergence = 24.868125`
- `mean_contamination_improvement = 0.378862`

Interpretation:

- the flagship argument survives beyond a narrow synthetic demo
- benchmark substitution is still defeated
- contamination control still adds real decision value
- all hard kill criteria remain clear

Primary artifacts:

- `.runtime/artifacts/studies/ewr-synthetic-stress-2020-2025/study_artifacts/flagship_study.json`
- `.runtime/artifacts/report_outputs/ewr-synthetic-stress-2020-2025/EWR_production_report.pdf`
- `.runtime/artifacts/figure_outputs/ewr-synthetic-stress-2020-2025/book/EWR_figure_book.pdf`

### 3. Real Free-Data LEAN Study

Status: failed honestly.

Study id:

- `free-lean-merged`

Summary:

- same-day `SPX + SPXW` merge was fixed and improved menu density materially
- the data still did not produce enough overlapping dense dated snapshots for a real flagship matched-pair proof

Summary metrics:

- `matched_pair_count = 0`
- `hard_fail_count = 4`

Important finding:

- the real historical free-data bottleneck is source sparsity, not an accidental internal filter bug

Primary artifacts:

- `.runtime/artifacts/report_outputs/free-lean-merged/EWR_production_report.pdf`
- `.runtime/artifacts/audits/free-data-gap-20260423/lean_filter_audit.json`
- `.runtime/artifacts/audits/free-data-gap-20260423/lean_filter_audit.md`

### 4. Real Yahoo Daily Snapshot Seed

Status: passed for a single real date and now ready for accumulation.

Cache id:

- `yahoo-live-spx-daily`

Seeded real snapshot:

- `snapshot_id = 2026-04-23`
- `snapshot_ts = 2026-04-23T20:28:24Z`
- `raw_quote_count = 19145`
- `menu_instrument_count = 16973`
- `fit_status = SUCCESS`
- `under_resolved = false`
- root split:
  - `SPX = 6158`
  - `SPXW = 12987`

Artifact ids:

- cache artifact: `69f5bc24dc23755df54666d04252ef45dd9f60e898899409351d657f87a68f96`
- audit artifact: `a478e42e64653b05f876a39833d5896a6f2580e39ad3877411507628c1430449`
- daily run artifact: `9d60bec6e061b2fa22bf57b55c3de1cb2b95f0affd9fe3e877a9990bed5aa4e6`

Interpretation:

- Yahoo solves density
- Yahoo does not yet solve history because only one valid date exists so far
- the correct next step is accumulation, not reinterpretation

Primary artifacts:

- `.runtime/artifacts/free_ingestion/yahoo-live-spx-daily/yahoo_cache/2026-04-23/cache_artifact.json`
- `.runtime/artifacts/audits/yahoo-live-spx-daily-2026-04-23/yahoo_cache_audit.json`
- `.runtime/artifacts/free_ingestion/yahoo-live-spx-daily/daily_cache/snapshot_status/2026-04-23.json`
- `.runtime/artifacts/free_ingestion/yahoo-live-spx-daily/daily_cache/valid_snapshot_pool.json`
- `.runtime/cache_log.jsonl`

## Free-Data Bottleneck: Honest Diagnosis

The free-data bottleneck is now characterized precisely.

### LEAN

The problem was not a hidden DTE filter.

Current production thresholds:

- `min_open_interest_for_shorts = 500`
- `min_daily_volume_for_shorts = 50`
- `max_mid_width_pct_atm = 0.15`
- `max_mid_width_pct_wings = 0.25`
- `allow_long_only_wings = true`
- `max_snapshot_deviation_seconds = 180`
- `hard_dte_window = null`

Conclusion:

- LEAN free historical data is sparse at the source-file level
- relaxing thresholds would not honestly solve matched-pair history

### Yahoo

The main Yahoo issues were fixed:

- root preservation is correct
- snapshot timestamp handling is correct
- stale-quote misclassification from `lastTradeDate` is fixed

Conclusion:

- Yahoo live capture is now dense enough for EWR
- the only remaining issue is time accumulation

## What Is Working End to End

The following paths are fully operational.

### Core system

- deterministic world construction
- payoff and Jacobian generation
- pairwise LP separation
- executable partitions
- thesis gating with contamination cone
- flagship study engine
- hard-kill falsification suite

### Reports

- production report PDFs
- free-source structural report PDFs
- free-data advancement report PDFs
- MVP report
- master dossier
- SSRN skeleton markdown

### Figures

- full figure book
- main-paper and appendix figure suite
- flagship plate

### Website

- local web app for study execution and artifact viewing

### Free-source ingestion

- LEAN archive path
- generic CSV path
- Yahoo live cache path

### Daily Yahoo automation

- append-only daily capture
- holiday/weekend skip
- quality audit after capture
- valid-snapshot pool maintenance
- automatic study trigger at 5+ valid dates
- threshold notification at `matched_pairs >= 3` and `hard_fails = 0`

## Key Working Files

### Build and design docs

- `docs/EWR_master_execution_build.md`
- `docs/EWR_figure_system_master.md`

### Runtime and orchestration

- `src/ewr/cli.py`
- `src/ewr/services/historical_runner.py`
- `src/ewr/services/empirical.py`
- `src/ewr/services/yahoo_daily_cache.py`
- `ewr_daily_cache.py`

### Optimization and measurement

- `src/ewr/services/surface_world.py`
- `src/ewr/services/payoff_cube.py`
- `src/ewr/services/optimization.py`
- `src/ewr/services/tensor_partition.py`
- `src/ewr/services/thesis.py`

### Reports and figures

- `src/ewr/reports/production_report.py`
- `src/ewr/reports/free_data_advancement_report.py`
- `src/ewr/reports/paper_skeleton.py`
- `src/ewr/reports/master_dossier.py`
- `src/ewr/figures/builders.py`
- `src/ewr/figures/book.py`

## Reports and Figure Packages Already Generated

### Reports

- `.runtime/artifacts/report_outputs/ewr-synthetic-stress-2020-2025/EWR_production_report.pdf`
- `.runtime/artifacts/report_outputs/ewr-synthetic-stress-2020-2025-free-data-upgrade/EWR_free_data_advancement_report.pdf`
- `.runtime/artifacts/report_outputs/free-lean-merged/EWR_production_report.pdf`
- `.runtime/artifacts/report_outputs/free-lean-spx-2021q1-free-source/EWR_free_source_structural_report.pdf`
- `.runtime/artifacts/report_outputs/master_dossier/EWR_master_dossier.pdf`
- `.runtime/artifacts/report_outputs/mvp_report/EWR_MVP_report.pdf`
- `.runtime/artifacts/report_outputs/paper_skeleton/EWR_ssrn_skeleton.md`

### Figure books

- `.runtime/artifacts/figure_outputs/ewr-demo-public/book/EWR_figure_book.pdf`
- `.runtime/artifacts/figure_outputs/ewr-synthetic-stress-2020-2025/book/EWR_figure_book.pdf`

## Yahoo Daily Cache Deployment

### Scheduler script

- `ewr_daily_cache.py`

### macOS launchd file

- `ops/launchd/com.avan22.ewr.yahoo.daily.cache.plist`

Behavior:

- runs locally with the absolute project path already filled in
- launchd schedule brackets the `16:30 ET` target using local time
- the script itself enforces the ET window and trading-day logic

### cron file

- `ops/cron/ewr_daily_cache.crontab`

Behavior:

- uses `TZ=America/New_York`
- runs exactly at `16:30 ET` on weekdays

## Validation Status

Current verification:

- `43 passed in 281.57s`
- `ruff check src tests ewr_daily_cache.py` passed
- `python3 -m compileall -q src ewr_daily_cache.py` passed

Important late hardening:

- solver fallback logic was tightened so numerical fallback cannot silently accept a contamination-cone violating portfolio after a genuine infeasibility result

This was a real loophole and has been closed.

## Current Honest Limitation

The single material limitation is still dated real free-data history.

What is true:

- the system can now ingest, audit, and retain dense real Yahoo SPX snapshots
- one real valid dated Yahoo snapshot exists
- the pool and automation are append-only and production-safe

What is not yet true:

- there are not yet enough distinct valid Yahoo dates to run the real-data matched-pair flagship threshold

That threshold remains:

- `matched_pairs >= 3`
- `hard_fails = 0`

The build is set up to attempt that automatically once there are `5+` valid dated Yahoo snapshots.

## What Happens Next

The next real milestone is mechanical, not architectural:

1. keep the daily Yahoo cache running after each US close
2. accumulate 5 or more valid dates
3. let the orchestrator auto-attempt the real Yahoo study
4. inspect:
   - `matched_pair_count`
   - `hard_fail_count`
   - `pass_flag`
5. if the threshold clears, the real free-data flagship is reached
6. if it fails, preserve the failure artifact and report it honestly

## Bottom Line

EWR is now a finished production research instrument with:

- deterministic infrastructure
- production-grade optimization and memo output
- a strong synthetic flagship
- honest real-data failure handling
- a live free-data accumulation path for the real Yahoo flagship

The architecture is no longer the bottleneck.  
The only remaining uncertainty is whether several weeks of valid free Yahoo closes will produce enough dated matched pairs to clear the real-data threshold. The system is now built to answer that question honestly on its own.
