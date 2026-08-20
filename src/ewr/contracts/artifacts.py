from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from ewr.contracts.common import Severity
from ewr.contracts.thesis import ThesisDecision
from ewr.contracts.world import JacobianRecord


@dataclass(frozen=True)
class PayoffCubeArtifact:
    artifact_id: str
    world_ids: tuple[str, ...]
    instrument_ids: tuple[str, ...]
    values: tuple[tuple[float, ...], ...]
    center_world_id: str


@dataclass(frozen=True)
class JacobianCubeArtifact:
    artifact_id: str
    center_world_id: str
    records: tuple[JacobianRecord, ...]


@dataclass(frozen=True)
class PairwiseMatrixArtifact:
    artifact_id: str
    world_ids: tuple[str, ...]
    values: tuple[tuple[float | None, ...], ...]
    feasibility_mask: tuple[tuple[bool, ...], ...]


@dataclass(frozen=True)
class TensorArtifact:
    artifact_id: str
    chart_point: Mapping[str, float]
    matrix: tuple[tuple[float, ...], ...]
    eigenvalues: tuple[float, ...]
    eigenvectors: tuple[tuple[float, ...], ...]
    probe_disagreement: float
    identified: bool


@dataclass(frozen=True)
class PartitionArtifact:
    artifact_id: str
    budgets: tuple[float, ...]
    components_by_budget: Mapping[str, tuple[tuple[str, ...], ...]]
    topology_summary: Mapping[str, float]


@dataclass(frozen=True)
class BenchmarkArtifact:
    artifact_id: str
    benchmark_name: str
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class AblationArtifact:
    artifact_id: str
    ablation_name: str
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class FailureArtifact:
    artifact_id: str
    rule_id: str
    severity: Severity
    triggered: bool
    metric_value: float | None
    threshold_value: float | None
    message: str
    source_artifact_ids: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class MatchedDatePairArtifact:
    artifact_id: str
    left_snapshot_id: str
    right_snapshot_id: str
    menu_jaccard: float
    global_span_rank_left: float
    global_span_rank_right: float
    jacobian_rank_left: float
    jacobian_rank_right: float
    greek_rank_left: float
    greek_rank_right: float
    ewr_divergence_score: float
    benchmark_divergence_score: float
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class FlagshipStudyArtifact:
    artifact_id: str
    snapshot_ids: tuple[str, ...]
    matched_pairs: tuple[MatchedDatePairArtifact, ...]
    benchmark_artifacts: tuple[BenchmarkArtifact, ...]
    failure_artifacts: tuple[FailureArtifact, ...]
    pass_flag: bool
    summary_metrics: Mapping[str, float | str]


@dataclass(frozen=True)
class StudyExportArtifact:
    artifact_id: str
    study_id: str
    flagship_artifact_id: str
    snapshot_ids: tuple[str, ...]
    summary_markdown_path: str
    failure_appendix_markdown_path: str
    snapshot_memo_paths: Mapping[str, str]
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class MenuExpansionStepArtifact:
    artifact_id: str
    snapshot_id: str
    step_index: int
    added_block_id: str
    instrument_count: int
    blind_subspace_dimension: int
    smallest_positive_eigenvalue: float
    mean_pairwise_cost: float
    mean_component_count: float
    accept_count: int
    reroute_count: int
    expansion_score: float
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class MenuExpansionStudyArtifact:
    artifact_id: str
    snapshot_id: str
    baseline_block_ids: tuple[str, ...]
    ordered_block_ids: tuple[str, ...]
    steps: tuple[MenuExpansionStepArtifact, ...]
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class PublicSourceArtifact:
    artifact_id: str
    study_id: str
    source_type: str
    source_path: str
    source_sha256: str
    selector: str
    market: str
    snapshot_ids: tuple[str, ...]
    raw_row_count: int
    selected_row_count: int
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class PublicStudyPackageArtifact:
    artifact_id: str
    study_id: str
    market: str
    manifest_path: str
    snapshot_ids: tuple[str, ...]
    source_artifact_ids: tuple[str, ...]
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class PublicPackageValidationArtifact:
    artifact_id: str
    study_id: str
    manifest_path: str
    snapshot_ids: tuple[str, ...]
    source_artifact_ids: tuple[str, ...]
    pass_flag: bool
    failure_messages: tuple[str, ...]
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class MemoArtifact:
    artifact_id: str
    snapshot_ts: str
    market: str
    horizon_trading_days: int
    headline: str
    thesis_decisions: tuple[ThesisDecision, ...]
    key_findings: tuple[str, ...]
    failure_artifacts: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class YahooDailyCacheRunArtifact:
    artifact_id: str
    cache_id: str
    event_ts: str
    snapshot_id: str | None
    snapshot_ts: str | None
    status: str
    message: str
    cache_artifact_id: str | None
    audit_artifact_id: str | None
    raw_quote_count: int
    menu_instrument_count: int
    fit_status: str | None
    under_resolved: bool | None
    root_counts: Mapping[str, int]
    valid_for_matched_pair_pool: bool
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class YahooDailyCachePoolArtifact:
    artifact_id: str
    cache_id: str
    as_of_event_ts: str
    valid_snapshot_ids: tuple[str, ...]
    invalid_snapshot_ids: tuple[str, ...]
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class YahooDailyStudyAttemptArtifact:
    artifact_id: str
    cache_id: str
    study_id: str
    event_ts: str
    snapshot_ids: tuple[str, ...]
    pool_hash: str
    manifest_path: str
    flagship_artifact_id: str
    study_export_artifact_id: str
    pass_flag: bool
    matched_pair_count: int
    hard_fail_count: int
    outputs: Mapping[str, float | str]


@dataclass(frozen=True)
class YahooDailyNotificationArtifact:
    artifact_id: str
    cache_id: str
    event_ts: str
    pool_hash: str
    snapshot_ids: tuple[str, ...]
    message: str
    threshold_reached: bool
    outputs: Mapping[str, float | str]
