# Executable World Resolution

EWR is a deterministic market-metrology system for measuring the installed ability of the current tradable menu to distinguish future worlds under real admissibility constraints.

This repository is intentionally split into two layers:

- `src/ewr`: deterministic production code that is allowed to generate primary artifacts.
- `research`: exploratory work that may inform production, but may not generate publication-grade outputs directly.

The production hierarchy is non-negotiable:

`κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> institutional memo`

The memo is the product. All other modules exist to support the memo and its falsification trail.

## Installation

Requires Python >= 3.11.

```bash
pip install -e .
```

Convex problems are solved with CVXPY over CLARABEL/OSQP/SCS; linear programs use
HiGHS via `scipy.optimize.linprog(method="highs")`. All are open-source, which is
why this repository is MIT-licensed (see `LICENSE`).

## Reproducibility Artifacts

This repository ships the **pre-built artifacts** backing the paper's results under
`.runtime/artifacts/`. You do not need to re-run the pipeline to inspect them.

A curated, human-readable index of the same outputs (reports, figure books, figures)
is in `deliverables/`, which consists of relative symlinks into `.runtime/artifacts/`.

### How the cited artifact IDs are computed (read this before verifying)

> **`sha256sum` on an artifact file will NOT match the cited ID. This is expected
> and is not evidence that the artifact was altered.**

Every `artifact_id` / `style_hash` in this project is a SHA-256 over a
**canonicalized JSON payload**, not over the file's raw bytes. The canonical form is
defined in [`src/ewr/registry/hash_utils.py`](src/ewr/registry/hash_utils.py):

```python
def stable_sha256(obj):
    payload = json.dumps(_normalize(obj), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
```

`_normalize` recursively expands dataclasses, sorts dict keys, and coerces tuples to
lists. Two further consequences:

- The hashed payload is a **selected subset** of fields, not the whole file, and the
  subset differs per artifact type. An artifact file also contains its own
  `artifact_id`, so hashing the file whole would be circular.
- Some payloads intentionally include **absolute filesystem paths** (e.g. the study
  package hashes `manifest_path`). Those paths are preserved verbatim in the
  published artifacts precisely so the cited IDs remain reproducible. Rewriting them
  would change the canonical payload and invalidate the published hashes.

### Verifying the cited IDs

Run:

```bash
python3 verify_cited_artifacts.py
```

This recomputes all five cited IDs from the published artifacts and prints
PASS/FAIL for each. Expected output is five `PASS` lines.

| Cited ID | Field | Source file | Hash payload defined in |
|---|---|---|---|
| `5d905fde7942` | `artifact_id` | `.runtime/artifacts/public_ingestion/ewr-synthetic-stress-2020-2025/package_artifact.json` | `services/public_ingestion.py:512` |
| `992e4999fc35` | `artifact_id` | `.runtime/artifacts/studies/ewr-synthetic-stress-2020-2025/study_artifacts/flagship_study.json` | `services/empirical.py` (`DeterministicFlagshipStudyEngine.run`) |
| `69f5bc24dc23755d` | `artifact_id` | `.runtime/artifacts/free_ingestion/yahoo-live-spx-daily/yahoo_cache/2026-04-23/cache_artifact.json` | `services/free_source_ingestion.py:333` |
| `a478e42e64653b05` | `artifact_id` | `.runtime/artifacts/audits/yahoo-live-spx-daily-2026-04-23/yahoo_cache_audit.json` | `services/free_data_audit.py:126` |
| `e64bc3f0655c` | `style_hash` | `.runtime/artifacts/figure_outputs/ewr-synthetic-stress-2020-2025/figure_manifest.json` | `figures/book.py:51` |

The figure-book `style_hash` additionally folds in SHA-256 digests of the five figure
source files (`book.py`, `builders.py`, `captions.py`, `style.py`, `transforms.py`),
so it doubles as an integrity check that the figure code is unmodified.

### Pre-registered kill rules and pairwise capital matrices

The seven pre-registered falsification rules are declared in
[`src/ewr/falsification/catalog.py`](src/ewr/falsification/catalog.py) and their
evaluated thresholds are persisted in the `failure_artifacts` array of
`.runtime/artifacts/studies/ewr-synthetic-stress-2020-2025/study_artifacts/flagship_study.json`:

| `rule_id` | Severity | Threshold | Observed |
|---|---|---|---|
| `benchmark_equivalence` | HARD_KILL | 0.25 | 24.8681 |
| `no_flat_rank_divergence` | HARD_KILL | 0.75 | 25.8519 |
| `chart_instability` | HARD_KILL | 0.9 | 1.0 |
| `quote_instability` | HARD_KILL | 0.2 | 0.0001 |
| `contamination_cap_failure` | HARD_KILL | 0.05 | 0.3789 |
| `duplication_invariance_failure` | HARD_KILL | 1e-06 | 0.0 |
| `failure_state_suppression` | HARD_KILL | 0.0 | 0.0 |

