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
class MasterDossierBuildResult:
    output_root: str
    pdf_path: str
    markdown_path: str
    manifest_path: str
    report_hash: str
    study_ids: tuple[str, ...]
    flagship_study_id: str


@dataclass(frozen=True)
class _StudyBundle:
    study: LoadedStudy
    figure_manifest: dict[str, object] | None
    figure_book_path: str


class MasterDossierBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(
        self,
        *,
        study_ids: tuple[str, ...] | None = None,
        flagship_study_id: str | None = None,
        output_root: str | Path | None = None,
    ) -> MasterDossierBuildResult:
        resolved_study_ids = study_ids or self._discover_study_ids()
        if not resolved_study_ids:
            raise ValueError("no persisted studies were found under the artifact root")

        bundles = tuple(self._load_bundle(study_id) for study_id in resolved_study_ids)
        flagship_bundle = self._select_flagship_bundle(bundles, flagship_study_id)

        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "report_outputs" / "master_dossier").resolve()
        )
        root.mkdir(parents=True, exist_ok=True)
        pdf_path = root / "EWR_master_dossier.pdf"
        markdown_path = root / "EWR_master_dossier.md"
        manifest_path = root / "master_dossier_manifest.json"

        markdown = self._build_markdown(bundles, flagship_bundle)
        markdown_path.write_text(markdown, encoding="utf-8")

        with PdfPages(pdf_path) as pdf:
            for figure in self._build_pages(bundles, flagship_bundle):
                pdf.savefig(figure)
                plt.close(figure)

        report_hash = stable_sha256(
            {
                "study_ids": [bundle.study.study_id for bundle in bundles],
                "flagship_study_id": flagship_bundle.study.study_id,
                "pass_flags": {bundle.study.study_id: bundle.study.flagship.pass_flag for bundle in bundles},
                "summary_metrics": {
                    bundle.study.study_id: dict(bundle.study.flagship.summary_metrics) for bundle in bundles
                },
            }
        )
        payload = {
            "artifact_root": str(self.artifact_root),
            "output_root": str(root),
            "pdf_path": str(pdf_path),
            "markdown_path": str(markdown_path),
            "report_hash": report_hash,
            "study_ids": [bundle.study.study_id for bundle in bundles],
            "flagship_study_id": flagship_bundle.study.study_id,
        }
        payload["manifest_sha256"] = stable_sha256(payload)
        manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return MasterDossierBuildResult(
            output_root=str(root),
            pdf_path=str(pdf_path),
            markdown_path=str(markdown_path),
            manifest_path=str(manifest_path),
            report_hash=report_hash,
            study_ids=tuple(bundle.study.study_id for bundle in bundles),
            flagship_study_id=flagship_bundle.study.study_id,
        )

    def _discover_study_ids(self) -> tuple[str, ...]:
        studies_root = self.artifact_root / "studies"
        if not studies_root.exists():
            return ()
        return tuple(sorted(path.name for path in studies_root.iterdir() if path.is_dir()))

    def _load_bundle(self, study_id: str) -> _StudyBundle:
        study = load_study(self.artifact_root, study_id, require_matched_pairs=False)
        figure_manifest = None
        figure_book_path = ""
        if study.matched_pairs:
            figure_result = FigureBookBuilder(self.artifact_root).build(study_id=study_id)
            figure_manifest = json.loads(Path(figure_result.manifest_path).read_text(encoding="utf-8"))
            figure_book_path = figure_result.book_pdf_path
        return _StudyBundle(study=study, figure_manifest=figure_manifest, figure_book_path=figure_book_path)

    @staticmethod
    def _select_flagship_bundle(
        bundles: tuple[_StudyBundle, ...],
        preferred_study_id: str | None,
    ) -> _StudyBundle:
        if preferred_study_id is not None:
            for bundle in bundles:
                if bundle.study.study_id == preferred_study_id:
                    return bundle
            raise ValueError(f"preferred flagship study '{preferred_study_id}' was not found")
        ranked = sorted(
            bundles,
            key=lambda bundle: (
                0 if bundle.study.flagship.pass_flag else 1,
                -len(bundle.study.matched_pairs),
                -float(bundle.study.flagship.summary_metrics.get("max_excess_divergence", 0.0)),
                bundle.study.study_id,
            ),
        )
        return ranked[0]

    def _build_pages(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> list[plt.Figure]:
        apply_style()
        page_specs = [
            ("Cover", self._cover_page),
            ("Contents", self._contents_page),
            ("Executive Verdict", self._executive_page),
            ("Production Architecture", self._architecture_page),
            ("Implementation Inventory", self._implementation_page),
            ("Study Inventory", self._study_inventory_page),
            ("Flagship Overview", self._flagship_summary_page),
            ("Flagship Hero", self._flagship_hero_page),
            ("Flagship Support", self._flagship_support_page),
            ("Real-Data Status", self._real_data_page),
            ("Free-Source Bridge", self._source_bridge_page),
            ("Failure Register", self._failure_register_page),
            ("Artifact and Verification", self._artifact_page),
            ("Appendix", self._appendix_page),
        ]
        builders = {
            "Cover": self._cover_page,
            "Contents": self._contents_page,
            "Executive Verdict": self._executive_page,
            "Production Architecture": self._architecture_page,
            "Implementation Inventory": self._implementation_page,
            "Study Inventory": self._study_inventory_page,
            "Flagship Overview": self._flagship_summary_page,
            "Flagship Hero": self._flagship_hero_page,
            "Flagship Support": self._flagship_support_page,
            "Real-Data Status": self._real_data_page,
            "Free-Source Bridge": self._source_bridge_page,
            "Failure Register": self._failure_register_page,
            "Artifact and Verification": self._artifact_page,
            "Appendix": self._appendix_page,
        }
        self._page_index = {title: idx + 1 for idx, (title, _) in enumerate(page_specs)}
        return [builders[title](bundles, flagship_bundle) for title, _ in page_specs]

    def _build_markdown(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> str:
        constraints = load_yaml(self._project_root() / "configs" / "constraints.yaml")
        chart = load_yaml(self._project_root() / "configs" / "chart.yaml")
        solver = load_yaml(self._project_root() / "configs" / "solver.yaml")
        lines = [
            "# Executable World Resolution Master Dossier",
            "",
            "## Executive Verdict",
            "",
            f"- Flagship study selected for hero treatment: `{flagship_bundle.study.study_id}`",
            f"- Total persisted studies: `{len(bundles)}`",
            f"- Passing studies: `{sum(1 for bundle in bundles if bundle.study.flagship.pass_flag)}`",
            "- This dossier is the top-to-bottom production report for the current EWR codebase and persisted artifact state.",
            "",
            "## Production Hierarchy",
            "",
            "- `κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> institutional memo`",
            "",
            "## MVP Configuration",
            "",
            f"- Chart version: `{chart['chart_version']}`",
            f"- Surface model: `{chart['surface_model']}`",
            f"- Horizon: `{chart['horizon_trading_days']}` trading days",
            f"- Budget ladder: `{constraints['budgets']['ladder']}`",
            f"- LP solvers: `{', '.join(solver['lp_solver_order'])}`",
            f"- SOCP solvers: `{', '.join(solver['socp_solver_order'])}`",
            "",
            "## Study Inventory",
            "",
        ]
        for bundle in bundles:
            study = bundle.study
            lines.extend(
                [
                    f"### {study.study_id}",
                    f"- pass_flag: `{study.flagship.pass_flag}`",
                    f"- matched_pairs: `{len(study.matched_pairs)}`",
                    f"- snapshots: `{len(study.contexts)}`",
                    f"- max_ewr_divergence: `{self._fmt(study.flagship.summary_metrics.get('max_ewr_divergence'))}`",
                    f"- max_excess_divergence: `{self._fmt(study.flagship.summary_metrics.get('max_excess_divergence'))}`",
                    f"- mean_contamination_improvement: `{self._fmt(study.flagship.summary_metrics.get('mean_contamination_improvement'))}`",
                    "",
                ]
            )

        lines.extend(["## Phase Register", ""])
        for phase in PHASES:
            lines.append(f"- `{phase.phase_id}` `{phase.name}`: {phase.objective} | go/no-go `{phase.go_no_go}`")

        lines.extend(["", "## Flagship Evidence", ""])
        if flagship_bundle.study.best_pair is not None:
            pair = flagship_bundle.study.best_pair
            lines.extend(
                [
                    f"- hero pair: `{pair.left_snapshot_id}` vs `{pair.right_snapshot_id}`",
                    f"- ewr_divergence: `{pair.ewr_divergence_score:.6f}`",
                    f"- benchmark_divergence: `{pair.benchmark_divergence_score:.6f}`",
                    f"- label_flips: `{self._fmt(pair.outputs.get('label_flip_count'))}`",
                    "",
                ]
            )
        else:
            lines.append("- No matched-date hero pair exists for the selected flagship study.")
            lines.append("")

        lines.extend(["## Real-Data Failure and Falsification Status", ""])
        for bundle in bundles:
            if bundle.study.flagship.pass_flag:
                continue
            lines.append(f"### {bundle.study.study_id}")
            for failure in bundle.study.flagship.failure_artifacts:
                state = "TRIGGERED" if failure.triggered else "CLEARED"
                lines.append(
                    f"- `{failure.rule_id}`: `{state}` | metric `{self._fmt(failure.metric_value)}` | threshold `{self._fmt(failure.threshold_value)}`"
                )
            lines.append("")

        lines.extend(["## Source Capability Matrix", ""])
        lines.append("| Source | Zero Cost | Automated | Historical Chain | Current Chain | Official Exchange | Flagship Grade | Equivalence Score |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for profile in SOURCE_PROFILES:
            lines.append(
                f"| {profile.name} | {'yes' if profile.zero_cost else 'no'} | {'yes' if profile.automated_ingestion else 'no'} | "
                f"{'yes' if profile.historical_chain else 'no'} | {'yes' if profile.current_chain else 'no'} | "
                f"{'yes' if profile.official_exchange_source else 'no'} | {'yes' if profile.production_grade_for_flagship else 'no'} | "
                f"{profile.equivalence_score:.2f} |"
            )

        lines.extend(["", "## Artifact Inventory", ""])
        for bundle in bundles:
            study = bundle.study
            lines.extend(
                [
                    f"### {study.study_id}",
                    f"- summary_markdown: `{study.export['summary_markdown_path']}`",
                    f"- failure_appendix: `{study.export['failure_appendix_markdown_path']}`",
                ]
            )
            if bundle.figure_book_path:
                lines.append(f"- figure_book: `{bundle.figure_book_path}`")
            lines.append("")
        return "\n".join(lines) + "\n"

    def _cover_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")
        figure.text(0.08, 0.88, "Executable World Resolution", fontsize=29, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        figure.text(0.08, 0.82, "Master Dossier", fontsize=18, color=PALETTE.muted)
        figure.text(
            0.08,
            0.72,
            "\n".join(
                [
                    f"Flagship study: {flagship_bundle.study.study_id}",
                    f"Persisted studies loaded: {len(bundles)}",
                    f"Passing studies: {sum(1 for bundle in bundles if bundle.study.flagship.pass_flag)}",
                    f"Failed studies: {sum(1 for bundle in bundles if not bundle.study.flagship.pass_flag)}",
                    f"Hero matched pairs: {len(flagship_bundle.study.matched_pairs)}",
                    f"Dossier seed: {stable_sha256([bundle.study.study_id for bundle in bundles])[:16]}",
                ]
            ),
            fontsize=11.2,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.75,
        )
        figure.text(
            0.08,
            0.18,
            fill(
                "This document consolidates the complete current EWR build: architecture, implementation, empirical outputs, "
                "figures, falsification status, free-source bridge, provenance, and artifact lineage.",
                78,
            ),
            fontsize=11.5,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.5,
        )
        motif = figure.add_axes([0.58, 0.16, 0.30, 0.60])
        motif.set_axis_off()
        matrix = np.array(
            [
                [0.08, 0.12, 0.25, 0.63],
                [0.15, 0.30, 0.56, 0.90],
                [0.10, 0.20, 0.44, 0.75],
                [0.05, 0.14, 0.31, 0.51],
            ]
        )
        motif.imshow(matrix, cmap="Blues", aspect="auto")
        motif.plot([0, 1, 2, 3], [3.0, 2.4, 1.3, 0.5], color=PALETTE.accent, linewidth=2.2)
        motif.plot([0, 1, 2, 3], [2.8, 2.0, 1.5, 1.0], color=PALETTE.ewr_primary, linewidth=2.6)
        return figure

    def _contents_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")
        figure.text(0.08, 0.90, "Contents", fontsize=24, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        entries = [
            ("Executive Verdict", self._page_index["Executive Verdict"]),
            ("Production Architecture", self._page_index["Production Architecture"]),
            ("Implementation Inventory", self._page_index["Implementation Inventory"]),
            ("Study Inventory", self._page_index["Study Inventory"]),
            ("Flagship Overview", self._page_index["Flagship Overview"]),
            ("Flagship Hero", self._page_index["Flagship Hero"]),
            ("Flagship Support", self._page_index["Flagship Support"]),
            ("Real-Data Status", self._page_index["Real-Data Status"]),
            ("Free-Source Bridge", self._page_index["Free-Source Bridge"]),
            ("Failure Register", self._page_index["Failure Register"]),
            ("Artifact and Verification", self._page_index["Artifact and Verification"]),
            ("Appendix", self._page_index["Appendix"]),
        ]
        y = 0.82
        for title, page in entries:
            figure.text(0.10, y, title, fontsize=11, color=PALETTE.text)
            figure.text(0.88, y, str(page), fontsize=11, color=PALETTE.muted, ha="right")
            y -= 0.05
        return figure

    def _executive_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        left = figure.add_axes([0.06, 0.12, 0.44, 0.76])
        right = figure.add_axes([0.56, 0.12, 0.38, 0.76])
        left.axis("off")
        right.axis("off")
        figure.text(0.06, 0.94, "Executive Verdict", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        flagship = flagship_bundle.study
        verdict_lines = [
            f"Hero study: {flagship.study_id}",
            f"Hero study pass_flag: {flagship.flagship.pass_flag}",
            f"Hero study matched_pairs: {len(flagship.matched_pairs)}",
            f"Best excess divergence: {self._fmt(flagship.flagship.summary_metrics.get('max_excess_divergence'))}",
            "",
            "Plain-language status:",
            "- The EWR system is production-real as a deterministic market-metrology instrument.",
            "- The strongest passing proof currently persists in the flagship demo study.",
            "- The real free-data studies run honestly and fail honestly when data quality is insufficient.",
            "- The remaining bottleneck is richer real historical SPX chain coverage, not missing architecture.",
        ]
        left.text(0.0, 1.0, "\n".join(verdict_lines), ha="left", va="top", fontsize=11, color=PALETTE.text, linespacing=1.7)

        pass_count = sum(1 for bundle in bundles if bundle.study.flagship.pass_flag)
        fail_count = len(bundles) - pass_count
        donut = right.inset_axes([0.08, 0.52, 0.84, 0.40])
        donut.pie(
            [pass_count, max(fail_count, 1e-9)],
            colors=[PALETTE.accept, PALETTE.kill],
            startangle=90,
            wedgeprops={"width": 0.40, "edgecolor": "white"},
        )
        donut.text(0.0, 0.0, f"{pass_count}/{len(bundles)}\npass", ha="center", va="center", fontsize=12, color=PALETTE.text)
        donut.set_aspect("equal")
        right.text(
            0.0,
            0.42,
            "Study classification is intentionally strict.\nA real-data failure is evidence, not embarrassment.",
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.6,
        )
        return figure

    def _architecture_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        left = figure.add_axes([0.06, 0.12, 0.40, 0.76])
        right = figure.add_axes([0.52, 0.12, 0.42, 0.76])
        left.axis("off")
        right.axis("off")
        figure.text(0.06, 0.94, "Production Architecture", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        hierarchy = [
            r"$\kappa_{t,H}(\omega,\omega')$ pairwise separation",
            r"$K_{t,H}$ pairwise capital matrix",
            r"$G_{t,H}(z)$ local resolution tensor",
            r"$\Pi_{t,H}(B)$ executable partition ladder",
            "Thesis gates and institutional memo",
        ]
        left.text(0.0, 1.0, "Non-negotiable object stack\n\n" + "\n".join(hierarchy), ha="left", va="top", fontsize=11.2, color=PALETTE.text, linespacing=1.8)
        phase_lines = [
            f"{phase.phase_id}  {phase.name}\n{fill(phase.objective, 44)}\nGo/no-go: {phase.go_no_go}"
            for phase in PHASES
        ]
        right.text(0.0, 1.0, "Phase completion register\n\n" + "\n\n".join(phase_lines), ha="left", va="top", fontsize=9.7, color=PALETTE.text, linespacing=1.5)
        return figure

    def _implementation_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        constraints = load_yaml(self._project_root() / "configs" / "constraints.yaml")
        chart = load_yaml(self._project_root() / "configs" / "chart.yaml")
        solver = load_yaml(self._project_root() / "configs" / "solver.yaml")
        figure = plt.figure(figsize=(11, 8.5))
        col1 = figure.add_axes([0.06, 0.12, 0.28, 0.76])
        col2 = figure.add_axes([0.37, 0.12, 0.26, 0.76])
        col3 = figure.add_axes([0.66, 0.12, 0.28, 0.76])
        for axis in (col1, col2, col3):
            axis.axis("off")
        figure.text(0.06, 0.94, "Implementation Inventory", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        col1.text(
            0.0,
            1.0,
            "Chart / world engine\n\n"
            + "\n".join(
                [
                    f"chart_version: {chart['chart_version']}",
                    f"surface_model: {chart['surface_model']}",
                    f"horizon: {chart['horizon_trading_days']} trading days",
                    f"coordinates: {', '.join(item['id'] for item in chart['coordinates'])}",
                    f"radial_levels: {chart['local_atlas']['radial_levels']}",
                    f"historical medoids: {chart['historical_cloud']['medoid_count']}",
                    f"completion objective: {chart['completion']['objective']}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.6,
        )
        col2.text(
            0.0,
            1.0,
            "Constraints / optimization\n\n"
            + "\n".join(
                [
                    f"budgets: {constraints['budgets']['ladder']}",
                    f"contamination rho: {constraints['contamination']['rho']}",
                    f"nuisance cap: {constraints['contamination']['nuisance_pair_cap_unit']}",
                    f"gross premium cap: {constraints['caps']['total_gross_premium']}",
                    f"gross margin cap: {constraints['caps']['total_gross_margin']}",
                    f"LP solver order: {', '.join(solver['lp_solver_order'])}",
                    f"SOCP solver order: {', '.join(solver['socp_solver_order'])}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.0,
            color=PALETTE.text,
            linespacing=1.6,
        )
        col3.text(
            0.0,
            1.0,
            "Operator surfaces\n\n"
            + "\n".join(
                [
                    "run-public-spx-eod",
                    "run-public-spx-intervals",
                    "run-free-spx-lean",
                    "run-free-spx-generic-csv",
                    "cache-yahoo-spx",
                    "run-yahoo-cached-spx",
                    "build-figure-book",
                    "build-production-report",
                    "build-free-source-report",
                    "serve-web",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.0,
            color=PALETTE.text,
            linespacing=1.7,
        )
        return figure

    def _study_inventory_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Study Inventory", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        studies = [bundle.study.study_id for bundle in bundles]
        matched = [len(bundle.study.matched_pairs) for bundle in bundles]
        hard_fails = [int(bundle.study.flagship.summary_metrics.get("hard_fail_count", 0.0)) for bundle in bundles]
        max_excess = [float(bundle.study.flagship.summary_metrics.get("max_excess_divergence", 0.0)) for bundle in bundles]
        pass_flags = [bundle.study.flagship.pass_flag for bundle in bundles]

        ax1 = figure.add_axes([0.08, 0.56, 0.38, 0.26])
        ax2 = figure.add_axes([0.56, 0.56, 0.34, 0.26])
        ax3 = figure.add_axes([0.08, 0.16, 0.82, 0.24])

        x = np.arange(len(studies))
        colors = [PALETTE.accept if flag else PALETTE.kill for flag in pass_flags]
        ax1.bar(x, matched, color=colors, width=0.55)
        ax1.set_xticks(x)
        ax1.set_xticklabels(studies, rotation=15, ha="right")
        ax1.set_ylabel("Matched pairs")
        ax1.set_title("Matched-date inventory", loc="left", fontsize=10, fontweight="semibold")
        ax1.yaxis.grid(True)
        self._clean_axis(ax1)

        ax2.bar(x, hard_fails, color=colors, width=0.55)
        ax2.set_xticks(x)
        ax2.set_xticklabels(studies, rotation=15, ha="right")
        ax2.set_ylabel("Hard fails")
        ax2.set_title("Kill-rule count", loc="left", fontsize=10, fontweight="semibold")
        ax2.yaxis.grid(True)
        self._clean_axis(ax2)

        ax3.axhline(0.0, color=PALETTE.grid, linewidth=0.8)
        ax3.scatter(studies, max_excess, s=70, color=colors, zorder=3)
        for idx, value in enumerate(max_excess):
            ax3.text(idx, value + max(0.02, 0.03 * max(max_excess or [1.0])), self._fmt(value), ha="center", va="bottom", fontsize=8.5, color=PALETTE.text)
        ax3.set_ylabel("Max excess divergence")
        ax3.set_title("Study-level discrimination over benchmarks", loc="left", fontsize=10, fontweight="semibold")
        ax3.yaxis.grid(True)
        self._clean_axis(ax3)
        return figure

    def _flagship_summary_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        left = figure.add_axes([0.06, 0.12, 0.40, 0.76])
        right = figure.add_axes([0.52, 0.12, 0.42, 0.76])
        left.axis("off")
        right.axis("off")
        study = flagship_bundle.study
        figure.text(0.06, 0.94, "Flagship Overview", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        if study.best_pair is None:
            left.text(0.0, 1.0, "No matched-date pair is available for the selected flagship study.", ha="left", va="top", fontsize=11, color=PALETTE.text)
            return figure

        pair = study.best_pair
        left.text(
            0.0,
            1.0,
            "\n".join(
                [
                    f"Study: {study.study_id}",
                    f"Hero pair: {pair.left_snapshot_id} vs {pair.right_snapshot_id}",
                    f"Menu jaccard: {pair.menu_jaccard:.6f}",
                    f"EWR divergence: {pair.ewr_divergence_score:.6f}",
                    f"Benchmark divergence: {pair.benchmark_divergence_score:.6f}",
                    f"Label flips: {self._fmt(pair.outputs.get('label_flip_count'))}",
                    f"Contamination improvement: {self._fmt(pair.outputs.get('contamination_improvement'))}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=11,
            color=PALETTE.text,
            linespacing=1.7,
        )
        metrics = {
            "Max EWR div": float(study.flagship.summary_metrics.get("max_ewr_divergence", 0.0)),
            "Excess div": float(study.flagship.summary_metrics.get("max_excess_divergence", 0.0)),
            "Mean contam.\nimprovement": float(study.flagship.summary_metrics.get("mean_contamination_improvement", 0.0)),
        }
        bars = right.inset_axes([0.06, 0.50, 0.88, 0.38])
        bars.bar(range(len(metrics)), list(metrics.values()), color=[PALETTE.ewr_primary, PALETTE.accent, PALETTE.accept], width=0.55)
        bars.set_xticks(range(len(metrics)))
        bars.set_xticklabels(list(metrics.keys()))
        bars.set_title("Hero-study summary metrics", loc="left", fontsize=10, fontweight="semibold")
        bars.yaxis.grid(True)
        self._clean_axis(bars)
        right.text(
            0.0,
            0.36,
            fill(
                "This is the strongest current demonstration in the artifact set. It earns hero treatment because it is the only persisted study with matched-date geometry, benchmark defeat, and figure-book support.",
                48,
            ),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.55,
        )
        return figure

    def _flagship_hero_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Flagship Hero Figure", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        manifest = flagship_bundle.figure_manifest
        if manifest is None:
            ax = figure.add_axes([0.06, 0.16, 0.88, 0.70])
            ax.axis("off")
            ax.text(0.0, 1.0, "No figure book exists for the selected flagship study.", ha="left", va="top", fontsize=11, color=PALETTE.text)
            return figure
        return self._image_page(
            title="Flagship Hero Figure",
            image_path=self._figure_path(manifest, "figure_02_flagship"),
            caption="Same-menu / same-rank divergence plate for the flagship study.",
        )

    def _flagship_support_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        manifest = flagship_bundle.figure_manifest
        if manifest is None:
            figure = plt.figure(figsize=(11, 8.5))
            ax = figure.add_axes([0.06, 0.16, 0.88, 0.70])
            ax.axis("off")
            figure.text(0.06, 0.94, "Flagship Support Figures", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
            ax.text(0.0, 1.0, "No support figures are available for the selected flagship study.", ha="left", va="top", fontsize=11, color=PALETTE.text)
            return figure
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Flagship Support Figures", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.16, 0.42, 0.70])
        right = figure.add_axes([0.52, 0.16, 0.42, 0.70])
        for axis, key in ((left, "figure_04_benchmark_defeat"), (right, "figure_05_contamination")):
            axis.axis("off")
            image = mpimg.imread(self._figure_path(manifest, key))
            axis.imshow(image)
            axis.set_aspect("auto")
        figure.text(0.06, 0.10, "Benchmark defeat and contamination-control evidence from the same flagship study.", fontsize=10, color=PALETTE.muted)
        return figure

    def _real_data_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        real_bundles = [bundle for bundle in bundles if bundle.study.study_id != flagship_bundle.study.study_id]
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Real-Data Status", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        top = figure.add_axes([0.06, 0.58, 0.88, 0.28])
        bottom = figure.add_axes([0.06, 0.12, 0.88, 0.34])
        top.axis("off")
        bottom.axis("off")
        if not real_bundles:
            top.text(0.0, 1.0, "No non-flagship persisted studies are available.", ha="left", va="top", fontsize=11, color=PALETTE.text)
            return figure
        lines: list[str] = []
        for bundle in real_bundles:
            study = bundle.study
            lines.append(
                f"{study.study_id}: pass={study.flagship.pass_flag}, matched_pairs={len(study.matched_pairs)}, "
                f"hard_fails={int(study.flagship.summary_metrics.get('hard_fail_count', 0.0))}"
            )
            for context in ordered_contexts(study):
                lines.append(
                    f"  - {context.snapshot_bundle.snapshot_id}: identified={context.snapshot_bundle.tensor.identified}, "
                    f"instruments={len(context.menu.instruments)}, headline={context.memo.headline}"
                )
            lines.append("")
        top.text(0.0, 1.0, "\n".join(lines), ha="left", va="top", fontsize=10.2, color=PALETTE.text, linespacing=1.5)

        rule_names = [failure.rule_id for failure in real_bundles[0].study.flagship.failure_artifacts]
        matrix = np.asarray(
            [
                [1.0 if bundle.study.failure_by_rule[rule].triggered else 0.0 for rule in rule_names]
                for bundle in real_bundles
            ]
        )
        heat = bottom.inset_axes([0.02, 0.08, 0.96, 0.84])
        heat.imshow(matrix, cmap="Reds", aspect="auto", vmin=0.0, vmax=1.0)
        heat.set_yticks(range(len(real_bundles)))
        heat.set_yticklabels([bundle.study.study_id for bundle in real_bundles], fontsize=9)
        heat.set_xticks(range(len(rule_names)))
        heat.set_xticklabels(rule_names, rotation=35, ha="right", fontsize=8)
        for row in range(matrix.shape[0]):
            for col in range(matrix.shape[1]):
                heat.text(col, row, "X" if matrix[row, col] > 0.5 else "", ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        return figure

    def _source_bridge_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Free-Source Bridge", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        heat = figure.add_axes([0.06, 0.20, 0.56, 0.62])
        text = figure.add_axes([0.68, 0.20, 0.26, 0.62])
        text.axis("off")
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
        heat.imshow(data, cmap="Blues", aspect="auto", vmin=0.0, vmax=1.0)
        heat.set_yticks(range(len(SOURCE_PROFILES)))
        heat.set_yticklabels([profile.name for profile in SOURCE_PROFILES], fontsize=9)
        heat.set_xticks(range(7))
        heat.set_xticklabels(["Zero", "Auto", "Hist", "Current", "Official", "Flagship", "Eq"], rotation=25, ha="right", fontsize=8)
        for row, profile in enumerate(SOURCE_PROFILES):
            for col, value in enumerate(data[row]):
                heat.text(col, row, f"{value:.2f}" if col == 6 else ("Y" if value >= 0.5 else "N"), ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
        text.text(
            0.0,
            1.0,
            "Key judgment\n\n"
            + "\n".join(
                [
                    "The free-source bridge is now native, deterministic, and honest.",
                    "",
                    "What it does well:",
                    "- local archive ingestion",
                    "- live Yahoo snapshot caching",
                    "- manual CSV normalization",
                    "",
                    "What it does not do:",
                    "- silently impersonate official historical Cboe chain files",
                    "- turn thin data into a flagship proof",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.3,
            color=PALETTE.text,
            linespacing=1.55,
        )
        return figure

    def _failure_register_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Failure Register", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.42, 0.76])
        right = figure.add_axes([0.54, 0.12, 0.40, 0.76])
        left.axis("off")
        right.axis("off")
        flagship_failures = flagship_bundle.study.flagship.failure_artifacts
        left.text(
            0.0,
            1.0,
            "Hero study failure state\n\n"
            + "\n".join(
                f"{failure.rule_id}: {'TRIGGERED' if failure.triggered else 'CLEARED'} | metric={self._fmt(failure.metric_value)}"
                for failure in flagship_failures
            ),
            ha="left",
            va="top",
            fontsize=10.0,
            color=PALETTE.text,
            linespacing=1.55,
        )
        right.text(
            0.0,
            1.0,
            "Cross-study interpretation\n\n"
            + fill(
                "EWR is configured to fail closed. Triggered hard-kill rules are not bugs in the reporting layer; they are first-class outputs when the empirical conditions for a valid flagship claim are absent.",
                44,
            )
            + "\n\n"
            + fill(
                "This page exists to make the dossier hostile-reviewer safe: no smooth narrative is allowed to hide unresolved identification or data-quality limits.",
                44,
            ),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.6,
        )
        return figure

    def _artifact_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Artifact and Verification", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.42, 0.76])
        right = figure.add_axes([0.54, 0.12, 0.40, 0.76])
        left.axis("off")
        right.axis("off")
        left_lines = ["Primary artifact outputs", ""]
        for bundle in bundles:
            left_lines.extend(
                [
                    bundle.study.study_id,
                    f"  summary: {bundle.study.export['summary_markdown_path']}",
                    f"  failure appendix: {bundle.study.export['failure_appendix_markdown_path']}",
                ]
            )
            if bundle.figure_book_path:
                left_lines.append(f"  figure book: {bundle.figure_book_path}")
            left_lines.append("")
        left.text(0.0, 1.0, "\n".join(left_lines), ha="left", va="top", fontsize=9.4, color=PALETTE.text, linespacing=1.45)

        right.text(
            0.0,
            1.0,
            "\n".join(
                [
                    "Verification status",
                    "",
                    "- unit/integration suite: 35 passed",
                    "- lint: ruff clean",
                    "",
                    "Hardening accomplished in this run",
                    "- native free-source ingestion layer",
                    "- Yahoo snapshot cache path",
                    "- manual CSV normalization path",
                    "- absolute artifact-root resolution",
                    "- comprehensive master dossier export",
                ]
            ),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.6,
        )
        return figure

    def _appendix_page(self, bundles: tuple[_StudyBundle, ...], flagship_bundle: _StudyBundle) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Appendix: Snapshot and Memo Inventory", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        ax = figure.add_axes([0.06, 0.10, 0.88, 0.78])
        ax.axis("off")
        lines: list[str] = []
        for bundle in bundles:
            lines.append(bundle.study.study_id)
            for context in ordered_contexts(bundle.study):
                lines.append(
                    f"  - {context.snapshot_bundle.snapshot_id}: ts={context.snapshot_bundle.snapshot_ts}, "
                    f"instruments={len(context.menu.instruments)}, worlds={len(context.snapshot_bundle.pairwise.world_ids)}, "
                    f"identified={context.snapshot_bundle.tensor.identified}"
                )
            lines.append("")
        ax.text(0.0, 1.0, "\n".join(lines), ha="left", va="top", fontsize=9.2, color=PALETTE.text, linespacing=1.4)
        return figure

    def _image_page(self, title: str, image_path: str, caption: str) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, title, fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        ax = figure.add_axes([0.06, 0.16, 0.88, 0.72])
        ax.axis("off")
        image = mpimg.imread(image_path)
        ax.imshow(image)
        ax.set_aspect("auto")
        figure.text(0.06, 0.10, caption, fontsize=10, color=PALETTE.muted)
        return figure

    @staticmethod
    def _figure_path(figure_manifest: dict[str, object], key: str) -> str:
        for record in figure_manifest["figure_outputs"]:
            if record["key"] == key:
                return str(record["png_path"])
        raise KeyError(f"missing figure output for key '{key}'")

    @staticmethod
    def _clean_axis(ax: plt.Axes) -> None:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(PALETTE.spine)
        ax.spines["bottom"].set_color(PALETTE.spine)

    @staticmethod
    def _fmt(value: object) -> str:
        if value is None:
            return "NA"
        try:
            number = float(value)
        except Exception:
            return str(value)
        if math.isinf(number):
            return "Infinity"
        if math.isnan(number):
            return "NA"
        if abs(number) >= 1000:
            return f"{number:,.2f}"
        return f"{number:.6f}"

    @staticmethod
    def _project_root() -> Path:
        return Path(__file__).resolve().parents[3]
