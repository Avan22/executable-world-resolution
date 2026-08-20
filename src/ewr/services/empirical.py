from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations
from math import log
from typing import Iterable, Mapping

import numpy as np

from ewr.contracts.artifacts import (
    BenchmarkArtifact,
    FailureArtifact,
    FlagshipStudyArtifact,
    JacobianCubeArtifact,
    MatchedDatePairArtifact,
    PairwiseMatrixArtifact,
    PartitionArtifact,
    PayoffCubeArtifact,
    TensorArtifact,
)
from ewr.contracts.common import ArtifactStatus, Severity
from ewr.contracts.optimization import OptimizationResult
from ewr.contracts.thesis import ThesisDecision, ThesisDefinition
from ewr.falsification.catalog import RULES
from ewr.registry.hash_utils import stable_sha256
from ewr.services.thesis import CanonicalThesisService, canonical_thesis_library


@dataclass(frozen=True)
class ThesisEvaluationRecord:
    definition: ThesisDefinition
    target_direction: Mapping[str, float]
    solve_nuisance_basis: tuple[Mapping[str, float], ...]
    evaluation_nuisance_basis: tuple[Mapping[str, float], ...]
    request_threshold_unit: float
    result: OptimizationResult
    decision: ThesisDecision
    contamination_score: float | None


@dataclass(frozen=True)
class SnapshotBundle:
    artifact_id: str
    snapshot_id: str
    snapshot_ts: str
    market: str
    menu_instrument_ids: tuple[str, ...]
    payoff_cube: PayoffCubeArtifact
    jacobian_cube: JacobianCubeArtifact
    tensor: TensorArtifact
    pairwise: PairwiseMatrixArtifact
    partition: PartitionArtifact
    thesis_records: Mapping[str, ThesisEvaluationRecord]
    no_cone_records: Mapping[str, ThesisEvaluationRecord]
    benchmark_artifact_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class StabilityEvidence:
    snapshot_id: str
    chart_label_agreement: float
    chart_partition_edit_distance: float
    quote_pairwise_cv: float
    duplication_cost_rel_error: float


@dataclass(frozen=True)
class AttributionResult:
    thesis_id: str
    target_pnl: float
    nuisance_pnl: float
    residual_pnl: float
    contamination_ratio: float


