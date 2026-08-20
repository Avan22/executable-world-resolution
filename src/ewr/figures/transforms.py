from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from ewr.contracts.artifacts import (
    BenchmarkArtifact,
    FailureArtifact,
    FlagshipStudyArtifact,
    MatchedDatePairArtifact,
    MenuExpansionStepArtifact,
    MenuExpansionStudyArtifact,
    PublicPackageValidationArtifact,
    PublicSourceArtifact,
    PublicStudyPackageArtifact,
)
from ewr.contracts.study import HistoricalStudyManifest
from ewr.registry.store import JSONArtifactStore
from ewr.services.empirical import AttributionResult, DeterministicRealizedAttributionEngine
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner, PersistedSnapshotContext


@dataclass(frozen=True)
class LoadedStudy:
    artifact_root: Path
    study_id: str
    manifest: HistoricalStudyManifest
    package: PublicStudyPackageArtifact | None
    validation: PublicPackageValidationArtifact | None
    source_artifacts: tuple[PublicSourceArtifact, ...]
    flagship: FlagshipStudyArtifact
    export: Mapping[str, Any]
    contexts: tuple[PersistedSnapshotContext, ...]
    menu_expansions: tuple[MenuExpansionStudyArtifact, ...]
    summary_markdown: str
    failure_appendix_markdown: str
    memos: Mapping[str, str]
    matched_pairs: tuple[MatchedDatePairArtifact, ...]
    best_pair: MatchedDatePairArtifact | None
    ranks_by_snapshot: Mapping[str, BenchmarkArtifact]
    failure_by_rule: Mapping[str, FailureArtifact]
    forward_attribution: Mapping[str, Mapping[str, tuple[AttributionResult, AttributionResult]]]


def load_study(artifact_root: str | Path, study_id: str, *, require_matched_pairs: bool = True) -> LoadedStudy:
    artifact_root = Path(artifact_root).resolve()
    store = JSONArtifactStore(artifact_root)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=artifact_root)

    public_manifest_path = Path("public_ingestion") / study_id / "study_manifest.json"
    study_manifest_path = Path("studies") / study_id / "study_artifacts" / "input_manifest.json"
    manifest_payload = (
        store.read_json(public_manifest_path)
        if store.resolve(public_manifest_path).exists()
        else store.read_json(study_manifest_path)
    )
    manifest = DeterministicHistoricalSPXStudyRunner._load_study_manifest(manifest_payload)
    contexts = tuple(runner.load_persisted_snapshot_context(study_id, snapshot_id) for snapshot_id in manifest.snapshot_ids)
    flagship = _flagship_from_dict(store.read_json(Path("studies") / study_id / "study_artifacts" / "flagship_study.json"))
    export = store.read_json(Path("studies") / study_id / "study_artifacts" / "study_export.json")

    package = _package_from_optional_dict(_read_optional_json(store, Path("public_ingestion") / study_id / "package_artifact.json"))
    validation = _validation_from_optional_dict(_read_optional_json(store, Path("public_ingestion") / study_id / "validation_artifact.json"))
    source_artifacts = tuple(
        _source_from_dict(payload)
        for payload in _read_optional_json(store, Path("public_ingestion") / study_id / "source_artifacts.json", default=[])
    )
    menu_expansions = tuple(
        _menu_expansion_from_dict(
            store.read_json(Path("studies") / study_id / "snapshots" / snapshot_id / "menu_expansion.json")
        )
        for snapshot_id in manifest.snapshot_ids
        if store.resolve(Path("studies") / study_id / "snapshots" / snapshot_id / "menu_expansion.json").exists()
    )
    summary_markdown = Path(str(export["summary_markdown_path"])).read_text(encoding="utf-8")
    failure_appendix_markdown = Path(str(export["failure_appendix_markdown_path"])).read_text(encoding="utf-8")
    memos = {
        snapshot_id: Path(path).read_text(encoding="utf-8")
        for snapshot_id, path in export["snapshot_memo_paths"].items()
    }
    matched_pairs = tuple(sorted(flagship.matched_pairs, key=lambda item: item.ewr_divergence_score, reverse=True))
    best_pair = matched_pairs[0] if matched_pairs else None
    ranks_by_snapshot = {
        str(artifact.outputs["snapshot_id"]): artifact
        for context in contexts
        for artifact in context.benchmark_artifacts
        if artifact.benchmark_name == "rank_stack"
    }
    failure_by_rule = {failure.rule_id: failure for failure in flagship.failure_artifacts}
    forward_attribution = _compute_forward_attribution(contexts)

    if require_matched_pairs and not matched_pairs:
        raise ValueError(f"study '{study_id}' has no matched-date pairs; cannot build flagship figure package")
    best_pair = matched_pairs[0] if matched_pairs else None

    return LoadedStudy(
        artifact_root=artifact_root,
        study_id=study_id,
        manifest=manifest,
        package=package,
        validation=validation,
        source_artifacts=source_artifacts,
        flagship=flagship,
        export=export,
        contexts=contexts,
        menu_expansions=menu_expansions,
        summary_markdown=summary_markdown,
        failure_appendix_markdown=failure_appendix_markdown,
        memos=memos,
        matched_pairs=matched_pairs,
        best_pair=best_pair,
        ranks_by_snapshot=ranks_by_snapshot,
        failure_by_rule=failure_by_rule,
        forward_attribution=forward_attribution,
    )


