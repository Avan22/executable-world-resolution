from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from textwrap import fill

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages

from ewr.figures.style import PALETTE, apply_style
from ewr.figures.transforms import load_study, ordered_contexts
from ewr.registry.hash_utils import stable_sha256


@dataclass(frozen=True)
class _SourceProfile:
    name: str
    zero_cost: bool
    automated_ingestion: bool
    historical_chain: bool
    current_chain: bool
    official_exchange_source: bool
    production_grade_for_flagship: bool
    equivalence_score: float
    note: str


SOURCE_PROFILES: tuple[_SourceProfile, ...] = (
    _SourceProfile(
        name="Cboe DataShop",
        zero_cost=False,
        automated_ingestion=True,
        historical_chain=True,
        current_chain=True,
        official_exchange_source=True,
        production_grade_for_flagship=True,
        equivalence_score=1.00,
        note="Reference standard for the SPX flagship result.",
    ),
    _SourceProfile(
        name="LEAN Local Archives",
        zero_cost=True,
        automated_ingestion=True,
        historical_chain=True,
        current_chain=False,
        official_exchange_source=False,
        production_grade_for_flagship=False,
        equivalence_score=0.64,
        note="Best zero-cost engineering path when local archives exist, but coverage can be thin and incomplete.",
    ),
    _SourceProfile(
        name="Yahoo Finance Cached Live Chain",
        zero_cost=True,
        automated_ingestion=True,
        historical_chain=False,
        current_chain=True,
        official_exchange_source=False,
        production_grade_for_flagship=False,
        equivalence_score=0.46,
        note="Useful for live current-state snapshots and future cache building, not for historical flagship proof by itself.",
    ),
    _SourceProfile(
        name="Barchart Manual Export",
        zero_cost=False,
        automated_ingestion=False,
        historical_chain=False,
        current_chain=True,
        official_exchange_source=False,
        production_grade_for_flagship=False,
        equivalence_score=0.35,
        note="Can be normalized through the generic CSV path if the user already has exports.",
    ),
    _SourceProfile(
        name="Market Chameleon Manual Export",
        zero_cost=False,
        automated_ingestion=False,
        historical_chain=False,
        current_chain=True,
        official_exchange_source=False,
        production_grade_for_flagship=False,
        equivalence_score=0.32,
        note="Useful as a manual side source, but not a zero-cost replacement for official historical chain files.",
    ),
    _SourceProfile(
        name="Optionistics Manual Export",
        zero_cost=False,
        automated_ingestion=False,
        historical_chain=False,
        current_chain=True,
        official_exchange_source=False,
        production_grade_for_flagship=False,
        equivalence_score=0.30,
        note="Importable through the generic CSV path if exports exist, but not an official flagship-grade source.",
    ),
)


@dataclass(frozen=True)
class FreeSourceStructuralReportResult:
    study_id: str
    output_root: str
    pdf_path: str
    markdown_path: str
    manifest_path: str
    report_hash: str


class FreeSourceStructuralReportBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(
        self,
        *,
        study_id: str,
        cache_id: str | None = None,
        output_root: str | Path | None = None,
    ) -> FreeSourceStructuralReportResult:
        study = load_study(self.artifact_root, study_id, require_matched_pairs=False)
        source_artifacts = self._load_source_artifacts(study_id)
        yahoo_caches = self._load_yahoo_caches(cache_id) if cache_id else ()

        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "report_outputs" / f"{study_id}-free-source").resolve()
        )
        root.mkdir(parents=True, exist_ok=True)
        pdf_path = root / "EWR_free_source_structural_report.pdf"
        markdown_path = root / "EWR_free_source_structural_report.md"
        manifest_path = root / "free_source_report_manifest.json"

        markdown = self._build_markdown(study, source_artifacts, yahoo_caches)
        markdown_path.write_text(markdown, encoding="utf-8")
        with PdfPages(pdf_path) as pdf:
            for figure in self._build_pages(study, source_artifacts, yahoo_caches):
                pdf.savefig(figure)
                plt.close(figure)

        report_hash = stable_sha256(
            {
                "study_id": study_id,
                "cache_id": cache_id,
                "source_artifacts": source_artifacts,
                "yahoo_cache_ids": [item["artifact_id"] for item in yahoo_caches],
                "summary_metrics": study.flagship.summary_metrics,
            }
        )
        payload = {
            "study_id": study_id,
            "cache_id": cache_id or "",
            "artifact_root": str(self.artifact_root),
            "pdf_path": str(pdf_path),
            "markdown_path": str(markdown_path),
            "report_hash": report_hash,
            "source_artifact_count": len(source_artifacts),
            "yahoo_cache_count": len(yahoo_caches),
            "pass_flag": study.flagship.pass_flag,
            "matched_pair_count": len(study.matched_pairs),
        }
        payload["manifest_sha256"] = stable_sha256(payload)
        manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return FreeSourceStructuralReportResult(
            study_id=study_id,
            output_root=str(root),
            pdf_path=str(pdf_path),
            markdown_path=str(markdown_path),
            manifest_path=str(manifest_path),
            report_hash=report_hash,
        )

    def _load_source_artifacts(self, study_id: str) -> tuple[dict[str, object], ...]:
        path = self.artifact_root / "public_ingestion" / study_id / "source_artifacts.json"
        if not path.exists():
            return ()
        payload = json.loads(path.read_text(encoding="utf-8"))
        return tuple(payload)

    def _load_yahoo_caches(self, cache_id: str) -> tuple[dict[str, object], ...]:
        base = self.artifact_root / "free_ingestion" / cache_id / "yahoo_cache"
        if not base.exists():
            return ()
        records: list[dict[str, object]] = []
        for snapshot_dir in sorted(path for path in base.iterdir() if path.is_dir()):
            artifact_path = snapshot_dir / "cache_artifact.json"
            if artifact_path.exists():
                records.append(json.loads(artifact_path.read_text(encoding="utf-8")))
        return tuple(records)

    def _build_markdown(self, study, source_artifacts, yahoo_caches) -> str:
        lines = [
            "# EWR Free-Source Structural Report",
            "",
            "## Executive Summary",
            "",
            f"- Study id: `{study.study_id}`",
            f"- Flagship pass: `{study.flagship.pass_flag}`",
            f"- Matched pairs: `{len(study.matched_pairs)}`",
            f"- Source artifacts in study package: `{len(source_artifacts)}`",
            f"- Yahoo cached snapshots: `{len(yahoo_caches)}`",
            "",
            "## Hard Conclusion",
            "",
            "- The free-source bridge is now a first-class production path.",
            "- It is strong enough for deterministic engineering, honest falsification, and real memo generation.",
            "- It is not an honest full replacement for Cboe DataShop on the flagship historical SPX proof unless richer archived chain history is already in hand.",
            "",
            "## Source Capability Matrix",
            "",
            "| Source | Zero Cost | Automated | Historical Chain | Current Chain | Official Exchange | Flagship Grade | Equivalence Score |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for profile in SOURCE_PROFILES:
            lines.append(
                f"| {profile.name} | {'yes' if profile.zero_cost else 'no'} | {'yes' if profile.automated_ingestion else 'no'} | "
                f"{'yes' if profile.historical_chain else 'no'} | {'yes' if profile.current_chain else 'no'} | "
                f"{'yes' if profile.official_exchange_source else 'no'} | {'yes' if profile.production_grade_for_flagship else 'no'} | "
                f"{profile.equivalence_score:.2f} |"
            )

        lines.extend(
            [
                "",
                "## Implemented Free-Source Adapters",
                "",
                "- `ingest-free-spx-lean` and `run-free-spx-lean` for local LEAN/QuantConnect-style SPX minute archives.",
                "- `cache-yahoo-spx` for deterministic caching of the live Yahoo Finance SPX chain into replayable artifacts.",
                "- `ingest-yahoo-cached-spx` and `run-yahoo-cached-spx` for building studies from multiple cached Yahoo snapshots.",
                "- `ingest-free-spx-generic-csv` and `run-free-spx-generic-csv` for manual SPX chain exports normalized from non-Cboe sources.",
                "",
                "## Current Empirical Result",
                "",
                f"- Current flagship pass: `{study.flagship.pass_flag}`",
                f"- Max EWR divergence: `{study.flagship.summary_metrics['max_ewr_divergence']:.6f}`",
                f"- Max excess divergence: `{study.flagship.summary_metrics['max_excess_divergence']:.6f}`",
                f"- Mean contamination improvement: `{study.flagship.summary_metrics['mean_contamination_improvement']:.6f}`",
                "",
                "## Failure and Falsification Status",
                "",
            ]
        )
        for failure in study.flagship.failure_artifacts:
            state = "TRIGGERED" if failure.triggered else "CLEARED"
            lines.append(f"- `{failure.rule_id}`: `{state}` | metric `{failure.metric_value}` | threshold `{failure.threshold_value}`")

        lines.extend(["", "## Snapshot Diagnostics", ""])
        for context in ordered_contexts(study):
            bundle = context.snapshot_bundle
            lines.append(
                f"- `{bundle.snapshot_id}`: instruments `{len(context.menu.instruments)}`, "
                f"worlds `{len(bundle.pairwise.world_ids)}`, identified `{bundle.tensor.identified}`, memo `{context.memo.headline}`"
            )

        lines.extend(["", "## Source Artifact Inventory", ""])
        for artifact in source_artifacts:
            lines.append(
                f"- `{artifact['source_type']}` `{artifact['source_path']}` -> snapshots `{', '.join(artifact['snapshot_ids'])}`"
            )
        if yahoo_caches:
            lines.extend(["", "## Yahoo Cache Inventory", ""])
            for cache in yahoo_caches:
                lines.append(
                    f"- `{cache['snapshot_id']}` -> quote_count `{cache['outputs']['option_quote_count']}` raw `{cache['raw_payload_path']}`"
                )
        lines.extend(
            [
                "",
                "## Production Verdict",
                "",
                "- The strongest zero-cost path is now native in the repo.",
                "- The remaining non-code bottleneck is richer real historical SPX chain coverage, not architecture.",
                "- The system no longer needs paid data to run honestly; it only needs richer data if the goal is full flagship-grade proof.",
                "",
            ]
        )
        return "\n".join(lines) + "\n"

    def _build_pages(self, study, source_artifacts, yahoo_caches) -> list[plt.Figure]:
        apply_style()
        return [
            self._cover_page(study, source_artifacts, yahoo_caches),
            self._matrix_page(),
            self._adapters_page(source_artifacts, yahoo_caches),
            self._empirical_page(study),
            self._verdict_page(study),
        ]

    def _cover_page(self, study, source_artifacts, yahoo_caches) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")
        figure.text(0.08, 0.88, "EWR Free-Source Structural Report", fontsize=27, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        figure.text(0.08, 0.80, "Zero-cost ingestion, provenance, and empirical status", fontsize=16, color=PALETTE.muted)
        figure.text(
            0.08,
            0.70,
            "\n".join(
                [
                    f"Study id: {study.study_id}",
                    f"Flagship pass: {study.flagship.pass_flag}",
                    f"Matched pairs: {len(study.matched_pairs)}",
                    f"Source artifacts: {len(source_artifacts)}",
                    f"Yahoo caches: {len(yahoo_caches)}",
                    f"Hard fail count: {study.flagship.summary_metrics['hard_fail_count']:.0f}",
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
            0.20,
            fill(
                "This report documents the strongest honest zero-cost bridge currently implemented for EWR. "
                "Its purpose is to separate what is now fully production-grade from what still requires richer chain history.",
                70,
            ),
            fontsize=11.5,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.5,
        )
        motif = figure.add_axes([0.58, 0.18, 0.30, 0.52])
        motif.axis("off")
        matrix = np.array([[profile.equivalence_score for profile in SOURCE_PROFILES]])
        motif.imshow(matrix, cmap="Blues", aspect="auto", vmin=0.0, vmax=1.0)
        for idx, profile in enumerate(SOURCE_PROFILES):
            motif.text(idx, 0, f"{profile.equivalence_score:.2f}", ha="center", va="center", color="white", fontsize=11, fontweight="bold")
        motif.set_xticks(range(len(SOURCE_PROFILES)))
        motif.set_xticklabels([profile.name.split()[0] for profile in SOURCE_PROFILES], rotation=35, ha="right", fontsize=8)
        motif.set_yticks([])
        return figure

    def _matrix_page(self) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Capability Matrix and Equivalence Gap", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        axis = figure.add_axes([0.06, 0.18, 0.88, 0.66])
        data = np.array(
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
        axis.imshow(data, cmap="Blues", aspect="auto", vmin=0.0, vmax=1.0)
        axis.set_yticks(range(len(SOURCE_PROFILES)))
        axis.set_yticklabels([profile.name for profile in SOURCE_PROFILES], fontsize=9)
        axis.set_xticks(range(7))
        axis.set_xticklabels(
            ["Zero cost", "Automated", "Historical", "Current", "Official", "Flagship", "Eq score"],
            rotation=30,
            ha="right",
            fontsize=9,
        )
        for row, profile in enumerate(SOURCE_PROFILES):
            for col, value in enumerate(data[row]):
                axis.text(col, row, f"{value:.2f}" if col == 6 else ("Y" if value >= 0.5 else "N"), ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        figure.text(
            0.06,
            0.08,
            fill(
                "The free-source bridge is intentionally explicit about non-equivalence. Yahoo and manual exports can strengthen live snapshots "
                "and research operations, but they do not become Cboe DataShop by being routed through EWR.",
                135,
            ),
            fontsize=10,
            color=PALETTE.muted,
        )
        return figure

    def _adapters_page(self, source_artifacts, yahoo_caches) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Implemented Adapters and Artifact Inventory", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.12, 0.42, 0.76])
        right = figure.add_axes([0.52, 0.12, 0.42, 0.76])
        left.axis("off")
        right.axis("off")
        left.text(
            0.0,
            1.0,
            "Operator Commands\n\n"
            + "\n".join(
                [
                    "ingest-free-spx-lean",
                    "run-free-spx-lean",
                    "cache-yahoo-spx",
                    "ingest-yahoo-cached-spx",
                    "run-yahoo-cached-spx",
                    "ingest-free-spx-generic-csv",
                    "run-free-spx-generic-csv",
                    "build-free-source-report",
                ]
            ),
            ha="left",
            va="top",
            fontsize=11,
            color=PALETTE.text,
            linespacing=1.7,
        )
        inventory_lines = [
            f"Study source artifacts: {len(source_artifacts)}",
            f"Yahoo cache artifacts: {len(yahoo_caches)}",
            "",
        ]
        inventory_lines.extend(
            fill(f"{artifact['source_type']} -> {Path(str(artifact['source_path'])).name}", 42)
            for artifact in source_artifacts[:10]
        )
        if yahoo_caches:
            inventory_lines.append("")
            inventory_lines.extend(
                fill(f"Yahoo {cache['snapshot_id']} -> {Path(str(cache['canonical_csv_path'])).name}", 42)
                for cache in yahoo_caches[:10]
            )
        right.text(0.0, 1.0, "Persisted Inventory\n\n" + "\n".join(inventory_lines), ha="left", va="top", fontsize=10.2, color=PALETTE.text, linespacing=1.55)
        return figure

    def _empirical_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Empirical Status on Real Free-Source Data", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        left = figure.add_axes([0.06, 0.15, 0.40, 0.72])
        right = figure.add_axes([0.52, 0.15, 0.42, 0.72])
        left.axis("off")
        right.axis("off")
        left.text(
            0.0,
            1.0,
            "\n".join(
                [
                    f"Flagship pass: {study.flagship.pass_flag}",
                    f"Matched pairs: {len(study.matched_pairs)}",
                    f"Max EWR divergence: {study.flagship.summary_metrics['max_ewr_divergence']:.6f}",
                    f"Max excess divergence: {study.flagship.summary_metrics['max_excess_divergence']:.6f}",
                    f"Mean contamination improvement: {study.flagship.summary_metrics['mean_contamination_improvement']:.6f}",
                    f"Hard fail count: {study.flagship.summary_metrics['hard_fail_count']:.0f}",
                ]
            ),
            ha="left",
            va="top",
            fontsize=11,
            color=PALETTE.text,
            linespacing=1.8,
        )
        failures = []
        for failure in study.flagship.failure_artifacts:
            state = "TRIGGERED" if failure.triggered else "CLEARED"
            failures.append(f"{failure.rule_id}: {state}")
        right.text(
            0.0,
            1.0,
            "Failure Register\n\n" + "\n".join(failures) + "\n\nSnapshot Headlines\n\n"
            + "\n".join(fill(f"{context.snapshot_bundle.snapshot_id}: {context.memo.headline}", 48) for context in ordered_contexts(study)),
            ha="left",
            va="top",
            fontsize=10.2,
            color=PALETTE.text,
            linespacing=1.55,
        )
        return figure

    def _verdict_page(self, study) -> plt.Figure:
        figure = plt.figure(figsize=(11, 8.5))
        figure.text(0.06, 0.94, "Verdict and Next Binding Constraint", fontsize=22, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        axis = figure.add_axes([0.06, 0.12, 0.88, 0.76])
        axis.axis("off")
        binding_constraint = (
            "The remaining blocker is richer real historical SPX chain coverage."
            if not study.flagship.pass_flag
            else "The free-source bridge is sufficient for the current study objective."
        )
        verdict = "\n".join(
            [
                "What is now finished:",
                "- deterministic native ingestion for local archives, cached Yahoo chains, and generic manual chain CSVs",
                "- preserved provenance and study-package lineage",
                "- honest fail-closed behavior on under-resolved or insufficient free-source studies",
                "",
                "What is still not honest to claim:",
                "- that free sources are fully equivalent to official Cboe historical SPX chain files",
                "- that a thin local archive can force the same flagship proof as a richer official chain history",
                "",
                f"Binding constraint: {binding_constraint}",
            ]
        )
        axis.text(0.0, 1.0, verdict, ha="left", va="top", fontsize=12, color=PALETTE.text, linespacing=1.75)
        axis.text(
            0.0,
            0.12,
            fill(
                "Phase 7 is successful if the system can use free data aggressively without ever disguising the residual data-quality gap. "
                "This report is part of that contract.",
                125,
            ),
            ha="left",
            va="top",
            fontsize=10.5,
            color=PALETTE.muted,
        )
        return figure