class DeterministicBenchmarkEngine:
    def __init__(
        self,
        thesis_service: CanonicalThesisService,
        optimization_engine,
        primary_budget: float,
    ) -> None:
        self.thesis_service = thesis_service
        self.optimization_engine = optimization_engine
        self.primary_budget = primary_budget

    def evaluate_snapshot(
        self,
        snapshot_id: str,
        snapshot_ts: str,
        market: str,
        payoff_cube: PayoffCubeArtifact,
        jacobian_cube: JacobianCubeArtifact,
        tensor: TensorArtifact,
        pairwise: PairwiseMatrixArtifact,
        partition: PartitionArtifact,
    ) -> tuple[SnapshotBundle, tuple[BenchmarkArtifact, ...]]:
        cone_records = self._evaluate_thesis_records(use_nuisance_basis=True)
        no_cone_records = self._evaluate_thesis_records(use_nuisance_basis=False)
        benchmark_artifacts = (
            self._rank_benchmark(snapshot_id, payoff_cube, jacobian_cube),
            self._friction_benchmark(snapshot_id),
            self._pairwise_proxy_benchmark(snapshot_id, pairwise, partition),
            self._label_agreement_benchmark(snapshot_id, cone_records, no_cone_records),
        )
        bundle = SnapshotBundle(
            artifact_id=stable_sha256(
                {
                    "snapshot_id": snapshot_id,
                    "snapshot_ts": snapshot_ts,
                    "market": market,
                    "tensor_id": tensor.artifact_id,
                    "pairwise_id": pairwise.artifact_id,
                    "partition_id": partition.artifact_id,
                    "benchmark_ids": [artifact.artifact_id for artifact in benchmark_artifacts],
                }
            ),
            snapshot_id=snapshot_id,
            snapshot_ts=snapshot_ts,
            market=market,
            menu_instrument_ids=tuple(sorted(instrument.instrument_id for instrument in self.optimization_engine.menu.instruments)),
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            tensor=tensor,
            pairwise=pairwise,
            partition=partition,
            thesis_records=cone_records,
            no_cone_records=no_cone_records,
            benchmark_artifact_ids=tuple(artifact.artifact_id for artifact in benchmark_artifacts),
        )
        return bundle, benchmark_artifacts

    def _evaluate_thesis_records(self, use_nuisance_basis: bool) -> dict[str, ThesisEvaluationRecord]:
        records: dict[str, ThesisEvaluationRecord] = {}
        for definition in canonical_thesis_library():
            request = self.thesis_service.build_request(
                definition,
                menu_manifest_id=self.optimization_engine.menu.manifest_id,
                threshold_unit=1.0,
            )
            evaluation_nuisance_basis = tuple(dict(basis) for basis in request.nuisance_basis)
            if not use_nuisance_basis:
                request = replace(
                    request,
                    request_id=stable_sha256({"thesis_id": definition.thesis_id, "no_cone": True}),
                    nuisance_basis=(),
                )
            result = self.optimization_engine.solve_thesis(request)
            contamination = self.thesis_service.portfolio_contamination_score(
                result.portfolio_weights,
                dict(request.tangent_target),
                tuple(dict(basis) for basis in request.nuisance_basis),
                self.optimization_engine.jacobian_by_instrument(),
            )
            decision = self.thesis_service.build_decision(
                definition,
                result,
                primary_budget=self.primary_budget,
                contamination_score=contamination,
            )
            records[definition.thesis_id] = ThesisEvaluationRecord(
                definition=definition,
                target_direction=dict(request.tangent_target),
                solve_nuisance_basis=tuple(dict(basis) for basis in request.nuisance_basis),
                evaluation_nuisance_basis=evaluation_nuisance_basis,
                request_threshold_unit=request.threshold_unit,
                result=result,
                decision=decision,
                contamination_score=contamination,
            )
        return records

    def _rank_benchmark(
        self,
        snapshot_id: str,
        payoff_cube: PayoffCubeArtifact,
        jacobian_cube: JacobianCubeArtifact,
    ) -> BenchmarkArtifact:
        payoff_matrix = np.asarray(payoff_cube.values, dtype=float)
        center_index = payoff_cube.world_ids.index(payoff_cube.center_world_id)
        centered = payoff_matrix - payoff_matrix[center_index]
        global_span_rank = float(np.linalg.matrix_rank(centered))

        local_jacobian = np.asarray(
            [
                [
                    float(record.derivatives.get("x", 0.0)),
                    float(record.derivatives.get("a", 0.0)),
                    float(record.derivatives.get("s", 0.0)),
                    float(record.derivatives.get("tau", 0.0)),
                ]
                for record in jacobian_cube.records
            ],
            dtype=float,
        )
        local_jacobian_rank = float(np.linalg.matrix_rank(local_jacobian))

        greek_matrix = np.asarray(
            [
                [
                    float(record.derivatives.get("x", 0.0)),
                    float(record.derivatives.get("xx", 0.0)),
                    float(record.derivatives.get("a", 0.0)),
                    float(record.derivatives.get("s", 0.0)),
                    float(record.derivatives.get("tau", 0.0)),
                ]
                for record in jacobian_cube.records
            ],
            dtype=float,
        )
        greek_rank = float(np.linalg.matrix_rank(greek_matrix))
        outputs = {
            "snapshot_id": snapshot_id,
            "global_span_rank": global_span_rank,
            "local_jacobian_rank": local_jacobian_rank,
            "greek_rank": greek_rank,
        }
        return BenchmarkArtifact(
            artifact_id=stable_sha256({"snapshot_id": snapshot_id, "benchmark": "rank_stack", "outputs": outputs}),
            benchmark_name="rank_stack",
            outputs=outputs,
        )

    def _friction_benchmark(self, snapshot_id: str) -> BenchmarkArtifact:
        menu = self.optimization_engine.menu
        frictions = []
        for instrument in menu.instruments:
            denom = max(abs(instrument.current_mid), 1.0)
            frictions.append((instrument.entry_cost + instrument.exit_cost_reserve) / denom)
        outputs = {
            "snapshot_id": snapshot_id,
            "mean_relative_friction": float(np.mean(frictions) if frictions else 0.0),
            "max_relative_friction": float(np.max(frictions) if frictions else 0.0),
            "instrument_count": float(len(menu.instruments)),
        }
        return BenchmarkArtifact(
            artifact_id=stable_sha256({"snapshot_id": snapshot_id, "benchmark": "naive_friction", "outputs": outputs}),
            benchmark_name="naive_friction",
            outputs=outputs,
        )

    def _pairwise_proxy_benchmark(
        self,
        snapshot_id: str,
        pairwise: PairwiseMatrixArtifact,
        partition: PartitionArtifact,
    ) -> BenchmarkArtifact:
        feasible_costs = [
            float(value)
            for i, row in enumerate(pairwise.values)
            for j, value in enumerate(row)
            if j > i and value is not None and pairwise.feasibility_mask[i][j]
        ]
        component_counts = [len(components) for components in partition.components_by_budget.values()]
        outputs = {
            "snapshot_id": snapshot_id,
            "median_pairwise_cost": float(np.median(feasible_costs) if feasible_costs else 0.0),
            "mean_pairwise_cost": float(np.mean(feasible_costs) if feasible_costs else 0.0),
            "mean_partition_component_count": float(np.mean(component_counts) if component_counts else 0.0),
        }
        return BenchmarkArtifact(
            artifact_id=stable_sha256({"snapshot_id": snapshot_id, "benchmark": "pairwise_proxy", "outputs": outputs}),
            benchmark_name="pairwise_proxy",
            outputs=outputs,
        )

    def _label_agreement_benchmark(
        self,
        snapshot_id: str,
        cone_records: Mapping[str, ThesisEvaluationRecord],
        no_cone_records: Mapping[str, ThesisEvaluationRecord],
    ) -> BenchmarkArtifact:
        agreement = np.mean(
            [
                1.0 if cone_records[thesis_id].decision.status == no_cone_records[thesis_id].decision.status else 0.0
                for thesis_id in cone_records
            ]
        )
        outputs = {"snapshot_id": snapshot_id, "no_cone_label_agreement": float(agreement)}
        return BenchmarkArtifact(
            artifact_id=stable_sha256({"snapshot_id": snapshot_id, "benchmark": "no_cone_labels", "outputs": outputs}),
            benchmark_name="no_cone_labels",
            outputs=outputs,
        )