def ordered_contexts(study: LoadedStudy) -> tuple[PersistedSnapshotContext, ...]:
    return tuple(sorted(study.contexts, key=lambda item: (item.snapshot_bundle.snapshot_ts, item.snapshot_bundle.snapshot_id)))


def context_by_snapshot(study: LoadedStudy, snapshot_id: str) -> PersistedSnapshotContext:
    return next(context for context in study.contexts if context.snapshot_bundle.snapshot_id == snapshot_id)


def pair_contexts(study: LoadedStudy, pair: MatchedDatePairArtifact | None = None) -> tuple[PersistedSnapshotContext, PersistedSnapshotContext]:
    pair = pair or study.best_pair
    if pair is None:
        raise ValueError(f"study '{study.study_id}' has no matched-date pair context")
    return (
        context_by_snapshot(study, pair.left_snapshot_id),
        context_by_snapshot(study, pair.right_snapshot_id),
    )


def world_display_labels(world_ids: tuple[str, ...]) -> list[str]:
    return [f"W{idx + 1}" for idx in range(len(world_ids))]


def matrix_values(matrix: tuple[tuple[float | None, ...], ...]) -> np.ndarray:
    values = np.asarray(
        [[np.nan if value is None else float(value) for value in row] for row in matrix],
        dtype=float,
    )
    return values


def _compute_forward_attribution(
    contexts: tuple[PersistedSnapshotContext, ...]
) -> dict[str, dict[str, tuple[AttributionResult, AttributionResult]]]:
    ordered = tuple(sorted(contexts, key=lambda item: (item.snapshot_bundle.snapshot_ts, item.snapshot_bundle.snapshot_id)))
    engine = DeterministicRealizedAttributionEngine()
    forward: dict[str, dict[str, tuple[AttributionResult, AttributionResult]]] = {}
    for current, nxt in zip(ordered[:-1], ordered[1:], strict=True):
        thesis_map: dict[str, tuple[AttributionResult, AttributionResult]] = {}
        for thesis_id, record in current.snapshot_bundle.thesis_records.items():
            cone = engine.attribute(current.snapshot_bundle, nxt.snapshot_bundle, record)
            no_cone = engine.attribute(current.snapshot_bundle, nxt.snapshot_bundle, current.snapshot_bundle.no_cone_records[thesis_id])
            thesis_map[thesis_id] = (cone, no_cone)
        forward[current.snapshot_bundle.snapshot_id] = thesis_map
    return forward


def _flagship_from_dict(payload: Mapping[str, Any]) -> FlagshipStudyArtifact:
    return FlagshipStudyArtifact(
        artifact_id=str(payload["artifact_id"]),
        snapshot_ids=tuple(str(value) for value in payload["snapshot_ids"]),
        matched_pairs=tuple(_pair_from_dict(item) for item in payload["matched_pairs"]),
        benchmark_artifacts=tuple(_benchmark_from_dict(item) for item in payload["benchmark_artifacts"]),
        failure_artifacts=tuple(_failure_from_dict(item) for item in payload["failure_artifacts"]),
        pass_flag=bool(payload["pass_flag"]),
        summary_metrics=dict(payload["summary_metrics"]),
    )


def _pair_from_dict(payload: Mapping[str, Any]) -> MatchedDatePairArtifact:
    return MatchedDatePairArtifact(
        artifact_id=str(payload["artifact_id"]),
        left_snapshot_id=str(payload["left_snapshot_id"]),
        right_snapshot_id=str(payload["right_snapshot_id"]),
        menu_jaccard=float(payload["menu_jaccard"]),
        global_span_rank_left=float(payload["global_span_rank_left"]),
        global_span_rank_right=float(payload["global_span_rank_right"]),
        jacobian_rank_left=float(payload["jacobian_rank_left"]),
        jacobian_rank_right=float(payload["jacobian_rank_right"]),
        greek_rank_left=float(payload["greek_rank_left"]),
        greek_rank_right=float(payload["greek_rank_right"]),
        ewr_divergence_score=float(payload["ewr_divergence_score"]),
        benchmark_divergence_score=float(payload["benchmark_divergence_score"]),
        outputs=dict(payload["outputs"]),
    )


