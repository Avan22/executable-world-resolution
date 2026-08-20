from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from ewr.figures.style import PALETTE, apply_style
from ewr.figures.transforms import load_study
@dataclass(frozen=True)
class FreeDataAdvancementReportBuildResult:
    study_id: str
    output_root: str
    pdf_path: str
    markdown_path: str
    manifest_path: str


class FreeDataAdvancementReportBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(
        self,
        *,
        study_id: str,
        lean_audit_path: str | Path,
        yahoo_audit_path: str | Path,
        template_markdown_path: str | Path,
        paper_skeleton_path: str | Path,
        real_study_ids: tuple[str, ...] = (),
        output_root: str | Path | None = None,
    ) -> FreeDataAdvancementReportBuildResult:
        study = load_study(self.artifact_root, study_id, require_matched_pairs=False)
        real_studies = [load_study(self.artifact_root, item, require_matched_pairs=False) for item in real_study_ids]
        lean_audit = json.loads(Path(lean_audit_path).read_text(encoding="utf-8"))
        yahoo_audit = json.loads(Path(yahoo_audit_path).read_text(encoding="utf-8"))
        template_markdown = Path(template_markdown_path).read_text(encoding="utf-8")
        paper_skeleton = Path(paper_skeleton_path).read_text(encoding="utf-8")

        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "report_outputs" / f"{study_id}-free-data-upgrade").resolve()
        )
        root.mkdir(parents=True, exist_ok=True)
        pdf_path = root / "EWR_free_data_advancement_report.pdf"
        markdown_path = root / "EWR_free_data_advancement_report.md"
        manifest_path = root / "free_data_advancement_report_manifest.json"

        markdown = self._build_markdown(study, real_studies, lean_audit, yahoo_audit, template_markdown, paper_skeleton)
        markdown_path.write_text(markdown, encoding="utf-8")

        with PdfPages(pdf_path) as pdf:
            for figure in self._build_pages(study, real_studies, lean_audit, yahoo_audit, template_markdown, paper_skeleton):
                pdf.savefig(figure)
                plt.close(figure)

        payload = {
            "study_id": study_id,
            "real_study_ids": list(real_study_ids),
            "lean_audit_path": str(Path(lean_audit_path).resolve()),
            "yahoo_audit_path": str(Path(yahoo_audit_path).resolve()),
            "template_markdown_path": str(Path(template_markdown_path).resolve()),
            "paper_skeleton_path": str(Path(paper_skeleton_path).resolve()),
            "summary_metrics": study.flagship.summary_metrics,
            "real_study_metrics": {
                item.study_id: item.flagship.summary_metrics for item in real_studies
            },
            "pdf_path": str(pdf_path),
            "markdown_path": str(markdown_path),
        }
        manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return FreeDataAdvancementReportBuildResult(
            study_id=study_id,
            output_root=str(root),
            pdf_path=str(pdf_path),
            markdown_path=str(markdown_path),
            manifest_path=str(manifest_path),
        )

    def _build_markdown(self, study, real_studies, lean_audit, yahoo_audit, template_markdown: str, paper_skeleton: str) -> str:
        real_lines = [
            f"- `{item.study_id}`: matched_pairs=`{int(item.flagship.summary_metrics['matched_pair_count'])}`, hard_fails=`{int(item.flagship.summary_metrics['hard_fail_count'])}`, pass_flag=`{item.flagship.pass_flag}`"
            for item in real_studies
        ] or ["- no real-data studies loaded"]
        return "\n".join(
            [
                "# EWR Free-Data Advancement Report",
                "",
                "## Verdict",
                f"- stress-study flagship study: `{study.study_id}`",
                f"- matched pairs: `{int(study.flagship.summary_metrics['matched_pair_count'])}`",
                f"- hard fails: `{int(study.flagship.summary_metrics['hard_fail_count'])}`",
                f"- max EWR divergence: `{study.flagship.summary_metrics['max_ewr_divergence']}`",
                f"- max excess divergence: `{study.flagship.summary_metrics['max_excess_divergence']}`",
                "",
                "## Real-data studies",
                *real_lines,
                "",
                "## LEAN audit",
                f"- snapshots audited: `{len(lean_audit['snapshot_summaries'])}`",
                *[
                    f"- `{summary['snapshot_id']}` raw `{summary['raw_quote_count']}` -> menu `{summary['menu_instrument_count']}` fit `{summary['fit_status']}` under_resolved=`{summary['under_resolved']}`"
                    for summary in lean_audit["snapshot_summaries"]
                ],
                "",
                "## Yahoo audit",
                f"- snapshots audited: `{len(yahoo_audit['snapshot_summaries'])}`",
                f"- study candidate ready now: `{yahoo_audit['study_candidate_ready']}`",
                *[
                    f"- `{summary['snapshot_id']}` raw `{summary['raw_quote_count']}` -> menu `{summary['menu_instrument_count']}`"
                    for summary in yahoo_audit["snapshot_summaries"]
                ],
                "",
                "## Generic CSV template",
                template_markdown,
                "",
                "## Paper skeleton",
                paper_skeleton,
            ]
        ) + "\n"

    def _build_pages(self, study, real_studies, lean_audit, yahoo_audit, template_markdown: str, paper_skeleton: str) -> list[plt.Figure]:
        return [
            self._cover_page(study, real_studies),
            self._lean_page(lean_audit),
            self._yahoo_page(yahoo_audit),
            self._template_page(template_markdown),
            self._paper_page(paper_skeleton),
        ]

    @staticmethod
    def _new_page() -> tuple[plt.Figure, plt.Axes]:
        apply_style()
        fig, ax = plt.subplots(figsize=(8.5, 11))
        fig.patch.set_facecolor("white")
        ax.set_facecolor("white")
        ax.axis("off")
        return fig, ax

    def _cover_page(self, study, real_studies) -> plt.Figure:
        fig, ax = self._new_page()
        hard_fails = int(study.flagship.summary_metrics["hard_fail_count"])
        real_block = "\n".join(
            f"{item.study_id}: matched_pairs={int(item.flagship.summary_metrics['matched_pair_count'])}, hard_fails={int(item.flagship.summary_metrics['hard_fail_count'])}"
            for item in real_studies
        ) or "No real-data studies loaded"
        ax.text(
            0.07,
            0.92,
            "EWR Free-Data Advancement Report",
            fontsize=24,
            color=PALETTE.text,
            fontweight="bold",
            ha="left",
            va="top",
        )
        ax.text(
            0.07,
            0.78,
            "\n".join(
                [
                    f"Stress-study flagship: {study.study_id}",
                    f"matched_pairs={int(study.flagship.summary_metrics['matched_pair_count'])}",
                    f"hard_fails={hard_fails}",
                    f"max_ewr_divergence={study.flagship.summary_metrics['max_ewr_divergence']}",
                    f"max_excess_divergence={study.flagship.summary_metrics['max_excess_divergence']}",
                    "",
                    "Real-data status",
                    real_block,
                ]
            ),
            fontsize=12,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.7,
        )
        return fig

    def _lean_page(self, lean_audit) -> plt.Figure:
        fig, ax = self._new_page()
        lines = ["LEAN Free-Source Audit", ""]
        lines.extend(f"{key}: {value}" for key, value in lean_audit["thresholds"].items())
        lines.append("")
        for summary in lean_audit["snapshot_summaries"]:
            lines.extend(
                [
                    f"{summary['snapshot_id']}: raw {summary['raw_quote_count']} -> menu {summary['menu_instrument_count']}",
                    f"fit={summary['fit_status']} under_resolved={summary['under_resolved']}",
                    f"flags={summary['quality_flag_counts']}",
                    "",
                ]
            )
        ax.text(0.06, 0.95, "\n".join(lines), ha="left", va="top", fontsize=10.2, color=PALETTE.text, linespacing=1.55)
        return fig

    def _yahoo_page(self, yahoo_audit) -> plt.Figure:
        fig, ax = self._new_page()
        lines = [
            "Yahoo Cache Audit",
            "",
            f"cache_id={yahoo_audit['cache_id']}",
            f"study_candidate_ready={yahoo_audit['study_candidate_ready']}",
            "",
        ]
        for summary in yahoo_audit["snapshot_summaries"]:
            lines.extend(
                [
                    f"{summary['snapshot_id']}: raw {summary['raw_quote_count']} -> menu {summary['menu_instrument_count']}",
                    f"roots={summary['root_counts']}",
                    f"flags={summary['quality_flag_counts']}",
                    "",
                ]
            )
        ax.text(0.06, 0.95, "\n".join(lines), ha="left", va="top", fontsize=10.2, color=PALETTE.text, linespacing=1.55)
        return fig

    def _template_page(self, template_markdown: str) -> plt.Figure:
        fig, ax = self._new_page()
        ax.text(0.06, 0.95, template_markdown, ha="left", va="top", fontsize=9.8, color=PALETTE.text, linespacing=1.45)
        return fig

    def _paper_page(self, paper_skeleton: str) -> plt.Figure:
        fig, ax = self._new_page()
        ax.text(0.06, 0.95, paper_skeleton, ha="left", va="top", fontsize=8.6, color=PALETTE.text, linespacing=1.3)
        return fig