class DeterministicRealizedAttributionEngine:
    def __init__(self, coordinate_order: tuple[str, ...] = ("x", "a", "s", "tau")) -> None:
        self.coordinate_order = coordinate_order

    def attribute(
        self,
        from_snapshot: SnapshotBundle,
        to_snapshot: SnapshotBundle,
        record: ThesisEvaluationRecord,
    ) -> AttributionResult:
        move = np.asarray(
            [float(to_snapshot.tensor.chart_point[c]) - float(from_snapshot.tensor.chart_point[c]) for c in self.coordinate_order],
            dtype=float,
        )
        target = np.asarray([float(record.target_direction.get(c, 0.0)) for c in self.coordinate_order], dtype=float)
        target_norm = np.linalg.norm(target)
        if target_norm <= 1.0e-12:
            target = np.asarray([1.0, 0.0, 0.0, 0.0], dtype=float)
            target_norm = 1.0
        target_unit = target / target_norm

        jacobian_by_instrument = {
            entry.instrument_id: entry.derivatives
            for entry in from_snapshot.jacobian_cube.records
        }
        exposure = np.zeros(len(self.coordinate_order), dtype=float)
        for instrument_id, weight in record.result.portfolio_weights.items():
            jac = jacobian_by_instrument.get(instrument_id, {})
            exposure += float(weight) * np.asarray(
                [float(jac.get(coordinate, 0.0)) for coordinate in self.coordinate_order],
                dtype=float,
            )

        nuisance_basis = np.asarray(
            [
                [float(basis.get(coordinate, 0.0)) for coordinate in self.coordinate_order]
                for basis in record.evaluation_nuisance_basis
            ],
            dtype=float,
        )
        nuisance_orth = self._orthogonal_nuisance_basis(target_unit, nuisance_basis)

        target_move = float(np.dot(move, target_unit)) * target_unit
        nuisance_move = np.zeros_like(move)
        if nuisance_orth.size:
            nuisance_move = nuisance_orth.T @ (nuisance_orth @ move)
        residual_move = move - target_move - nuisance_move

        target_pnl = float(np.dot(exposure, target_move))
        nuisance_pnl = float(np.dot(exposure, nuisance_move))
        residual_pnl = float(np.dot(exposure, residual_move))
        contamination_ratio = abs(nuisance_pnl) / max(abs(target_pnl), 1.0e-8)

        return AttributionResult(
            thesis_id=record.definition.thesis_id,
            target_pnl=target_pnl,
            nuisance_pnl=nuisance_pnl,
            residual_pnl=residual_pnl,
            contamination_ratio=float(contamination_ratio),
        )

    @staticmethod
    def _orthogonal_nuisance_basis(target_unit: np.ndarray, nuisance_basis: np.ndarray) -> np.ndarray:
        if nuisance_basis.size == 0:
            return np.zeros((0, len(target_unit)), dtype=float)
        residual_rows = []
        for row in nuisance_basis:
            residual = row - float(np.dot(row, target_unit)) * target_unit
            if np.linalg.norm(residual) > 1.0e-10:
                residual_rows.append(residual)
        if not residual_rows:
            return np.zeros((0, len(target_unit)), dtype=float)
        q, _ = np.linalg.qr(np.asarray(residual_rows, dtype=float).T)
        return q.T