def _benchmark_from_dict(payload: Mapping[str, Any]) -> BenchmarkArtifact:
    return BenchmarkArtifact(
        artifact_id=str(payload["artifact_id"]),
        benchmark_name=str(payload["benchmark_name"]),
        outputs=dict(payload["outputs"]),
    )


def _failure_from_dict(payload: Mapping[str, Any]) -> FailureArtifact:
    return FailureArtifact(
        artifact_id=str(payload["artifact_id"]),
        rule_id=str(payload["rule_id"]),
        severity=payload["severity"],
        triggered=bool(payload["triggered"]),
        metric_value=None if payload["metric_value"] is None else float(payload["metric_value"]),
        threshold_value=None if payload["threshold_value"] is None else float(payload["threshold_value"]),
        message=str(payload["message"]),
        source_artifact_ids=tuple(str(value) for value in payload.get("source_artifact_ids", [])),
    )


def _menu_expansion_from_dict(payload: Mapping[str, Any]) -> MenuExpansionStudyArtifact:
    return MenuExpansionStudyArtifact(
        artifact_id=str(payload["artifact_id"]),
        snapshot_id=str(payload["snapshot_id"]),
        baseline_block_ids=tuple(str(value) for value in payload["baseline_block_ids"]),
        ordered_block_ids=tuple(str(value) for value in payload["ordered_block_ids"]),
        steps=tuple(_menu_expansion_step_from_dict(item) for item in payload["steps"]),
        outputs=dict(payload["outputs"]),
    )


def _menu_expansion_step_from_dict(payload: Mapping[str, Any]) -> MenuExpansionStepArtifact:
    return MenuExpansionStepArtifact(
        artifact_id=str(payload["artifact_id"]),
        snapshot_id=str(payload["snapshot_id"]),
        step_index=int(payload["step_index"]),
        added_block_id=str(payload["added_block_id"]),
        instrument_count=int(payload["instrument_count"]),
        blind_subspace_dimension=int(payload["blind_subspace_dimension"]),
        smallest_positive_eigenvalue=float(payload["smallest_positive_eigenvalue"]),
        mean_pairwise_cost=float(payload["mean_pairwise_cost"]),
        mean_component_count=float(payload["mean_component_count"]),
        accept_count=int(payload["accept_count"]),
        reroute_count=int(payload["reroute_count"]),
        expansion_score=float(payload["expansion_score"]),
        outputs=dict(payload["outputs"]),
    )


def _source_from_dict(payload: Mapping[str, Any]) -> PublicSourceArtifact:
    return PublicSourceArtifact(
        artifact_id=str(payload["artifact_id"]),
        study_id=str(payload["study_id"]),
        source_type=str(payload["source_type"]),
        source_path=str(payload["source_path"]),
        source_sha256=str(payload["source_sha256"]),
        selector=str(payload["selector"]),
        market=str(payload["market"]),
        snapshot_ids=tuple(str(value) for value in payload["snapshot_ids"]),
        raw_row_count=int(payload["raw_row_count"]),
        selected_row_count=int(payload["selected_row_count"]),
        outputs=dict(payload["outputs"]),
    )


def _package_from_optional_dict(payload: Mapping[str, Any] | None) -> PublicStudyPackageArtifact | None:
    if payload is None:
        return None
    return PublicStudyPackageArtifact(
        artifact_id=str(payload["artifact_id"]),
        study_id=str(payload["study_id"]),
        market=str(payload["market"]),
        manifest_path=str(payload["manifest_path"]),
        snapshot_ids=tuple(str(value) for value in payload["snapshot_ids"]),
        source_artifact_ids=tuple(str(value) for value in payload["source_artifact_ids"]),
        outputs=dict(payload["outputs"]),
    )


def _validation_from_optional_dict(payload: Mapping[str, Any] | None) -> PublicPackageValidationArtifact | None:
    if payload is None:
        return None
    return PublicPackageValidationArtifact(
        artifact_id=str(payload["artifact_id"]),
        study_id=str(payload["study_id"]),
        manifest_path=str(payload["manifest_path"]),
        snapshot_ids=tuple(str(value) for value in payload["snapshot_ids"]),
        source_artifact_ids=tuple(str(value) for value in payload["source_artifact_ids"]),
        pass_flag=bool(payload["pass_flag"]),
        failure_messages=tuple(str(value) for value in payload["failure_messages"]),
        outputs=dict(payload["outputs"]),
    )


def _read_optional_json(store: JSONArtifactStore, path: Path, default: Any = None) -> Any:
    if not store.resolve(path).exists():
        return default
    return store.read_json(path)