Pairwise capital matrices are persisted per snapshot under the `pairwise` key of
`.runtime/artifacts/studies/ewr-synthetic-stress-2020-2025/snapshots/<snapshot_id>/snapshot_bundle.json`
(30 snapshots), alongside the `matched_pairs` array in `flagship_study.json`.

### Daily orchestrator

`ewr_daily_cache.py` at the repository root is the append-only daily Yahoo SPX cache
runner referenced in the paper. Scheduler definitions are in `ops/launchd/` and
`ops/cron/`; both contain machine-specific absolute paths and will need editing for
your environment.

### Not included

Two uncited duplicate ingestion iterations (`free_ingestion/yahoo-live-spx/` and
`free_ingestion/yahoo-live-spx-validated/`, ~45MB) are excluded via `.gitignore`.
No cited hash depends on them; only `yahoo-live-spx-daily` is referenced by the paper.

## Public SPX Production Workflow

The public-data build is file-based and deterministic. It is designed for official local SPX/SPXW quote files, not scraping.

Supported public inputs:

- Cboe-style SPX EOD Summary `.csv` or `.zip`
- Cboe-style SPX interval quote `.csv` or `.zip`
- Optional ES sidecar `.csv` with `snapshot_ts,symbol,expiry,bid,ask[,mid][,volume]`
- Optional chart-history `.csv` or `.json` with columns/keys `x,a,s,tau`

Operator flow:

```bash
ewr run-public-spx-eod \
  --artifact-root /abs/path/artifacts \
  --study-id spx_public_1545 \
  --source /abs/path/eod_files_dir \
  --selector 1545 \
  --chart-history /abs/path/chart_history.csv
```

```bash
ewr run-public-spx-intervals \
  --artifact-root /abs/path/artifacts \
  --study-id spx_public_close \
  --source /abs/path/interval_files_dir \
  --selector 16:00 \
  --future-sidecar /abs/path/es_sidecar_dir \
  --chart-history /abs/path/chart_history.csv
```

Website flow:

```bash
ewr serve-web --artifact-root /abs/path/artifacts --host 127.0.0.1 --port 8000
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000) and upload:

- official SPX/SPXW EOD Summary or interval files
- optional ES sidecars
- optional chart history

The website runs the same deterministic ingestion, validation, flagship study, menu expansion, memo generation, and failure-appendix pipeline as the CLI. It is not a demo shell over synthetic outputs.

Artifacts are persisted under:

- `public_ingestion/<study_id>/study_manifest.json`
- `public_ingestion/<study_id>/source_artifacts.json`
- `public_ingestion/<study_id>/validation_artifact.json`
- `public_ingestion/<study_id>/snapshots/<snapshot_id>/snapshot_input.json`
- `studies/<study_id>/...` for flagship study, memos, failure appendix, and menu expansion outputs

## Figure Workflow

The figure package is deterministic and artifact-driven. It reads persisted study outputs only; it does not call live services or rebuild the study in memory.

Build the synthetic public demo study:

```bash
ewr build-demo-study --artifact-root /abs/path/artifacts --study-id ewr-demo-public
```

Render the full figure suite and compiled figure book from a persisted study:

```bash
ewr build-figure-book --artifact-root /abs/path/artifacts --study-id ewr-demo-public
```

Or do both in one command:

```bash
ewr build-demo-figure-book --artifact-root /abs/path/artifacts --study-id ewr-demo-public
```

Figure outputs are persisted under:

- `figure_outputs/<study_id>/main/*.pdf`
- `figure_outputs/<study_id>/main/*.png`
- `figure_outputs/<study_id>/appendix/*.pdf`
- `figure_outputs/<study_id>/appendix/*.png`
- `figure_outputs/<study_id>/captions/*.txt`
- `figure_outputs/<study_id>/book/EWR_figure_book.pdf`
- `figure_outputs/<study_id>/figure_manifest.json`

Build the PDF production report and markdown companion:

```bash
ewr build-production-report --artifact-root /abs/path/artifacts --study-id ewr-demo-public
```

Or create the demo study, figures, and report in one command:

```bash
ewr build-demo-production-report --artifact-root /abs/path/artifacts --study-id ewr-demo-public
```

Report outputs are persisted under:

- `report_outputs/<study_id>/EWR_production_report.pdf`
- `report_outputs/<study_id>/EWR_production_report.md`
- `report_outputs/<study_id>/report_manifest.json`

## Zero-Cost Bridge Workflow

The free-source bridge is a first-class production path for zero-cost or already-held data. It does not pretend to be equivalent to official Cboe historical chain files, but it is deterministic, replayable, and fully lineage-tracked.

Supported free-source paths:

- Local LEAN / QuantConnect-style SPX minute quote archives plus universe files
- Cached live Yahoo Finance SPX chains
- Manual SPX chain CSV exports normalized from other sources you already have

Build and run a study from local LEAN SPX archives:

```bash
ewr run-free-spx-lean \
  --artifact-root /abs/path/artifacts \
  --study-id free_lean_spx \
  --quote-archive /abs/path/20210104_quote_european.zip /abs/path/20210114_quote_european.zip \
  --universe /abs/path/20210104.csv /abs/path/20210114.csv \
  --index-daily /abs/path/spx.zip \
  --selector 15:59
```

Cache the current Yahoo SPX chain:

```bash
ewr cache-yahoo-spx \
  --artifact-root /abs/path/artifacts \
  --cache-id yahoo_live_spx \
  --symbol ^SPX
```

Build and run a study from cached Yahoo snapshots:

```bash
ewr run-yahoo-cached-spx \
  --artifact-root /abs/path/artifacts \
  --study-id yahoo_cached_spx \
  --cache-id yahoo_live_spx \
  --snapshot-id 2026-04-23 2026-04-24 2026-04-27
```

Run the append-only daily Yahoo cache orchestrator, which skips non-trading days, honors the 16:30 ET target window, audits the new snapshot, maintains the valid-snapshot pool, and automatically attempts a real-data Yahoo study once five or more valid dates exist:

```bash
python3 /abs/path/ewr_daily_cache.py \
  --artifact-root /abs/path/artifacts \
  --cache-id yahoo-live-spx-daily
```

Build and run a study from manual SPX chain CSV files:

```bash
ewr run-free-spx-generic-csv \
  --artifact-root /abs/path/artifacts \
  --study-id free_manual_spx \
  --source /abs/path/manual_exports \
  --source-label market_chameleon
```

Generate the free-source structural report:

```bash
ewr build-free-source-report \
  --artifact-root /abs/path/artifacts \
  --study-id free_lean_spx \
  --cache-id yahoo_live_spx
```

Audit the free-source bottleneck, emit a manual CSV template, and persist gate-by-gate attrition:

```bash
ewr audit-free-source-paths \
  --artifact-root /abs/path/artifacts \
  --audit-id free_data_gap \
  --quote-archive /abs/path/lean_quotes \
  --universe /abs/path/lean_universes \
  --index-daily /abs/path/spx.zip \
  --selector 15:59 \
  --cache-id yahoo_live_spx
```

Build the longer synthetic stress-regime flagship study:

```bash
ewr build-stress-study \
  --artifact-root /abs/path/artifacts \
  --study-id ewr-synthetic-stress-2020-2025
```

Write the SSRN paper skeleton:

```bash
ewr build-paper-skeleton \
  --artifact-root /abs/path/artifacts \
  --study-id ewr-synthetic-stress-2020-2025 \
  --real-study-id free-lean-merged real-spx-archive-2021q1
```

Compile the free-data advancement report:

```bash
ewr build-free-data-advancement-report \
  --artifact-root /abs/path/artifacts \
  --study-id ewr-synthetic-stress-2020-2025 \
  --lean-audit-path /abs/path/artifacts/audits/free_data_gap/lean_filter_audit.json \
  --yahoo-audit-path /abs/path/artifacts/audits/free_data_gap/yahoo_cache_audit.json \
  --template-markdown-path /abs/path/artifacts/free_templates/free_data_gap/generic_spx_chain_template.md \
  --paper-skeleton-path /abs/path/artifacts/report_outputs/paper_skeleton/EWR_ssrn_skeleton.md \
  --real-study-id free-lean-merged real-spx-archive-2021q1
```

## Master Dossier Workflow

The master dossier is the top-to-bottom PDF that consolidates architecture, implementation, empirical outputs, figures, failure states, free-source bridge status, and artifact inventory across all persisted studies.

Build the full master dossier:

```bash
ewr build-master-dossier \
  --artifact-root /abs/path/artifacts \
  --flagship-study-id ewr-demo-public
```

Master dossier outputs are persisted under:

- `report_outputs/master_dossier/EWR_master_dossier.pdf`
- `report_outputs/master_dossier/EWR_master_dossier.md`
- `report_outputs/master_dossier/master_dossier_manifest.json`

Hard rules:

- If there is no defensible forward anchor, the snapshot is rejected.
- If the package fails validation, that validation artifact is part of the record.
- If the flagship study fails, the failure appendix is a first-class output, not a suppressed error.

## License

MIT — see [LICENSE](LICENSE).