class DeterministicMatchedDateEngine:
    def __init__(self, min_menu_jaccard: float = 0.95) -> None:
        self.min_menu_jaccard = min_menu_jaccard

    def match(
        self,
        snapshots: Iterable[SnapshotBundle],
        rank_by_snapshot: Mapping[str, BenchmarkArtifact],
    ) -> tuple[MatchedDatePairArtifact, ...]:
        ordered_snapshots = tuple(sorted(snapshots, key=lambda snapshot: (snapshot.snapshot_ts, snapshot.snapshot_id)))
        pairs: list[MatchedDatePairArtifact] = []

        for left, right in combinations(ordered_snapshots, 2):
            left_rank = rank_by_snapshot[left.snapshot_id]
            right_rank = rank_by_snapshot[right.snapshot_id]
            menu_jaccard = self._menu_jaccard(left.menu_instrument_ids, right.menu_instrument_ids)
            if menu_jaccard < self.min_menu_jaccard:
                continue
            if not self._flat_rank(left_rank, right_rank):
                continue

            ewr_score, ewr_details = self._ewr_divergence(left, right)
            benchmark_score, benchmark_details = self._benchmark_divergence(left, right)
            outputs = {
                "menu_jaccard": menu_jaccard,
                "divergent_thesis_id": ewr_details["divergent_thesis_id"],
                "label_flip_count": ewr_details["label_flip_count"],
                "max_cost_log_ratio": ewr_details["max_cost_log_ratio"],
                "tail_eigen_log_ratio": ewr_details["tail_eigen_log_ratio"],
                "partition_topology_distance": ewr_details["partition_topology_distance"],
                "benchmark_divergent_thesis_id": benchmark_details["divergent_thesis_id"],
            }
            pairs.append(
                MatchedDatePairArtifact(
                    artifact_id=stable_sha256({"left": left.snapshot_id, "right": right.snapshot_id, "outputs": outputs}),
                    left_snapshot_id=left.snapshot_id,
                    right_snapshot_id=right.snapshot_id,
                    menu_jaccard=menu_jaccard,
                    global_span_rank_left=float(left_rank.outputs["global_span_rank"]),
                    global_span_rank_right=float(right_rank.outputs["global_span_rank"]),
                    jacobian_rank_left=float(left_rank.outputs["local_jacobian_rank"]),
                    jacobian_rank_right=float(right_rank.outputs["local_jacobian_rank"]),
                    greek_rank_left=float(left_rank.outputs["greek_rank"]),
                    greek_rank_right=float(right_rank.outputs["greek_rank"]),
                    ewr_divergence_score=ewr_score,
                    benchmark_divergence_score=benchmark_score,
                    outputs=outputs,
                )
            )

        return tuple(
            sorted(
                pairs,
                key=lambda pair: (
                    -pair.menu_jaccard,
                    -pair.ewr_divergence_score,
                    pair.left_snapshot_id,
                    pair.right_snapshot_id,
                ),
            )
        )

    @staticmethod
    def _menu_jaccard(left: tuple[str, ...], right: tuple[str, ...]) -> float:
        left_set = set(left)
        right_set = set(right)
        denom = len(left_set | right_set)
        return float(len(left_set & right_set) / denom) if denom else 1.0

    @staticmethod
    def _flat_rank(left: BenchmarkArtifact, right: BenchmarkArtifact) -> bool:
        return (
            float(left.outputs["global_span_rank"]) == float(right.outputs["global_span_rank"])
            and float(left.outputs["local_jacobian_rank"]) == float(right.outputs["local_jacobian_rank"])
            and float(left.outputs["greek_rank"]) == float(right.outputs["greek_rank"])
        )

    def _ewr_divergence(
        self,
        left: SnapshotBundle,
        right: SnapshotBundle,
    ) -> tuple[float, dict[str, float | str]]:
        per_thesis_scores = []
        label_flip_count = 0.0
        for thesis_id in left.thesis_records:
            left_record = left.thesis_records[thesis_id]
            right_record = right.thesis_records[thesis_id]
            left_cost = max(float(left_record.result.objective_value or 0.0), 1.0e-8)
            right_cost = max(float(right_record.result.objective_value or 0.0), 1.0e-8)
            cost_log_ratio = abs(log(left_cost / right_cost))
            label_flip = 1.0 if left_record.decision.status != right_record.decision.status else 0.0
            contamination_log_ratio = abs(
                log(
                    max(float(left_record.contamination_score or 0.0), 1.0e-8)
                    / max(float(right_record.contamination_score or 0.0), 1.0e-8)
                )
            )
            score = cost_log_ratio + label_flip + 0.35 * contamination_log_ratio
            label_flip_count += label_flip
            per_thesis_scores.append((score, thesis_id, cost_log_ratio))

        best_score, best_thesis_id, best_cost_log_ratio = max(per_thesis_scores, default=(0.0, "", 0.0))
        tail_eigen_log_ratio = abs(
            log(max(self._tensor_tail(left.tensor), 1.0e-8) / max(self._tensor_tail(right.tensor), 1.0e-8))
        )
        partition_topology_distance = self._partition_distance(left.partition, right.partition)
        total_score = float(best_score + 0.35 * tail_eigen_log_ratio + 0.35 * partition_topology_distance)
        details = {
            "divergent_thesis_id": best_thesis_id,
            "label_flip_count": float(label_flip_count),
            "max_cost_log_ratio": float(best_cost_log_ratio),
            "tail_eigen_log_ratio": float(tail_eigen_log_ratio),
            "partition_topology_distance": float(partition_topology_distance),
        }
        return total_score, details

    def _benchmark_divergence(
        self,
        left: SnapshotBundle,
        right: SnapshotBundle,
    ) -> tuple[float, dict[str, float | str]]:
        per_thesis_scores = []
        for thesis_id in left.no_cone_records:
            left_record = left.no_cone_records[thesis_id]
            right_record = right.no_cone_records[thesis_id]
            left_cost = max(float(left_record.result.objective_value or 0.0), 1.0e-8)
            right_cost = max(float(right_record.result.objective_value or 0.0), 1.0e-8)
            cost_log_ratio = abs(log(left_cost / right_cost))
            label_flip = 1.0 if left_record.decision.status != right_record.decision.status else 0.0
            # Benchmark divergence is measured in thesis-governance space, not raw cost motion alone.
            score = label_flip + 0.10 * cost_log_ratio
            per_thesis_scores.append((score, thesis_id))
        best_score, best_thesis_id = max(per_thesis_scores, default=(0.0, ""))
        return float(best_score), {"divergent_thesis_id": best_thesis_id}

    @staticmethod
    def _partition_distance(left: PartitionArtifact, right: PartitionArtifact) -> float:
        budgets = tuple(sorted(set(left.components_by_budget) & set(right.components_by_budget)))
        if not budgets:
            return 0.0
        distances = []
        for budget in budgets:
            left_counts = sorted(len(component) for component in left.components_by_budget[budget])
            right_counts = sorted(len(component) for component in right.components_by_budget[budget])
            width = max(len(left_counts), len(right_counts))
            left_padded = left_counts + [0] * (width - len(left_counts))
            right_padded = right_counts + [0] * (width - len(right_counts))
            denom = max(sum(left_padded), sum(right_padded), 1)
            distances.append(sum(abs(left_count - right_count) for left_count, right_count in zip(left_padded, right_padded, strict=True)) / denom)
        return float(np.mean(distances))

    @staticmethod
    def _tensor_tail(tensor: TensorArtifact) -> float:
        positive = [float(value) for value in tensor.eigenvalues if float(value) > 1.0e-10]
        return float(min(positive)) if positive else 0.0


