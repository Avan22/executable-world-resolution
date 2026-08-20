# EWR Deliverables Hub

This folder collects the current high-value EWR deliverables into one place using symlinks, so the source artifacts remain untouched while access stays simple.

Latest refresh: 2026-04-24. The figure books and report PDFs have been regenerated with the current EWR artifacts and the upgraded journal-style figure system.

## Quick Start

If you want the shortest path through the project, start here:

1. `reports/01_EWR_master_dossier.pdf`
2. `reports/02_EWR_MVP_report.pdf`
3. `reports/03_EWR_stress_flagship_production_report.pdf`
4. `reports/04_EWR_free_data_advancement_report.pdf`
5. `figure_books/02_EWR_stress_flagship_figure_book.pdf`
6. `docs/01_EWR_current_state_master.md`

## Folder Layout

### `docs/`

Core design and current-state documents:

- `01_EWR_current_state_master.md`
- `02_EWR_master_execution_build.md`
- `03_EWR_figure_system_master.md`

### `reports/`

Project progress, MVP, flagship, and empirical reporting:

- `01_EWR_master_dossier.pdf`
- `01_EWR_master_dossier.md`
- `02_EWR_MVP_report.pdf`
- `02_EWR_MVP_report.md`
- `03_EWR_stress_flagship_production_report.pdf`
- `03_EWR_stress_flagship_production_report.md`
- `04_EWR_free_data_advancement_report.pdf`
- `04_EWR_free_data_advancement_report.md`
- `05_EWR_free_lean_merged_report.pdf`
- `05_EWR_free_lean_merged_report.md`
- `06_EWR_free_source_structural_report.pdf`
- `06_EWR_free_source_structural_report.md`
- `07_EWR_real_spx_archive_report.pdf`
- `07_EWR_real_spx_archive_report.md`
- `08_EWR_demo_public_report.pdf`
- `08_EWR_demo_public_report.md`
- `09_EWR_ssrn_skeleton.md`

### `figure_books/`

Compiled figure packages:

- `01_EWR_demo_public_figure_book.pdf`
- `02_EWR_stress_flagship_figure_book.pdf`

### `figures/`

Individual figure PDFs split into:

- `figures/demo_public/main/`
- `figures/demo_public/appendix/`
- `figures/stress_flagship/main/`
- `figures/stress_flagship/appendix/`

These are the individual plates if you want single charts instead of the full figure books.

## Recommended Reading Order

### For the fastest orientation

1. `docs/01_EWR_current_state_master.md`
2. `reports/02_EWR_MVP_report.pdf`
3. `reports/01_EWR_master_dossier.pdf`

### For empirical conviction

1. `reports/03_EWR_stress_flagship_production_report.pdf`
2. `reports/04_EWR_free_data_advancement_report.pdf`
3. `figure_books/02_EWR_stress_flagship_figure_book.pdf`

### For free-data reality and limitations

1. `reports/05_EWR_free_lean_merged_report.pdf`
2. `reports/06_EWR_free_source_structural_report.pdf`
3. `reports/07_EWR_real_spx_archive_report.pdf`

## Notes

- This folder is an access layer, not a second source of truth.
- Files here are symlinks to the real artifacts and docs.
- If a source artifact is regenerated, the link here still points to the latest file at that path.
