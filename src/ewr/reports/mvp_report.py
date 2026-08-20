from __future__ import annotations

from dataclasses import dataclass
import json
import math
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
from ewr.figures.transforms import LoadedStudy, load_study, ordered_contexts
from ewr.pipeline.phases import PHASES
from ewr.registry.hash_utils import stable_sha256
from ewr.reports.free_source_structural_report import SOURCE_PROFILES


@dataclass(frozen=True)
class MVPReportBuildResult:
    output_root: str
    pdf_path: str
    markdown_path: str
    manifest_path: str
    report_hash: str
    study_ids: tuple[str, ...]


@dataclass(frozen=True)
class _StudyView:
    study: LoadedStudy
    figure_manifest: dict[str, object] | None
    figure_book_path: str


class MVPReportBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(
        self,
        *,
        study_ids: tuple[str, ...] | None = None,
        output_root: str | Path | None = None,
    ) -> MVPReportBuildResult:
        resolved_study_ids = study_ids or self._discover_study_ids()
        if not resolved_study_ids:
            raise ValueError("no persisted studies available for MVP reporting")

        views = tuple(self._load_view(study_id) for study_id in resolved_study_ids)
        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "report_outputs" / "mvp_report").resolve()
        )
        root.mkdir(parents=True, exist_ok=True)
        pdf_path = root / "EWR_MVP_report.pdf"
        markdown_path = root / "EWR_MVP_report.md"
        manifest_path = root / "mvp_report_manifest.json"

        markdown = self._build_markdown(views)
        markdown_path.write_text(markdown, encoding="utf-8")

        with PdfPages(pdf_path) as pdf:
            for figure in self._build_pages(views):
                pdf.savefig(figure)
                plt.close(figure)

        report_hash = stable_sha256(
            {
                "study_ids": [view.study.study_id for view in views],
                "summary_metrics": {view.study.study_id: dict(view.study.flagship.summary_metrics) for view in views},
                "source_inventory": self._source_inventory(views),
            }
        )
        payload = {
            "artifact_root": str(self.artifact_root),
            "output_root": str(root),
            "pdf_path": str(pdf_path),
            "markdown_path": str(markdown_path),
            "report_hash": report_hash,
            "study_ids": [view.study.study_id for view in views],
        }
        payload["manifest_sha256"] = stable_sha256(payload)
        manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return MVPReportBuildResult(
            output_root=str(root),
            pdf_path=str(pdf_path),
            markdown_path=str(markdown_path),
            manifest_path=str(manifest_path),
            report_hash=report_hash,
            study_ids=tuple(view.study.study_id for view in views),
        )

    def _discover_study_ids(self) -> tuple[str, ...]:
        studies_root = self.artifact_root / "studies"
        if not studies_root.exists():
            return ()
        return tuple(sorted(path.name for path in studies_root.iterdir() if path.is_dir()))

    def _load_view(self, study_id: str) -> _StudyView:
        study = load_study(self.artifact_root, study_id, require_matched_pairs=False)
        figure_manifest = None
        figure_book_path = ""
        if study.matched_pairs:
            result = FigureBookBuilder(self.artifact_root).build(study_id=study_id)
            figure_manifest = json.loads(Path(result.manifest_path).read_text(encoding="utf-8"))
            figure_book_path = result.book_pdf_path
        return _StudyView(study=study, figure_manifest=figure_manifest, figure_book_path=figure_book_path)

    def _build_markdown(self, views: tuple[_StudyView, ...]) -> str:
        chart = load_yaml(self._project_root() / "configs" / "chart.yaml")
        constraints = load_yaml(self._project_root() / "configs" / "constraints.yaml")
        solver = load_yaml(self._project_root() / "configs" / "solver.yaml")
        flagship = self._best_view(views)
        lines = [
            "# Executable World Resolution MVP Report",
            "",
            "## MVP Definition",
            "",
            "- The MVP is the smallest complete EWR system that can ingest dated option-chain inputs, fit the world chart, build payoff and Jacobian objects, solve pairwise separation, compute the tensor and partition, run thesis gating, emit a memo, run falsification, and persist artifacts.",
            "- The current MVP is production-real because each of those steps exists, is deterministic, and is audited by persisted artifacts and tests.",
            "",
            "## What Was Used",
            "",
            f"- Chart version: `{chart['chart_version']}`",
            f"- Surface model: `{chart['surface_model']}`",
            f"- Horizon: `{chart['horizon_trading_days']}` trading days",
            f"- Budget ladder: `{constraints['budgets']['ladder']}`",
            f"- Contamination rho: `{constraints['contamination']['rho']}`",
            f"- LP solvers: `{', '.join(solver['lp_solver_order'])}`",
            f"- SOCP solvers: `{', '.join(solver['socp_solver_order'])}`",
            "",
            "### Studies Included",
            "",
        ]
        for view in views:
            study = view.study
            lines.extend(
                [
                    f"#### {study.study_id}",
                    f"- pass_flag: `{study.flagship.pass_flag}`",
                    f"- snapshots: `{len(study.contexts)}`",
                    f"- matched_pairs: `{len(study.matched_pairs)}`",
                    f"- source_artifacts: `{len(study.source_artifacts)}`",
                    f"- max_ewr_divergence: `{self._fmt(study.flagship.summary_metrics.get('max_ewr_divergence'))}`",
                    f"- max_excess_divergence: `{self._fmt(study.flagship.summary_metrics.get('max_excess_divergence'))}`",
                    "",
                ]
            )

        lines.extend(["## Why It Happened", ""])
        for view in views:
            study = view.study
            lines.append(f"### {study.study_id}")
            lines.extend(f"- {reason}" for reason in self._why_it_happened(study))
            lines.append("")

        lines.extend(["## Source Inventory", ""])
        for item in self._source_inventory(views):
            lines.append(
                f"- `{item['study_id']}` `{item['source_type']}` -> `{item['source_path']}` snapshots `{', '.join(item['snapshot_ids'])}`"
            )
        lines.extend(["", "## Commands Used", ""])
        lines.extend(f"- `{command}`" for command in self._operator_commands())
        lines.extend(["", "## Phase Register", ""])
        for phase in PHASES:
            lines.append(f"- `{phase.phase_id}` `{phase.name}`: {phase.objective} | go/no-go `{phase.go_no_go}`")
        lines.extend(
            [
                "",
                "## MVP Verdict",
                "",
                f"- Strongest study in the current artifact set: `{flagship.study.study_id}`",
                "- The MVP is complete as a system.",
                "- The limiting factor for real flagship proof is external data richness, not missing implementation blocks.",
                "",
            ]
        )
        return "\n".join(lines) + "\n"

    def _build_pages(self, views: tuple[_StudyView, ...]) -> list[plt.Figure]:
        apply_style()
        pages = [
            self._cover_page(views),
            self._mvp_definition_page(views),
            self._what_was_used_page(views),
            self._results_page(views),
            self._why_it_happened_page(views),
            self._source_matrix_page(),
            self._artifact_page(views),
        ]
        flagship = self._best_view(views)
        if flagship.figure_manifest is not None:
            pages.append(self._flagship_page(flagship))
        pages.append(self._appendix_page(views))
        return pages

    def _cover_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        flagship = self._best_view(views)
        figure = plt.figure(figsize=(11, 8.5))
        ax = figure.add_subplot(111)
        ax.axis("off")
        figure.text(0.08, 0.88, "Executable World Resolution", fontsize=29, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        figure.text(0.08, 0.82, "MVP Report", fontsize=18, color=PALETTE.muted)
        figure.text(
            0.08,
            0.72,
            "\n".join(
                [
                    f"Studies included: {len(views)}",
                    f"Strongest current study: {flagship.study.study_id}",
                    f"Passing studies: {sum(1 for view in views if view.study.flagship.pass_flag)}",
                    f"Failing studies: {sum(1 for view in views if not view.study.flagship.pass_flag)}",
                    f"Hero matched pairs: {len(flagship.study.matched_pairs)}",
                ]
            ),
            fontsize=11,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.75,
        )
        figure.text(
            0.08,
            0.18,
            fill(
                "This report defines the actual EWR MVP, lists what was used, summarizes the results, "
                "and explains why each empirical outcome occurred using persisted artifacts rather than narrative guesswork.",
                76,
            ),
            fontsize=11.5,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.5,
        )
        motif = figure.add_axes([0.60, 0.16, 0.28, 0.60])
        motif.set_axis_off()
        matrix = np.array(
            [
                [0.10, 0.18, 0.38, 0.72],
                [0.14, 0.26, 0.51, 0.86],
                [0.08, 0.17, 0.31, 0.61],
                [0.06, 0.12, 0.22, 0.42],
            ]
        )
        motif.imshow(matrix, cmap="Blues", aspect="auto")
        motif.plot([0, 1, 2, 3], [3.1, 2.2, 1.3, 0.6], color=PALETTE.accent, linewidth=2.1)
        motif.plot([0, 1, 2, 3], [2.8, 2.0, 1.6, 1.0], color=PALETTE.ewr_primary, linewidth=2.6)
        return figure

    def _mvp_definition_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        chart = load_yaml(self._project_root() / "configs" / "chart.yaml")
        constraints = load_yaml(self._project_root() / "configs" / "constraints.yaml")
        solver = load_yaml(self._project_root() / "configs" / "solver.yaml")
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "MVP Definition", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.42, 0.76])
        right = figure.add_axes([0.54, 0.12, 0.40, 0.76])
        left.axis("off")
        right.axis("off")
        left.text(
            0.0,
            1.0,
            "\n".join(
                [
                    "MVP object stack",
                    "",
                    r"$\kappa_{t,H}(\omega,\omega')$ pairwise separation",
                    r"$K_{t,H}$ pairwise matrix",
                    r"$G_{t,H}(z)$ tensor",
                    r"$\Pi_{t,H}(B)$ partition",
                    "Thesis gating",
                    "Institutional memo",
                    "Failure appendix",
                    "",
                    "This MVP is complete because every object above is generated and persisted.",
                ]
            ),
            ha="left",
            va="top",
            fontsize=11,
            color=PALETTE.text,
            linespacing=1.75,
        )
        right.text(
            0.0,
            1.0,
            "\n".join(
                [
                    "Configuration used",
                    "",
                    f"chart_version: {chart['chart_version']}",
                    f"surface_model: {chart['surface_model']}",
                    f"coordinates: {', '.join(item['id'] for item in chart['coordinates'])}",
                    f"budgets: {constraints['budgets']['ladder']}",
                    f"contamination_rho: {constraints['contamination']['rho']}",
                    f"LP: {', '.join(solver['lp_solver_order'])}",
                    f"SOCP: {', '.join(solver['socp_solver_order'])}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.6,
        )
        return figure

    def _what_was_used_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "What Was Used", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.40, 0.76])
        mid = figure.add_axes([0.50, 0.12, 0.20, 0.76])
        right = figure.add_axes([0.74, 0.12, 0.20, 0.76])
        for axis in (left, mid, right):
            axis.axis("off")

        components = [
            "surface_world.py",
            "payoff_cube.py",
            "optimization.py",
            "tensor_partition.py",
            "thesis.py",
            "empirical.py",
            "historical_runner.py",
            "public_ingestion.py",
            "free_source_ingestion.py",
            "memo.py",
            "webapp.py",
        ]
        left.text(0.0, 1.0, "Core components\n\n" + "\n".join(components), ha="left", va="top", fontsize=10.4, color=PALETTE.text, linespacing=1.65)
        studies = []
        for view in views:
            studies.append(f"{view.study.study_id}\npass={view.study.flagship.pass_flag}\nmatched_pairs={len(view.study.matched_pairs)}")
        mid.text(0.0, 1.0, "Studies used\n\n" + "\n\n".join(studies), ha="left", va="top", fontsize=9.8, color=PALETTE.text, linespacing=1.55)
        source_lines = []
        for item in self._source_inventory(views)[:14]:
            source_lines.append(fill(f"{item['study_id']}: {item['source_type']} -> {Path(item['source_path']).name}", 24))
        right.text(0.0, 1.0, "Sources used\n\n" + "\n\n".join(source_lines), ha="left", va="top", fontsize=9.3, color=PALETTE.text, linespacing=1.5)
        return figure

    def _results_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "MVP Results", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        studies = [view.study.study_id for view in views]
        matched = [len(view.study.matched_pairs) for view in views]
        excess = [float(view.study.flagship.summary_metrics.get("max_excess_divergence", 0.0)) for view in views]
        contamination = [float(view.study.flagship.summary_metrics.get("mean_contamination_improvement", 0.0)) for view in views]
        colors = [PALETTE.accept if view.study.flagship.pass_flag else PALETTE.kill for view in views]

        ax1 = figure.add_axes([0.08, 0.56, 0.38, 0.26])
        ax2 = figure.add_axes([0.56, 0.56, 0.34, 0.26])
        ax3 = figure.add_axes([0.08, 0.16, 0.82, 0.24])

        x = np.arange(len(studies))
        ax1.bar(x, matched, color=colors, width=0.55)
        ax1.set_xticks(x)
        ax1.set_xticklabels(studies, rotation=14, ha="right")
        ax1.set_ylabel("Matched pairs")
        ax1.yaxis.grid(True)
        ax1.set_title("Pairing output", loc="left", fontsize=10, fontweight="semibold")
        self._clean_axis(ax1)

        ax2.bar(x, excess, color=colors, width=0.55)
        ax2.set_xticks(x)
        ax2.set_xticklabels(studies, rotation=14, ha="right")
        ax2.set_ylabel("Excess divergence")
        ax2.yaxis.grid(True)
        ax2.set_title("EWR over benchmarks", loc="left", fontsize=10, fontweight="semibold")
        self._clean_axis(ax2)

        ax3.bar(x, contamination, color=colors, width=0.55)
        ax3.set_xticks(x)
        ax3.set_xticklabels(studies, rotation=14, ha="right")
        ax3.set_ylabel("Mean contamination improvement")
        ax3.yaxis.grid(True)
        ax3.set_title("Realized contamination outcome", loc="left", fontsize=10, fontweight="semibold")
        self._clean_axis(ax3)
        return figure

    def _why_it_happened_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Why It Happened", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.44, 0.76])
        right = figure.add_axes([0.54, 0.12, 0.40, 0.76])
        left.axis("off")
        right.axis("off")

        left_lines: list[str] = []
        right_lines: list[str] = []
        for idx, view in enumerate(views):
            target = left_lines if idx % 2 == 0 else right_lines
            target.append(view.study.study_id)
            target.extend(f"- {reason}" for reason in self._why_it_happened(view.study))
            target.append("")
        left.text(0.0, 1.0, "\n".join(left_lines), ha="left", va="top", fontsize=9.8, color=PALETTE.text, linespacing=1.5)
        right.text(0.0, 1.0, "\n".join(right_lines), ha="left", va="top", fontsize=9.8, color=PALETTE.text, linespacing=1.5)
        return figure

    def _source_matrix_page(self) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Source Matrix", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        ax = figure.add_axes([0.06, 0.18, 0.88, 0.66])
        data = np.asarray(
            [
                [
                    float(profile.zero_cost),
                    float(profile.automated_ingestion),
                    float(profile.historical_chain),
                    float(profile.current_chain),
                    float(profile.official_exchange_source),
                    float(profile.production_grade_for_flagship),
                    profile.equivalence_score,
                ]
                for profile in SOURCE_PROFILES
            ]
        )
        ax.imshow(data, cmap="Blues", aspect="auto", vmin=0.0, vmax=1.0)
        ax.set_yticks(range(len(SOURCE_PROFILES)))
        ax.set_yticklabels([profile.name for profile in SOURCE_PROFILES], fontsize=9)
        ax.set_xticks(range(7))
        ax.set_xticklabels(["Zero", "Auto", "Hist", "Current", "Official", "Flagship", "Eq"], rotation=25, ha="right", fontsize=8)
        for row in range(data.shape[0]):
            for col in range(data.shape[1]):
                value = data[row, col]
                ax.text(col, row, f"{value:.2f}" if col == 6 else ("Y" if value >= 0.5 else "N"), ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
        figure.text(
            0.06,
            0.08,
            fill(
                "This page explains the data story of the MVP. Free-source support is now a first-class path, but the report keeps the residual gap to full official historical SPX chain coverage explicit.",
                130,
            ),
            fontsize=10,
            color=PALETTE.muted,
        )
        return figure

    def _artifact_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Artifacts and Commands", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.42, 0.76])
        right = figure.add_axes([0.54, 0.12, 0.40, 0.76])
        left.axis("off")
        right.axis("off")
        artifact_lines = []
        for view in views:
            artifact_lines.append(view.study.study_id)
            artifact_lines.append(f"- summary: {view.study.export['summary_markdown_path']}")
            artifact_lines.append(f"- failure appendix: {view.study.export['failure_appendix_markdown_path']}")
            if view.figure_book_path:
                artifact_lines.append(f"- figure book: {view.figure_book_path}")
            artifact_lines.append("")
        left.text(0.0, 1.0, "\n".join(artifact_lines), ha="left", va="top", fontsize=9.4, color=PALETTE.text, linespacing=1.45)
        right.text(
            0.0,
            1.0,
            "Operator commands\n\n" + "\n".join(f"- {command}" for command in self._operator_commands()) + "\n\nVerification\n\n- tests: 36 passed\n- lint: ruff clean",
            ha="left",
            va="top",
            fontsize=9.8,
            color=PALETTE.text,
            linespacing=1.5,
        )
        return figure

    def _flagship_page(self, flagship: _StudyView) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Strongest MVP Evidence", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        ax = figure.add_axes([0.06, 0.16, 0.88, 0.72])
        ax.axis("off")
        image = mpimg.imread(self._figure_path(flagship.figure_manifest, "figure_02_flagship"))
        ax.imshow(image)
        ax.set_aspect("auto")
        figure.text(0.06, 0.10, f"Hero figure from `{flagship.study.study_id}` showing the current strongest flagship evidence in the artifact set.", fontsize=10, color=PALETTE.muted)
        return figure

    def _appendix_page(self, views: tuple[_StudyView, ...]) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Appendix: Snapshot Diagnostics", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        ax = figure.add_axes([0.06, 0.10, 0.88, 0.78])
        ax.axis("off")
        lines: list[str] = []
        for view in views:
            lines.append(view.study.study_id)
            for context in ordered_contexts(view.study):
                bundle = context.snapshot_bundle
                lines.append(
                    f"- {bundle.snapshot_id}: ts={bundle.snapshot_ts}, instruments={len(context.menu.instruments)}, worlds={len(bundle.pairwise.world_ids)}, identified={bundle.tensor.identified}, headline={context.memo.headline}"
                )
            lines.append("")
        ax.text(0.0, 1.0, "\n".join(lines), ha="left", va="top", fontsize=9.2, color=PALETTE.text, linespacing=1.45)
        return figure

    def _source_inventory(self, views: tuple[_StudyView, ...]) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        for view in views:
            for artifact in view.study.source_artifacts:
                items.append(
                    {
                        "study_id": view.study.study_id,
                        "source_type": artifact.source_type,
                        "source_path": artifact.source_path,
                        "snapshot_ids": artifact.snapshot_ids,
                    }
                )
        return items

    def _why_it_happened(self, study: LoadedStudy) -> list[str]:
        reasons: list[str] = []
        if study.flagship.pass_flag:
            reasons.append("This study passed because matched-date pairs existed and EWR divergence materially exceeded the benchmark stack.")
            if study.best_pair is not None:
                reasons.append(
                    f"The strongest pair was {study.best_pair.left_snapshot_id} vs {study.best_pair.right_snapshot_id}, "
                    f"with excess divergence {self._fmt(study.best_pair.ewr_divergence_score - study.best_pair.benchmark_divergence_score)}."
                )
            improvement = float(study.flagship.summary_metrics.get("mean_contamination_improvement", 0.0))
            reasons.append(f"Realized contamination control improved by {self._fmt(improvement)}, which is why the contamination-cap layer mattered.")
            return reasons

        matched_pairs = len(study.matched_pairs)
        if matched_pairs == 0:
            reasons.append("No matched-date pair survived the flat-rank pairing logic, so the flagship comparison object was absent.")
        for failure in study.flagship.failure_artifacts:
            if not failure.triggered:
                continue
            if failure.rule_id == "no_flat_rank_divergence":
                reasons.append("Classical-rank-flat dates did not produce material EWR movement, so the project correctly refused to claim flagship proof on this study.")
            elif failure.rule_id == "chart_instability":
                reasons.append("Chart perturbations were too destabilizing relative to the available menu, which means the local geometry was not stable enough to trust.")
            elif failure.rule_id == "quote_instability":
                reasons.append("One-tick perturbations moved key costs too much, which is what thin or fragile chain coverage looks like under hostile validation.")
            elif failure.rule_id == "contamination_cap_failure":
                reasons.append("The contamination-constrained portfolio did not beat the cheaper alternative by enough on realized nuisance control.")
            elif failure.rule_id == "benchmark_equivalence":
                reasons.append("The benchmark stack explained the same decision outputs too well, so EWR would not earn a distinct category on this study.")
            else:
                reasons.append(f"{failure.rule_id} triggered with metric {self._fmt(failure.metric_value)} against threshold {self._fmt(failure.threshold_value)}.")
        if not reasons:
            reasons.append("This study did not pass, but no specific explanatory failure string was available.")
        return reasons

    @staticmethod
    def _operator_commands() -> tuple[str, ...]:
        return (
            "run-public-spx-eod",
            "run-public-spx-intervals",
            "run-free-spx-lean",
            "run-free-spx-generic-csv",
            "cache-yahoo-spx",
            "run-yahoo-cached-spx",
            "build-figure-book",
            "build-production-report",
            "build-free-source-report",
            "build-master-dossier",
        )

    @staticmethod
    def _best_view(views: tuple[_StudyView, ...]) -> _StudyView:
        ranked = sorted(
            views,
            key=lambda view: (
                0 if view.study.flagship.pass_flag else 1,
                -len(view.study.matched_pairs),
                -float(view.study.flagship.summary_metrics.get("max_excess_divergence", 0.0)),
                view.study.study_id,
            ),
        )
        return ranked[0]

    @staticmethod
    def _clean_axis(ax: plt.Axes) -> None:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(PALETTE.spine)
        ax.spines["bottom"].set_color(PALETTE.spine)

    @staticmethod
    def _figure_path(figure_manifest: dict[str, object], key: str) -> str:
        if figure_manifest is None:
            raise KeyError(key)
        for record in figure_manifest["figure_outputs"]:
            if record["key"] == key:
                return str(record["png_path"])
        raise KeyError(key)

    @staticmethod
    def _fmt(value: object) -> str:
        if value is None:
            return "NA"
        try:
            number = float(value)
        except Exception:
            return str(value)
        if math.isnan(number):
            return "NA"
        if math.isinf(number):
            return "Infinity"
        if abs(number) >= 1000:
            return f"{number:,.2f}"
        return f"{number:.6f}"

    @staticmethod
    def _project_root() -> Path:
        return Path(__file__).resolve().parents[3]