class DeterministicFalsificationEngine:
    def __init__(
        self,
        min_ewr_divergence: float = 0.75,
        min_excess_divergence: float = 0.25,
        min_chart_label_agreement: float = 0.90,
        max_chart_partition_edit_distance: float = 0.10,
        max_quote_pairwise_cv: float = 0.20,
        max_duplication_rel_error: float = 1.0e-6,
        min_contamination_improvement: float = 0.05,
    ) -> None:
        self.min_ewr_divergence = min_ewr_divergence
        self.min_excess_divergence = min_excess_divergence
        self.min_chart_label_agreement = min_chart_label_agreement
        self.max_chart_partition_edit_distance = max_chart_partition_edit_distance
        self.max_quote_pairwise_cv = max_quote_pairwise_cv
        self.max_duplication_rel_error = max_duplication_rel_error
        self.min_contamination_improvement = min_contamination_improvement

    def evaluate(
        self,
        pairs: tuple[MatchedDatePairArtifact, ...],
        snapshots: tuple[SnapshotBundle, ...],
        attribution_pairs: Mapping[tuple[str, str, str], tuple[AttributionResult, AttributionResult]],
        stability_by_snapshot: Mapping[str, StabilityEvidence] | None = None,
    ) -> tuple[FailureArtifact, ...]:
        stability_by_snapshot = dict(stability_by_snapshot or {})
        failures: list[FailureArtifact] = []
        pair_ids = tuple(pair.artifact_id for pair in pairs)
        snapshot_ids = tuple(snapshot.snapshot_id for snapshot in snapshots)
        snapshot_artifact_ids = tuple(snapshot.artifact_id for snapshot in snapshots)

        max_ewr_divergence = float(max((pair.ewr_divergence_score for pair in pairs), default=0.0))
        max_excess_divergence = float(
            max((pair.ewr_divergence_score - pair.benchmark_divergence_score for pair in pairs), default=0.0)
        )
        label_flip_count = float(max((float(pair.outputs.get("label_flip_count", 0.0)) for pair in pairs), default=0.0))

        improvements = [
            float(1.0 - abs(cone.nuisance_pnl) / max(abs(no_cone.nuisance_pnl), 1.0e-8))
            for cone, no_cone in attribution_pairs.values()
            if np.isfinite(cone.nuisance_pnl) and np.isfinite(no_cone.nuisance_pnl)
            and max(abs(no_cone.nuisance_pnl), abs(cone.nuisance_pnl)) > 1.0e-8
        ]
        mean_improvement = float(np.mean(improvements)) if improvements else 0.0
        improvement_hit_rate = float(np.mean([1.0 if value > self.min_contamination_improvement else 0.0 for value in improvements])) if improvements else 0.0

        missing_stability = [snapshot_id for snapshot_id in snapshot_ids if snapshot_id not in stability_by_snapshot]
        min_chart_agreement = min(
            (evidence.chart_label_agreement for evidence in stability_by_snapshot.values()),
            default=0.0,
        )
        max_chart_distance = max(
            (evidence.chart_partition_edit_distance for evidence in stability_by_snapshot.values()),
            default=np.inf,
        )
        max_quote_cv = max(
            (evidence.quote_pairwise_cv for evidence in stability_by_snapshot.values()),
            default=np.inf,
        )
        max_duplication_error = max(
            (evidence.duplication_cost_rel_error for evidence in stability_by_snapshot.values()),
            default=np.inf,
        )

        failure_state_suppression = self._failure_state_suppression(snapshots)

        rule_results = {
            "benchmark_equivalence": {
                "triggered": bool(pairs) and max_excess_divergence < self.min_excess_divergence,
                "metric": max_excess_divergence,
                "threshold": self.min_excess_divergence,
                "message": "benchmark stack matches EWR too closely to justify a new primitive",
            },
            "no_flat_rank_divergence": {
                "triggered": (not pairs) or (max_ewr_divergence < self.min_ewr_divergence) or (label_flip_count < 1.0),
                "metric": max_ewr_divergence,
                "threshold": self.min_ewr_divergence,
                "message": "flat classical-rank dates do not show material EWR movement and thesis-label divergence",
            },
            "chart_instability": {
                "triggered": bool(missing_stability)
                or min_chart_agreement < self.min_chart_label_agreement
                or max_chart_distance > self.max_chart_partition_edit_distance,
                "metric": min_chart_agreement if not missing_stability else 0.0,
                "threshold": self.min_chart_label_agreement,
                "message": (
                    f"chart stability evidence missing for {','.join(missing_stability)}"
                    if missing_stability
                    else "chart perturbations destabilize labels or partition topology"
                ),
            },
            "quote_instability": {
                "triggered": bool(missing_stability) or max_quote_cv > self.max_quote_pairwise_cv,
                "metric": 0.0 if missing_stability else max_quote_cv,
                "threshold": self.max_quote_pairwise_cv,
                "message": "one-tick quote perturbations move key pairwise costs too much",
            },
            "contamination_cap_failure": {
                "triggered": (not improvements)
                or mean_improvement < self.min_contamination_improvement
                or improvement_hit_rate < 0.50,
                "metric": mean_improvement,
                "threshold": self.min_contamination_improvement,
                "message": "contamination-constrained portfolios do not improve realized nuisance control enough",
            },
            "duplication_invariance_failure": {
                "triggered": bool(missing_stability) or max_duplication_error > self.max_duplication_rel_error,
                "metric": 0.0 if missing_stability else max_duplication_error,
                "threshold": self.max_duplication_rel_error,
                "message": "duplicating economically collinear contracts changes materially relevant results",
            },
            "failure_state_suppression": {
                "triggered": failure_state_suppression,
                "metric": 1.0 if failure_state_suppression else 0.0,
                "threshold": 0.0,
                "message": "friendly thesis outputs were emitted where first-class failure states were required",
            },
        }

        for rule in RULES:
            result = rule_results[rule.rule_id]
            failures.append(
                FailureArtifact(
                    artifact_id=stable_sha256(
                        {
                            "rule_id": rule.rule_id,
                            "triggered": result["triggered"],
                            "metric": result["metric"],
                            "threshold": result["threshold"],
                            "snapshots": snapshot_artifact_ids,
                            "pairs": pair_ids,
                        }
                    ),
                    rule_id=rule.rule_id,
                    severity=rule.severity,
                    triggered=bool(result["triggered"]),
                    metric_value=float(result["metric"]),
                    threshold_value=float(result["threshold"]),
                    message=str(result["message"]),
                    source_artifact_ids=pair_ids + snapshot_artifact_ids,
                )
            )

        return tuple(failures)

    @staticmethod
    def _failure_state_suppression(snapshots: tuple[SnapshotBundle, ...]) -> bool:
        for snapshot in snapshots:
            if not snapshot.tensor.identified:
                if any(record.decision.status != ArtifactStatus.UNIDENTIFIED for record in snapshot.thesis_records.values()):
                    return True
            for record in snapshot.thesis_records.values():
                if (not record.result.feasible or record.result.objective_value is None) and record.decision.status in {
                    ArtifactStatus.ACCEPT,
                    ArtifactStatus.REROUTE,
                }:
                    return True
        return False


