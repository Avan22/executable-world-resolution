from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from textwrap import fill

import matplotlib

matplotlib.use("Agg")

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages

from ewr.config import load_yaml
from ewr.figures.book import FigureBookBuilder
from ewr.figures.style import PALETTE, apply_style
from ewr.figures.transforms import load_study, ordered_contexts
from ewr.pipeline.phases import PHASES
from ewr.registry.hash_utils import stable_sha256


@dataclass(frozen=True)
class ReportBuildResult:
    study_id: str
    output_root: str
    pdf_path: str
    markdown_path: str
    manifest_path: str
    figure_manifest_path: str
    report_hash: str


class ProductionReportBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(self, study_id: str, output_root: str | Path | None = None) -> ReportBuildResult:
        study = load_study(self.artifact_root, study_id, require_matched_pairs=False)
        figure_result = None
        figure_manifest: dict[str, object] | None = None
        if study.matched_pairs:
            figure_result = FigureBookBuilder(self.artifact_root).build(study_id=study_id)
            figure_manifest = json.loads(Path(figure_result.manifest_path).read_text(encoding="utf-8"))

        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "report_outputs" / study_id).resolve()
        )
        root.mkdir(parents=True, exist_ok=True)
        pdf_path = root / "EWR_production_report.pdf"
        markdown_path = root / "EWR_production_report.md"
        manifest_path = root / "report_manifest.json"

        markdown = self._build_markdown(
            study,
            figure_manifest,
            "" if figure_result is None else figure_result.book_pdf_path,
        )
        markdown_path.write_text(markdown, encoding="utf-8")

        with PdfPages(pdf_path) as pdf:
            for figure in self._build_pages(
                study,
                figure_manifest,
                "" if figure_result is None else figure_result.book_pdf_path,
            ):
                pdf.savefig(figure)
                plt.close(figure)

        report_hash = stable_sha256(
            {
                "study_id": study_id,
                "figure_manifest_sha256": None if figure_manifest is None else figure_manifest["manifest_sha256"],
                "summary_metrics": study.flagship.summary_metrics,
                "failure_rules": [asdict(failure) for failure in study.flagship.failure_artifacts],
            }
        )
        payload = {
            "study_id": study_id,
            "artifact_root": str(self.artifact_root),
            "output_root": str(root),
            "pdf_path": str(pdf_path),
            "markdown_path": str(markdown_path),
            "figure_manifest_path": "" if figure_result is None else figure_result.manifest_path,
            "figure_book_path": "" if figure_result is None else figure_result.book_pdf_path,
            "report_hash": report_hash,
            "summary_metrics": dict(study.flagship.summary_metrics),
            "matched_pair_count": len(study.matched_pairs),
            "pass_flag": study.flagship.pass_flag,
        }
        payload["manifest_sha256"] = stable_sha256(payload)
        manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return ReportBuildResult(
            study_id=study_id,
            output_root=str(root),
            pdf_path=str(pdf_path),
            markdown_path=str(markdown_path),
            manifest_path=str(manifest_path),
            figure_manifest_path="" if figure_result is None else figure_result.manifest_path,
            report_hash=report_hash,
        )

    def _build_pages(self, study, figure_manifest: dict[str, object] | None, figure_book_path: str) -> list[plt.Figure]:
        apply_style()
        pages: list[plt.Figure] = []
        pages.append(self._cover_page(study, figure_manifest))
        pages.append(self._system_page(study))
        pages.append(self._mvp_page(study))
        pages.append(self._empirical_summary_page(study))
        pages.append(self._snapshot_page(study))
        pages.append(self._matched_pairs_page(study))
        if figure_manifest is not None:
            pages.append(self._single_image_page(study, self._figure_png(figure_manifest, "figure_02_flagship"), "Flagship Figure"))
            pages.append(self._double_image_page(study, figure_manifest, "figure_04_benchmark_defeat", "figure_05_contamination", "Benchmark Defeat and Contamination Control"))
            pages.append(self._double_image_page(study, figure_manifest, "figure_07_stability", "figure_a6_lineage", "Stability, Validation, and Lineage"))
            pages.append(self._double_image_page(study, figure_manifest, "figure_a4_menu_expansion", "figure_08_governance", "Menu Expansion and Governance"))
        else:
            pages.append(self._failure_text_page(study))
        pages.append(self._memo_page(study, figure_book_path))
        return pages

    def _build_markdown(self, study, figure_manifest: dict[str, object] | None, figure_book_path: str) -> str:
        constraints = load_yaml(self._project_root() / "configs" / "constraints.yaml")
        chart = load_yaml(self._project_root() / "configs" / "chart.yaml")
        solver = load_yaml(self._project_root() / "configs" / "solver.yaml")
        lines = [
            "# Executable World Resolution Production Report",
            "",
            "## Executive Summary",
            "",
            f"- Study id: `{study.study_id}`",
            f"- Flagship pass: `{study.flagship.pass_flag}`",
            f"- Matched pairs: `{len(study.matched_pairs)}`",
            f"- Max EWR divergence: `{study.flagship.summary_metrics['max_ewr_divergence']:.6f}`",
            f"- Max excess divergence over benchmarks: `{study.flagship.summary_metrics['max_excess_divergence']:.6f}`",
            f"- Mean contamination improvement: `{study.flagship.summary_metrics['mean_contamination_improvement']:.6f}`",
            "",
            "## Production Hierarchy",
            "",
            "- `κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> institutional memo`",
            "",
            "## Phase Status",
            "",
        ]
        for phase in PHASES:
            lines.append(f"- `{phase.phase_id}` `{phase.name}`: {phase.objective} | go/no-go `{phase.go_no_go}`")

        lines.extend(
            [
                "",
                "## MVP Configuration",
                "",
                f"- Chart version: `{chart['chart_version']}`",
                f"- Surface model: `{chart['surface_model']}`",
                f"- Horizon: `{chart['horizon_trading_days']}` trading days",
                f"- LP solver order: `{', '.join(solver['lp_solver_order'])}`",
                f"- SOCP solver order: `{', '.join(solver['socp_solver_order'])}`",
                f"- Budget ladder: `{constraints['budgets']['ladder']}`",
                f"- Contamination rho: `{constraints['contamination']['rho']}`",
                "",
                "## Empirical Findings",
                "",
            ]
        )
        for pair in study.matched_pairs[:5]:
            lines.append(
                f"- `{pair.left_snapshot_id}` vs `{pair.right_snapshot_id}`: "
                f"EWR divergence `{pair.ewr_divergence_score:.6f}`, "
                f"benchmark divergence `{pair.benchmark_divergence_score:.6f}`, "
                f"label flips `{float(pair.outputs.get('label_flip_count', 0.0)):.0f}`"
            )

        lines.extend(
            [
                "",
                "## Failure and Falsification Status",
                "",
            ]
        )
        for failure in study.flagship.failure_artifacts:
            state = "TRIGGERED" if failure.triggered else "CLEARED"
            lines.append(
                f"- `{failure.rule_id}`: `{state}` | metric `{failure.metric_value}` | threshold `{failure.threshold_value}`"
            )

        lines.extend(
            [
                "",
                "## Snapshot Diagnostics",
                "",
            ]
        )
        for context in ordered_contexts(study):
            bundle = context.snapshot_bundle
            memo = context.memo
            lines.append(
                f"- `{bundle.snapshot_id}`: instruments `{len(context.menu.instruments)}`, "
                f"worlds `{len(bundle.pairwise.world_ids)}`, "
                f"identified `{bundle.tensor.identified}`, "
                f"headline `{memo.headline}`"
            )

        lines.extend(
            [
                "",
                "## Artifact Outputs",
                "",
                f"- Figure book: `{figure_book_path or 'not generated for failed or unmatched study'}`",
                f"- Figure manifest: `{figure_manifest['manifest_sha256'] if figure_manifest is not None else 'not generated'}`",
                "",
            ]
        )
        if figure_manifest is not None:
            for record in figure_manifest["figure_outputs"]:
                lines.append(f"- `{record['number']}` `{record['title']}` -> `{record['pdf_path']}`")
        return "\n".join(lines) + "\n"

    def _cover_page(self, study, figure_manifest: dict[str, object] | None) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")
        figure.text(0.08, 0.88, "Executable World Resolution", fontsize=28, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        figure.text(0.08, 0.82, "Production Report", fontsize=18, color=PALETTE.muted)
        figure.text(
            0.08,
            0.72,
            "\n".join(
                [
                    f"Study id: {study.study_id}",
                    f"Flagship pass: {study.flagship.pass_flag}",
                    f"Snapshots: {len(study.contexts)}",
                    f"Matched pairs: {len(study.matched_pairs)}",
                    f"Report seed: {(figure_manifest['manifest_sha256'][:16] if figure_manifest is not None else 'no-figure-book')}",
                    f"Hard fail count: {study.flagship.summary_metrics['hard_fail_count']:.0f}",
                ]
            ),
            fontsize=11,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.8,
        )
        motif = figure.add_axes([0.60, 0.16, 0.28, 0.60])
        motif.set_axis_off()
        grid = np.array(
            [
                [0.06, 0.18, 0.55, 0.84],
                [0.09, 0.22, 0.47, 0.81],
                [0.13, 0.29, 0.61, 0.92],
                [0.05, 0.11, 0.20, 0.39],
            ]
        )
        motif.imshow(grid, cmap="Blues", aspect="auto")
        motif.plot([0, 1, 2, 3], [3.2, 2.4, 1.2, 0.4], color=PALETTE.accent, linewidth=2.3)
        motif.plot([0, 1, 2, 3], [2.9, 2.0, 1.1, 0.8], color=PALETTE.ewr_primary, linewidth=2.8)
        figure.text(0.08, 0.09, "Deterministic PDF assembled from persisted EWR study and figure artifacts.", fontsize=9.5, color=PALETTE.muted)
        return figure

    def _system_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "System Architecture and Phase Status", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.10, 0.42, 0.78])
        right = figure.add_axes([0.54, 0.10, 0.40, 0.78])
        left.axis("off")
        right.axis("off")

        hierarchy = [
            r"$\kappa_{t,H}(\omega,\omega')$ pairwise separation",
            r"$K_{t,H}$ pairwise capital matrix",
            r"$G_{t,H}(z)$ local resolution tensor",
            r"$\Pi_{t,H}(B)$ executable partition ladder",
            "Thesis gating: ACCEPT / REROUTE / KILL / UNIDENTIFIED",
            "Institutional memo as the primary artifact",
        ]
        left.text(0.0, 1.0, "Production Hierarchy\n\n" + "\n".join(hierarchy), ha="left", va="top", fontsize=11, color=PALETTE.text, linespacing=1.7)

        phase_lines = []
        for phase in PHASES:
            phase_lines.append(f"{phase.phase_id}  {phase.name}\n{fill(phase.objective, 42)}\nGo/no-go: {phase.go_no_go}")
        right.text(0.0, 1.0, "Phase Register\n\n" + "\n\n".join(phase_lines), ha="left", va="top", fontsize=9.8, color=PALETTE.text, linespacing=1.55)
        return figure

    def _mvp_page(self, study) -> plt.Figure:
        constraints = load_yaml(self._project_root() / "configs" / "constraints.yaml")
        chart = load_yaml(self._project_root() / "configs" / "chart.yaml")
        solver = load_yaml(self._project_root() / "configs" / "solver.yaml")
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "MVP Build, Constraints, and Solver Stack", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        ax_left = figure.add_axes([0.06, 0.12, 0.42, 0.76])
        ax_left.axis("off")
        ax_mid = figure.add_axes([0.50, 0.12, 0.20, 0.76])
        ax_mid.axis("off")
        ax_right = figure.add_axes([0.72, 0.12, 0.22, 0.76])
        ax_right.axis("off")

        ax_left.text(
            0.0,
            1.0,
            "Chart and World Engine\n\n"
            + "\n".join(
                [
                    f"chart_version: {chart['chart_version']}",
                    f"surface_model: {chart['surface_model']}",
                    f"horizon: {chart['horizon_trading_days']}d",
                    f"coordinates: {', '.join(item['id'] for item in chart['coordinates'])}",
                    f"radial_levels: {chart['local_atlas']['radial_levels']}",
                    f"tangent_probe_count: {chart['local_atlas']['tangent_probe_count']}",
                    f"medoid_count: {chart['historical_cloud']['medoid_count']}",
                    f"completion: {chart['completion']['objective']}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.5,
            color=PALETTE.text,
            linespacing=1.65,
        )
        ax_mid.text(
            0.0,
            1.0,
            "Constraints\n\n"
            + "\n".join(
                [
                    f"budgets: {constraints['budgets']['ladder']}",
                    f"rho: {constraints['contamination']['rho']}",
                    f"nuisance cap: {constraints['contamination']['nuisance_pair_cap_unit']}",
                    f"OI cap ratio: {constraints['caps']['per_contract_oi_ratio']}",
                    f"gross margin cap: {constraints['caps']['total_gross_margin']}",
                    f"premium cap: {constraints['caps']['total_gross_premium']}",
                    f"short credit haircut: {constraints['capital']['short_credit_haircut']}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=9.8,
            color=PALETTE.text,
            linespacing=1.65,
        )
        ax_right.text(
            0.0,
            1.0,
            "Solvers\n\n"
            + "\n".join(
                [
                    f"LP: {', '.join(solver['lp_solver_order'])}",
                    f"SOCP: {', '.join(solver['socp_solver_order'])}",
                    f"tensor disagreement threshold: {solver['instability_thresholds']['tensor_disagreement']}",
                    f"pairwise CV threshold: {solver['instability_thresholds']['key_cost_cv_under_one_tick_perturbation']}",
                    f"warm_start: {solver['warm_start']['enabled']}",
                    f"neighbor cache: {solver['warm_start']['cache_neighboring_dates']}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=9.8,
            color=PALETTE.text,
            linespacing=1.65,
        )
        return figure

    def _empirical_summary_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Empirical Summary and Kill-Rule Status", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.42, 0.78])
        left.axis("off")
        right = figure.add_axes([0.52, 0.12, 0.42, 0.78])
        right.axis("off")

        summary_lines = [
            f"pass_flag: {study.flagship.pass_flag}",
            f"matched_pair_count: {len(study.matched_pairs)}",
            f"max_ewr_divergence: {study.flagship.summary_metrics['max_ewr_divergence']:.6f}",
            f"max_benchmark_divergence: {study.flagship.summary_metrics['max_benchmark_divergence']:.6f}",
            f"max_excess_divergence: {study.flagship.summary_metrics['max_excess_divergence']:.6f}",
            f"mean_contamination_improvement: {study.flagship.summary_metrics['mean_contamination_improvement']:.6f}",
            f"hard_fail_count: {study.flagship.summary_metrics['hard_fail_count']:.0f}",
        ]
        left.text(0.0, 1.0, "Flagship Metrics\n\n" + "\n".join(summary_lines), ha="left", va="top", fontsize=11, color=PALETTE.text, linespacing=1.75)

        failures = []
        for failure in study.flagship.failure_artifacts:
            state = "CLEARED" if not failure.triggered else "TRIGGERED"
            failures.append(
                f"{failure.rule_id}: {state}\nmetric={failure.metric_value} threshold={failure.threshold_value}\n{fill(failure.message, 45)}"
            )
        right.text(0.0, 1.0, "Registered Falsification Rules\n\n" + "\n\n".join(failures), ha="left", va="top", fontsize=9.6, color=PALETTE.text, linespacing=1.55)
        return figure

    def _snapshot_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Snapshot-Level Diagnostics", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        axis = figure.add_axes([0.05, 0.08, 0.90, 0.82])
        axis.axis("off")
        headers = ["snapshot", "inst", "worlds", "accept", "reroute", "kill", "unid", "identified", "chart_agree", "pairwise_cv"]
        rows = ["  ".join(f"{header:<11}" for header in headers)]
        for context in ordered_contexts(study):
            bundle = context.snapshot_bundle
            counts = {"ACCEPT": 0, "REROUTE": 0, "KILL": 0, "UNIDENTIFIED": 0}
            for record in bundle.thesis_records.values():
                counts[record.decision.status.value] += 1
            row = [
                f"{bundle.snapshot_id:<11}",
                f"{len(context.menu.instruments):<11d}",
                f"{len(bundle.pairwise.world_ids):<11d}",
                f"{counts['ACCEPT']:<11d}",
                f"{counts['REROUTE']:<11d}",
                f"{counts['KILL']:<11d}",
                f"{counts['UNIDENTIFIED']:<11d}",
                f"{str(bundle.tensor.identified):<11}",
                f"{context.stability_evidence.chart_label_agreement:<11.3f}",
                f"{context.stability_evidence.quote_pairwise_cv:<11.6f}",
            ]
            rows.append("  ".join(row))
        axis.text(0.0, 1.0, "Snapshot Table\n\n" + "\n".join(rows), ha="left", va="top", fontsize=9.5, color=PALETTE.text, family="DejaVu Sans Mono", linespacing=1.5)
        return figure

    def _matched_pairs_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Matched-Date Ranking", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        axis = figure.add_axes([0.05, 0.08, 0.90, 0.82])
        axis.axis("off")
        headers = ["left", "right", "ewr_div", "bench_div", "excess", "flips", "tail_ratio", "topology"]
        rows = ["  ".join(f"{header:<12}" for header in headers)]
        for pair in study.matched_pairs:
            rows.append(
                "  ".join(
                    [
                        f"{pair.left_snapshot_id:<12}",
                        f"{pair.right_snapshot_id:<12}",
                        f"{pair.ewr_divergence_score:<12.4f}",
                        f"{pair.benchmark_divergence_score:<12.4f}",
                        f"{pair.ewr_divergence_score - pair.benchmark_divergence_score:<12.4f}",
                        f"{float(pair.outputs.get('label_flip_count', 0.0)):<12.0f}",
                        f"{float(pair.outputs.get('tail_eigen_log_ratio', 0.0)):<12.4f}",
                        f"{float(pair.outputs.get('partition_topology_distance', 0.0)):<12.4f}",
                    ]
                )
            )
        if not study.matched_pairs:
            rows.append("no matched-date pairs were identified under the registered flat-rank and menu-overlap filters")
        axis.text(0.0, 1.0, "Matched Pair Table\n\n" + "\n".join(rows), ha="left", va="top", fontsize=9.4, color=PALETTE.text, family="DejaVu Sans Mono", linespacing=1.45)
        return figure

    def _single_image_page(self, study, image_path: str, title: str) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, title, fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        axis = figure.add_axes([0.05, 0.10, 0.90, 0.80])
        axis.axis("off")
        axis.imshow(mpimg.imread(image_path))
        return figure

    def _double_image_page(self, study, figure_manifest: dict[str, object], left_key: str, right_key: str, title: str) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, title, fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.05, 0.12, 0.43, 0.76])
        left.axis("off")
        right = figure.add_axes([0.52, 0.12, 0.43, 0.76])
        right.axis("off")
        left.imshow(mpimg.imread(self._figure_png(figure_manifest, left_key)))
        right.imshow(mpimg.imread(self._figure_png(figure_manifest, right_key)))
        return figure

    def _memo_page(self, study, figure_book_path: str) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Memo Surface and Artifact Inventory", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.10, 0.42, 0.80])
        left.axis("off")
        right = figure.add_axes([0.52, 0.10, 0.42, 0.80])
        right.axis("off")

        memo_lines = []
        for context in ordered_contexts(study):
            memo_lines.append(f"{context.snapshot_bundle.snapshot_id}\n{fill(context.memo.headline, 38)}")
        left.text(0.0, 1.0, "Snapshot Memo Headlines\n\n" + "\n\n".join(memo_lines), ha="left", va="top", fontsize=9.4, color=PALETTE.text, linespacing=1.5)

        source_lines = [
            f"Figure book: {figure_book_path or 'not generated'}",
            f"Summary markdown: {study.export['summary_markdown_path']}",
            f"Failure appendix: {study.export['failure_appendix_markdown_path']}",
            "",
            "Source artifacts:",
        ]
        for source in study.source_artifacts:
            source_lines.append(
                f"- {source.source_type} rows {source.selected_row_count}/{source.raw_row_count} hash {source.source_sha256[:12]}"
            )
        right.text(0.0, 1.0, "\n".join(source_lines), ha="left", va="top", fontsize=9.6, color=PALETTE.text, linespacing=1.6)
        return figure

    def _failure_text_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Failure-Centric Study Outcome", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.10, 0.42, 0.80])
        left.axis("off")
        right = figure.add_axes([0.52, 0.10, 0.42, 0.80])
        right.axis("off")
        left.text(
            0.0,
            1.0,
            "Study Summary\n\n"
            + "\n".join(
                [
                    f"matched_pair_count: {len(study.matched_pairs)}",
                    f"pass_flag: {study.flagship.pass_flag}",
                    f"hard_fail_count: {study.flagship.summary_metrics['hard_fail_count']:.0f}",
                    "",
                    fill("No figure book was generated because the study did not produce any matched-date pair under the registered same-menu / flat-rank filter.", 42),
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.7,
        )
        failure_lines = []
        for failure in study.flagship.failure_artifacts:
            state = "TRIGGERED" if failure.triggered else "CLEARED"
            failure_lines.append(f"{failure.rule_id}: {state}\n{fill(failure.message, 40)}")
        right.text(0.0, 1.0, "Rule Outcomes\n\n" + "\n\n".join(failure_lines), ha="left", va="top", fontsize=9.6, color=PALETTE.text, linespacing=1.55)
        return figure

    @staticmethod
    def _figure_png(figure_manifest: dict[str, object], key: str) -> str:
        for record in figure_manifest["figure_outputs"]:
            if record["key"] == key:
                return str(record["png_path"])
        raise KeyError(f"figure key '{key}' not found in manifest")

    @staticmethod
    def _project_root() -> Path:
        return Path(__file__).resolve().parents[3]