class DeterministicFlagshipStudyEngine:
    def __init__(
        self,
        matched_date_engine: DeterministicMatchedDateEngine | None = None,
        attribution_engine: DeterministicRealizedAttributionEngine | None = None,
        falsification_engine: DeterministicFalsificationEngine | None = None,
    ) -> None:
        self.matched_date_engine = matched_date_engine or DeterministicMatchedDateEngine()
        self.attribution_engine = attribution_engine or DeterministicRealizedAttributionEngine()
        self.falsification_engine = falsification_engine or DeterministicFalsificationEngine()

    def run(
        self,
        snapshots: tuple[SnapshotBundle, ...],
        benchmark_artifacts: tuple[BenchmarkArtifact, ...],
        stability_by_snapshot: Mapping[str, StabilityEvidence] | None = None,
    ) -> FlagshipStudyArtifact:
        rank_by_snapshot = {
            str(artifact.outputs["snapshot_id"]): artifact
            for artifact in benchmark_artifacts
            if artifact.benchmark_name == "rank_stack"
        }
        matched_pairs = self.matched_date_engine.match(snapshots, rank_by_snapshot)

        attribution_pairs: dict[tuple[str, str, str], tuple[AttributionResult, AttributionResult]] = {}
        snapshot_by_id = {snapshot.snapshot_id: snapshot for snapshot in snapshots}
        for pair in matched_pairs:
            left = snapshot_by_id[pair.left_snapshot_id]
            right = snapshot_by_id[pair.right_snapshot_id]
            for thesis_id, record in left.thesis_records.items():
                no_cone_record = left.no_cone_records[thesis_id]
                cone_attr = self.attribution_engine.attribute(left, right, record)
                no_cone_attr = self.attribution_engine.attribute(left, right, no_cone_record)
                attribution_pairs[(left.snapshot_id, right.snapshot_id, thesis_id)] = (cone_attr, no_cone_attr)

        failures = self.falsification_engine.evaluate(
            pairs=matched_pairs,
            snapshots=snapshots,
            attribution_pairs=attribution_pairs,
            stability_by_snapshot=stability_by_snapshot,
        )
        pass_flag = not any(failure.triggered and failure.severity == Severity.HARD_KILL for failure in failures)

        contamination_improvements = [
            float(1.0 - abs(cone.nuisance_pnl) / max(abs(no_cone.nuisance_pnl), 1.0e-8))
            for cone, no_cone in attribution_pairs.values()
            if np.isfinite(cone.nuisance_pnl) and np.isfinite(no_cone.nuisance_pnl)
            and max(abs(no_cone.nuisance_pnl), abs(cone.nuisance_pnl)) > 1.0e-8
        ]
        summary_metrics = {
            "matched_pair_count": float(len(matched_pairs)),
            "max_ewr_divergence": float(max((pair.ewr_divergence_score for pair in matched_pairs), default=0.0)),
            "max_benchmark_divergence": float(max((pair.benchmark_divergence_score for pair in matched_pairs), default=0.0)),
            "max_excess_divergence": float(
                max((pair.ewr_divergence_score - pair.benchmark_divergence_score for pair in matched_pairs), default=0.0)
            ),
            "mean_contamination_improvement": float(np.mean(contamination_improvements) if contamination_improvements else 0.0),
            "hard_fail_count": float(sum(1 for failure in failures if failure.triggered and failure.severity == Severity.HARD_KILL)),
        }
        payload = {
            "snapshot_ids": [snapshot.snapshot_id for snapshot in snapshots],
            "matched_pairs": [pair.artifact_id for pair in matched_pairs],
            "benchmark_artifacts": [artifact.artifact_id for artifact in benchmark_artifacts],
            "failures": [failure.artifact_id for failure in failures],
            "summary_metrics": summary_metrics,
            "pass_flag": pass_flag,
        }
        return FlagshipStudyArtifact(
            artifact_id=stable_sha256(payload),
            snapshot_ids=tuple(snapshot.snapshot_id for snapshot in snapshots),
            matched_pairs=matched_pairs,
            benchmark_artifacts=benchmark_artifacts,
            failure_artifacts=failures,
            pass_flag=pass_flag,
            summary_metrics=summary_metrics,
        )
