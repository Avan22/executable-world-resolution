from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from ewr.config import load_yaml
from ewr.contracts.artifacts import (
    BenchmarkArtifact,
    FlagshipStudyArtifact,
    JacobianCubeArtifact,
    MenuExpansionStudyArtifact,
    MemoArtifact,
    PairwiseMatrixArtifact,
    PartitionArtifact,
    PayoffCubeArtifact,
    StudyExportArtifact,
    TensorArtifact,
)
from ewr.contracts.common import ArtifactStatus, Diagnostics
from ewr.contracts.market_data import (
    FutureQuote,
    OptionNormalizedQuote,
    OptionRawQuote,
    SurfaceFitRecord,
)
from ewr.contracts.optimization import ConstraintSet, MenuInstrument, MenuManifest, OptimizationResult
from ewr.contracts.study import HistoricalSnapshotInput, HistoricalStudyManifest
from ewr.contracts.thesis import ThesisDecision, ThesisDefinition
from ewr.contracts.world import ChartPoint, CompletedSurfaceNode, JacobianRecord, QuantileChartPoint, WorldNode
from ewr.registry.hash_utils import stable_sha256
from ewr.registry.manifest import RunIdentity
from ewr.registry.store import JSONArtifactStore
from ewr.services.empirical import (
    DeterministicBenchmarkEngine,
    DeterministicFlagshipStudyEngine,
    SnapshotBundle,
    StabilityEvidence,
    ThesisEvaluationRecord,
)
from ewr.services.menu_expansion import DeterministicMenuExpansionEngine
from ewr.services.memo import InstitutionalMemoBuilder
from ewr.services.normalization import NormalizationPolicy, QuoteNormalizer
from ewr.services.optimization import DeterministicLPOptimizationEngine
from ewr.services.payoff_cube import DeterministicPayoffCubeBuilder
from ewr.services.surface_world import DeterministicSurfaceWorldEngine
from ewr.services.tensor_partition import DeterministicTensorPartitionEngine
from ewr.services.thesis import CanonicalThesisService, ThesisContext
from ewr.services.empirical import DeterministicMatchedDateEngine
from ewr.services.capital_constraints import StaticConstraintEngine
from ewr.services.menu_compiler import DeterministicMenuCompiler
from ewr.services.thesis import canonical_thesis_library


PAYOFF_ENGINE_VERSION = "ewr-payoff-v1"


@dataclass(frozen=True)
class PersistedSnapshotContext:
    run_identity: RunIdentity
    snapshot_bundle: SnapshotBundle
    benchmark_artifacts: tuple[BenchmarkArtifact, ...]
    stability_evidence: StabilityEvidence
    memo: MemoArtifact
    menu: MenuManifest
    constraints: ConstraintSet
    world_nodes: tuple[WorldNode, ...]
    surface_fit: SurfaceFitRecord
    completed_surfaces: tuple[CompletedSurfaceNode, ...]
    normalized_quotes: tuple[OptionNormalizedQuote, ...]
    future_quotes: tuple[FutureQuote, ...]


class DeterministicSnapshotStabilityEngine:
    def __init__(self, primary_budget: float, budgets: tuple[float, ...]) -> None:
        self.primary_budget = primary_budget
        self.budgets = budgets

    def evaluate(
        self,
        surface_engine: DeterministicSurfaceWorldEngine,
        fit: SurfaceFitRecord,
        local_world_nodes: tuple[WorldNode, ...],
        menu: MenuManifest,
        constraints: ConstraintSet,
        payoff_cube: PayoffCubeArtifact,
        jacobian_cube: JacobianCubeArtifact,
        pairwise: PairwiseMatrixArtifact,
        partition: PartitionArtifact,
        tensor: TensorArtifact,
        normalized_quotes: tuple[OptionNormalizedQuote, ...],
        future_quotes: tuple[FutureQuote, ...],
        baseline_bundle: SnapshotBundle,
    ) -> StabilityEvidence:
        perturbed_nodes = self._scale_local_nodes(local_world_nodes, scale=1.02)
        completed = tuple(surface_engine.complete_surface(node) for node in perturbed_nodes)
        payoff_builder = DeterministicPayoffCubeBuilder(horizon_trading_days=5, fit=fit)
        perturbed_payoff = payoff_builder.build(menu, perturbed_nodes, completed)
        perturbed_jacobian = payoff_builder.build_local_jacobian(perturbed_payoff, perturbed_nodes)
        perturbed_opt = DeterministicLPOptimizationEngine(
            menu=menu,
            constraints=constraints,
            payoff_cube=perturbed_payoff,
            jacobian_cube=perturbed_jacobian,
            world_nodes=perturbed_nodes,
            horizon_trading_days=5,
        )
        perturbed_pairwise = perturbed_opt.build_pairwise_matrix_artifact(threshold_unit=1000.0)
        perturbed_tensor, perturbed_partition = self._tensor_and_partition(
            chart_point={
                "x": fit.parameter_blob["center_x"],
                "a": fit.parameter_blob["center_a"],
                "s": fit.parameter_blob["center_s"],
                "tau": fit.parameter_blob["center_tau"],
            },
            menu=menu,
            constraints=constraints,
            jacobian_cube=perturbed_jacobian,
            pairwise=perturbed_pairwise,
        )
        perturbed_decisions = CanonicalThesisService(
            ThesisContext(world_nodes=perturbed_nodes, tensor=perturbed_tensor, constraints=constraints)
        ).evaluate_library(
            optimization_engine=perturbed_opt,
            menu_manifest_id=menu.manifest_id,
            primary_budget=self.primary_budget,
            threshold_unit=1.0,
        )
        baseline_status = {
            record.definition.thesis_id: record.decision.status
            for record in baseline_bundle.thesis_records.values()
        }
        perturbed_status = {decision.thesis_id: decision.status for decision in perturbed_decisions}
        chart_label_agreement = float(
            np.mean(
                [
                    1.0 if baseline_status[thesis_id] == perturbed_status[thesis_id] else 0.0
                    for thesis_id in baseline_status
                ]
            )
        )

        quote_pairwise_cv = self._quote_instability_cv(
            normalized_quotes=normalized_quotes,
            future_quotes=future_quotes,
            menu=menu,
            constraints=constraints,
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            local_world_nodes=local_world_nodes,
            pairwise=pairwise,
        )
        duplication_rel_error = self._duplication_rel_error(
            menu=menu,
            constraints=constraints,
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            local_world_nodes=local_world_nodes,
        )

        return StabilityEvidence(
            snapshot_id=baseline_bundle.snapshot_id,
            chart_label_agreement=chart_label_agreement,
            chart_partition_edit_distance=self._partition_distance(partition, perturbed_partition),
            quote_pairwise_cv=quote_pairwise_cv,
            duplication_cost_rel_error=duplication_rel_error,
        )

    def _quote_instability_cv(
        self,
        normalized_quotes: tuple[OptionNormalizedQuote, ...],
        future_quotes: tuple[FutureQuote, ...],
        menu: MenuManifest,
        constraints: ConstraintSet,
        payoff_cube: PayoffCubeArtifact,
        jacobian_cube: JacobianCubeArtifact,
        local_world_nodes: tuple[WorldNode, ...],
        pairwise: PairwiseMatrixArtifact,
    ) -> float:
        tick = 0.01
        perturbed_quotes = tuple(
            replace(
                quote,
                bid=max(quote.bid - tick, 0.01),
                ask=quote.ask + tick,
                mid=(max(quote.bid - tick, 0.01) + quote.ask + tick) / 2.0,
                width=(quote.ask + tick) - max(quote.bid - tick, 0.01),
                width_pct_mid=((quote.ask + tick) - max(quote.bid - tick, 0.01))
                / max((max(quote.bid - tick, 0.01) + quote.ask + tick) / 2.0, 1.0e-8),
            )
            for quote in normalized_quotes
        )
        compiler = DeterministicMenuCompiler(market=menu.market, chart_version=menu.chart_version)
        perturbed_menu = compiler.compile_menu(perturbed_quotes, future_quotes)
        perturbed_constraints = constraints
        perturbed_payoff = self._subset_payoff(payoff_cube, tuple(instrument.instrument_id for instrument in perturbed_menu.instruments))
        perturbed_jacobian = self._subset_jacobian(jacobian_cube, tuple(instrument.instrument_id for instrument in perturbed_menu.instruments))
        perturbed_opt = DeterministicLPOptimizationEngine(
            menu=perturbed_menu,
            constraints=perturbed_constraints,
            payoff_cube=perturbed_payoff,
            jacobian_cube=perturbed_jacobian,
            world_nodes=local_world_nodes,
            horizon_trading_days=5,
        )
        perturbed_pairwise = perturbed_opt.build_pairwise_matrix_artifact(threshold_unit=1000.0)
        shared_costs = []
        for i, row in enumerate(pairwise.values):
            for j, value in enumerate(row):
                if j <= i or value is None:
                    continue
                other = perturbed_pairwise.values[i][j]
                if other is None:
                    continue
                shared_costs.append((float(value), float(other)))
        if not shared_costs:
            return float("inf")
        means = [(left + right) / 2.0 for left, right in shared_costs]
        stds = [abs(left - right) / 2.0 for left, right in shared_costs]
        cvs = [std / max(abs(mean), 1.0) for mean, std in zip(means, stds, strict=True)]
        return float(max(cvs))

    def _duplication_rel_error(
        self,
        menu: MenuManifest,
        constraints: ConstraintSet,
        payoff_cube: PayoffCubeArtifact,
        jacobian_cube: JacobianCubeArtifact,
        local_world_nodes: tuple[WorldNode, ...],
    ) -> float:
        if not menu.instruments:
            return float("inf")
        duplicated_instrument = replace(menu.instruments[0], instrument_id=f"{menu.instruments[0].instrument_id}:dupcheck")
        duplicated_menu = MenuManifest(
            manifest_id=f"{menu.manifest_id}:dupcheck",
            market=menu.market,
            snapshot_ts=menu.snapshot_ts,
            chart_version=menu.chart_version,
            instruments=tuple(list(menu.instruments) + [duplicated_instrument]),
            dropped_instruments=menu.dropped_instruments,
        )
        duplicate_row_index = payoff_cube.instrument_ids.index(menu.instruments[0].instrument_id)
        duplicated_payoff = PayoffCubeArtifact(
            artifact_id=f"{payoff_cube.artifact_id}:dupcheck",
            world_ids=payoff_cube.world_ids,
            instrument_ids=tuple(list(payoff_cube.instrument_ids) + [duplicated_instrument.instrument_id]),
            values=tuple(tuple(list(row) + [row[duplicate_row_index]]) for row in payoff_cube.values),
            center_world_id=payoff_cube.center_world_id,
        )
        original_record = next(record for record in jacobian_cube.records if record.instrument_id == menu.instruments[0].instrument_id)
        duplicated_jacobian = JacobianCubeArtifact(
            artifact_id=f"{jacobian_cube.artifact_id}:dupcheck",
            center_world_id=jacobian_cube.center_world_id,
            records=tuple(list(jacobian_cube.records) + [replace(original_record, instrument_id=duplicated_instrument.instrument_id)]),
        )
        base_engine = DeterministicLPOptimizationEngine(
            menu=menu,
            constraints=constraints,
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            world_nodes=local_world_nodes,
            horizon_trading_days=5,
        )
        duplicate_engine = DeterministicLPOptimizationEngine(
            menu=duplicated_menu,
            constraints=constraints,
            payoff_cube=duplicated_payoff,
            jacobian_cube=duplicated_jacobian,
            world_nodes=local_world_nodes,
            horizon_trading_days=5,
        )
        base_pairwise = base_engine.build_pairwise_matrix_artifact(threshold_unit=1000.0)
        duplicated_pairwise = duplicate_engine.build_pairwise_matrix_artifact(threshold_unit=1000.0)
        base_cost = self._mean_pairwise_cost(base_pairwise)
        dup_cost = self._mean_pairwise_cost(duplicated_pairwise)
        return float(abs(base_cost - dup_cost) / max(abs(base_cost), 1.0))

    def _tensor_and_partition(
        self,
        chart_point: Mapping[str, float],
        menu: MenuManifest,
        constraints: ConstraintSet,
        jacobian_cube: JacobianCubeArtifact,
        pairwise: PairwiseMatrixArtifact,
    ) -> tuple[TensorArtifact, PartitionArtifact]:
        cost_map = {
            instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve
            for instrument in menu.instruments
        }
        jacobian_map = {record.instrument_id: record.derivatives for record in jacobian_cube.records}
        engine = DeterministicTensorPartitionEngine(
            chart_point=chart_point,
            jacobian_by_instrument=jacobian_map,
            cost_by_instrument=cost_map,
            budgets=constraints.budget_ladder[:2],
        )
        tensor = engine.build_tensor()
        partition = engine.build_partition(pairwise)
        return tensor, partition

    @staticmethod
    def _scale_local_nodes(local_world_nodes: tuple[WorldNode, ...], scale: float) -> tuple[WorldNode, ...]:
        center = next(node for node in local_world_nodes if node.metadata.get("axis") == "center")
        scaled_nodes = []
        for node in local_world_nodes:
            if node.node_id == center.node_id:
                scaled_nodes.append(node)
                continue
            scaled_nodes.append(
                replace(
                    node,
                    node_id=f"{node.node_id}:stability:{scale:.2f}",
                    chart_point=ChartPoint(
                        x=center.chart_point.x + scale * (node.chart_point.x - center.chart_point.x),
                        a=center.chart_point.a + scale * (node.chart_point.a - center.chart_point.a),
                        s=center.chart_point.s + scale * (node.chart_point.s - center.chart_point.s),
                        tau=center.chart_point.tau + scale * (node.chart_point.tau - center.chart_point.tau),
                    ),
                    construction_method=f"{node.construction_method}:scaled",
                )
            )
        return tuple(scaled_nodes)

    @staticmethod
    def _subset_payoff(payoff_cube: PayoffCubeArtifact, instrument_ids: tuple[str, ...]) -> PayoffCubeArtifact:
        indices = {instrument_id: idx for idx, instrument_id in enumerate(payoff_cube.instrument_ids)}
        selected = [indices[instrument_id] for instrument_id in instrument_ids if instrument_id in indices]
        values = tuple(tuple(float(row[idx]) for idx in selected) for row in payoff_cube.values)
        return PayoffCubeArtifact(
            artifact_id=stable_sha256({"parent": payoff_cube.artifact_id, "instrument_ids": instrument_ids, "values": values}),
            world_ids=payoff_cube.world_ids,
            instrument_ids=tuple(instrument_ids),
            values=values,
            center_world_id=payoff_cube.center_world_id,
        )

    @staticmethod
    def _subset_jacobian(jacobian_cube: JacobianCubeArtifact, instrument_ids: tuple[str, ...]) -> JacobianCubeArtifact:
        records = tuple(record for record in jacobian_cube.records if record.instrument_id in set(instrument_ids))
        return JacobianCubeArtifact(
            artifact_id=stable_sha256(
                {"parent": jacobian_cube.artifact_id, "instrument_ids": instrument_ids, "record_count": len(records)}
            ),
            center_world_id=jacobian_cube.center_world_id,
            records=records,
        )

    @staticmethod
    def _partition_distance(left: PartitionArtifact, right: PartitionArtifact) -> float:
        return DeterministicMatchedDateEngine._partition_distance(left, right)

    @staticmethod
    def _mean_pairwise_cost(pairwise: PairwiseMatrixArtifact) -> float:
        costs = [
            float(value)
            for i, row in enumerate(pairwise.values)
            for j, value in enumerate(row)
            if j > i and value is not None and pairwise.feasibility_mask[i][j]
        ]
        return float(np.mean(costs) if costs else 0.0)


class DeterministicJournalExportBuilder:
    def __init__(self, store: JSONArtifactStore) -> None:
        self.store = store

    def build(
        self,
        study_id: str,
        flagship: FlagshipStudyArtifact,
        snapshot_contexts: tuple[PersistedSnapshotContext, ...],
    ) -> StudyExportArtifact:
        snapshot_memo_paths: dict[str, str] = {}
        for context in snapshot_contexts:
            memo_path = f"studies/{study_id}/exports/memos/{context.snapshot_bundle.snapshot_id}.md"
            self.store.write_text(memo_path, self._snapshot_memo_text(context))
            snapshot_memo_paths[context.snapshot_bundle.snapshot_id] = str(self.store.resolve(memo_path))

        summary_path = f"studies/{study_id}/exports/study_summary.md"
        failure_path = f"studies/{study_id}/exports/failure_appendix.md"
        self.store.write_text(summary_path, self._summary_text(study_id, flagship))
        self.store.write_text(failure_path, self._failure_appendix_text(flagship))

        payload = {
            "study_id": study_id,
            "flagship_artifact_id": flagship.artifact_id,
            "snapshot_ids": list(flagship.snapshot_ids),
            "summary_markdown_path": str(self.store.resolve(summary_path)),
            "failure_appendix_markdown_path": str(self.store.resolve(failure_path)),
            "snapshot_memo_paths": snapshot_memo_paths,
        }
        return StudyExportArtifact(
            artifact_id=stable_sha256(payload),
            study_id=study_id,
            flagship_artifact_id=flagship.artifact_id,
            snapshot_ids=flagship.snapshot_ids,
            summary_markdown_path=str(self.store.resolve(summary_path)),
            failure_appendix_markdown_path=str(self.store.resolve(failure_path)),
            snapshot_memo_paths=snapshot_memo_paths,
            outputs={
                "matched_pair_count": float(len(flagship.matched_pairs)),
                "hard_fail_count": float(sum(1 for artifact in flagship.failure_artifacts if artifact.triggered)),
            },
        )

    @staticmethod
    def _snapshot_memo_text(context: PersistedSnapshotContext) -> str:
        lines = [
            f"# {context.memo.headline}",
            "",
            f"Snapshot: {context.snapshot_bundle.snapshot_id}",
            f"Timestamp: {context.memo.snapshot_ts}",
            f"Market: {context.memo.market}",
            "",
            "## Key Findings",
        ]
        lines.extend(f"- {finding}" for finding in context.memo.key_findings)
        lines.extend(["", "## Thesis Decisions"])
        for decision in context.memo.thesis_decisions:
            lines.append(
                f"- {decision.thesis_id}: {decision.status.value} | "
                f"capital={decision.minimum_capital_to_isolation} | "
                f"contamination={decision.contamination_score}"
            )
        return "\n".join(lines) + "\n"

    @staticmethod
    def _summary_text(study_id: str, flagship: FlagshipStudyArtifact) -> str:
        lines = [
            f"# EWR Historical Study Summary: {study_id}",
            "",
            f"Pass Flag: {flagship.pass_flag}",
            f"Matched Pair Count: {len(flagship.matched_pairs)}",
            f"Max EWR Divergence: {flagship.summary_metrics['max_ewr_divergence']}",
            f"Max Benchmark Divergence: {flagship.summary_metrics['max_benchmark_divergence']}",
            "",
            "## Matched Pairs",
        ]
        for pair in flagship.matched_pairs:
            lines.append(
                f"- {pair.left_snapshot_id} vs {pair.right_snapshot_id}: "
                f"ewr={pair.ewr_divergence_score:.6f}, benchmark={pair.benchmark_divergence_score:.6f}, "
                f"thesis={pair.outputs.get('divergent_thesis_id', '')}"
            )
        return "\n".join(lines) + "\n"

    @staticmethod
    def _failure_appendix_text(flagship: FlagshipStudyArtifact) -> str:
        lines = ["# Failure Appendix", "", "## Rule Results"]
        for artifact in flagship.failure_artifacts:
            lines.append(
                f"- {artifact.rule_id}: triggered={artifact.triggered} | "
                f"severity={artifact.severity.value} | metric={artifact.metric_value} | "
                f"threshold={artifact.threshold_value} | message={artifact.message}"
            )
        return "\n".join(lines) + "\n"


class DeterministicHistoricalSPXStudyRunner:
    def __init__(
        self,
        artifact_root: str | Path,
        chart_config_path: str | Path = "configs/chart.yaml",
        constraint_config_path: str | Path = "configs/constraints.yaml",
        solver_config_path: str | Path = "configs/solver.yaml",
    ) -> None:
        self.chart_config = load_yaml(chart_config_path)
        self.constraint_config = load_yaml(constraint_config_path)
        self.solver_config = load_yaml(solver_config_path)
        self.store = JSONArtifactStore(artifact_root)

    def materialize_from_input_manifest(
        self,
        manifest_path: str | Path,
    ) -> tuple[FlagshipStudyArtifact, StudyExportArtifact, tuple[MenuExpansionStudyArtifact, ...]]:
        manifest = self._load_study_manifest(self._read_json_path(manifest_path))
        manifest_dir = Path(manifest_path).parent
        self.store.write_json(f"studies/{manifest.study_id}/study_artifacts/input_manifest.json", manifest)
        for snapshot_id in manifest.snapshot_ids:
            input_path = manifest_dir / "snapshots" / snapshot_id / "snapshot_input.json"
            snapshot_input = self._load_snapshot_input(self._read_json_path(input_path))
            self.materialize_snapshot(snapshot_input, manifest)
        flagship, export, menu_expansions = self.run_study_from_persisted_artifacts(manifest)
        return flagship, export, menu_expansions

    def materialize_snapshot(
        self,
        snapshot_input: HistoricalSnapshotInput,
        manifest: HistoricalStudyManifest,
    ) -> PersistedSnapshotContext:
        self._validate_snapshot_input(snapshot_input, manifest)
        normalized_quotes = snapshot_input.option_normalized_quotes or self._normalize_raw_snapshot(snapshot_input)
        future_quotes = snapshot_input.future_quotes
        surface_engine = DeterministicSurfaceWorldEngine(
            chart_config=self.chart_config,
            historical_chart_points=snapshot_input.historical_chart_points,
        )
        fit = surface_engine.fit_surface(normalized_quotes)
        all_world_nodes = surface_engine.build_world_nodes(fit)
        local_world_nodes = tuple(
            node
            for node in all_world_nodes
            if node.layer == "local"
            and (
                node.metadata.get("axis") == "center"
                or node.metadata.get("radius") == "0.2500"
            )
        )
        menu = DeterministicMenuCompiler(
            market=snapshot_input.market,
            chart_version=self.chart_config["chart_version"],
        ).compile_menu(normalized_quotes, future_quotes)
        constraints = StaticConstraintEngine(self.constraint_config).build_constraints(menu)
        if self._is_under_resolved_snapshot(fit, local_world_nodes):
            context = self._build_underresolved_snapshot_context(
                snapshot_input=snapshot_input,
                manifest=manifest,
                normalized_quotes=normalized_quotes,
                future_quotes=future_quotes,
                fit=fit,
                local_world_nodes=local_world_nodes,
                menu=menu,
                constraints=constraints,
                notes=("chart_under_resolved", f"fit_status={fit.fit_status}"),
            )
            self._persist_snapshot_context(manifest.study_id, snapshot_input, context)
            return context

        completed_surfaces = tuple(surface_engine.complete_surface(node) for node in local_world_nodes)
        payoff_builder = DeterministicPayoffCubeBuilder(self.chart_config["horizon_trading_days"], fit)
        payoff_cube = payoff_builder.build(menu, local_world_nodes, completed_surfaces)
        jacobian_cube = payoff_builder.build_local_jacobian(payoff_cube, local_world_nodes)
        optimization = DeterministicLPOptimizationEngine(
            menu=menu,
            constraints=constraints,
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            world_nodes=local_world_nodes,
            horizon_trading_days=self.chart_config["horizon_trading_days"],
        )
        pairwise = optimization.build_pairwise_matrix_artifact(threshold_unit=1000.0)
        tensor, partition = self._tensor_and_partition(
            fit=fit,
            menu=menu,
            constraints=constraints,
            jacobian_cube=jacobian_cube,
            pairwise=pairwise,
        )
        thesis_service = CanonicalThesisService(
            ThesisContext(world_nodes=local_world_nodes, tensor=tensor, constraints=constraints)
        )
        snapshot_bundle, benchmark_artifacts = DeterministicBenchmarkEngine(
            thesis_service=thesis_service,
            optimization_engine=optimization,
            primary_budget=manifest.primary_budget,
        ).evaluate_snapshot(
            snapshot_id=snapshot_input.snapshot_id,
            snapshot_ts=snapshot_input.snapshot_ts,
            market=snapshot_input.market,
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            tensor=tensor,
            pairwise=pairwise,
            partition=partition,
        )
        stability_evidence = DeterministicSnapshotStabilityEngine(
            primary_budget=manifest.primary_budget,
            budgets=constraints.budget_ladder[:2],
        ).evaluate(
            surface_engine=surface_engine,
            fit=fit,
            local_world_nodes=local_world_nodes,
            menu=menu,
            constraints=constraints,
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            pairwise=pairwise,
            partition=partition,
            tensor=tensor,
            normalized_quotes=normalized_quotes,
            future_quotes=future_quotes,
            baseline_bundle=snapshot_bundle,
        )
        memo = InstitutionalMemoBuilder().build(
            snapshot_ts=snapshot_input.snapshot_ts,
            market=snapshot_input.market,
            horizon_trading_days=manifest.horizon_trading_days,
            thesis_decisions=tuple(record.decision for record in snapshot_bundle.thesis_records.values()),
            failure_artifacts=(),
        )
        run_identity = RunIdentity(
            timestamp=snapshot_input.snapshot_ts,
            market=snapshot_input.market,
            horizon_trading_days=manifest.horizon_trading_days,
            quote_snapshot_hash=stable_sha256(
                {
                    "raw_quotes": snapshot_input.option_raw_quotes,
                    "normalized_quotes": normalized_quotes,
                    "future_quotes": future_quotes,
                    "source_artifact_ids": snapshot_input.source_artifact_ids,
                }
            ),
            menu_manifest_hash=menu.manifest_id,
            chart_version=self.chart_config["chart_version"],
            payoff_engine_version=PAYOFF_ENGINE_VERSION,
            constraint_hash=stable_sha256(constraints),
            solver_config_version=str(self.solver_config["solver_config_version"]),
            code_commit=manifest.code_commit,
        )
        context = PersistedSnapshotContext(
            run_identity=run_identity,
            snapshot_bundle=snapshot_bundle,
            benchmark_artifacts=benchmark_artifacts,
            stability_evidence=stability_evidence,
            memo=memo,
            menu=menu,
            constraints=constraints,
            world_nodes=local_world_nodes,
            surface_fit=fit,
            completed_surfaces=completed_surfaces,
            normalized_quotes=normalized_quotes,
            future_quotes=future_quotes,
        )
        self._persist_snapshot_context(manifest.study_id, snapshot_input, context)
        return context

    def run_study_from_persisted_artifacts(
        self,
        manifest: HistoricalStudyManifest,
    ) -> tuple[FlagshipStudyArtifact, StudyExportArtifact, tuple[MenuExpansionStudyArtifact, ...]]:
        contexts = tuple(self.load_persisted_snapshot_context(manifest.study_id, snapshot_id) for snapshot_id in manifest.snapshot_ids)
        flagship = DeterministicFlagshipStudyEngine().run(
            snapshots=tuple(context.snapshot_bundle for context in contexts),
            benchmark_artifacts=tuple(
                artifact for context in contexts for artifact in context.benchmark_artifacts
            ),
            stability_by_snapshot={context.snapshot_bundle.snapshot_id: context.stability_evidence for context in contexts},
        )
        flagship_path = f"studies/{manifest.study_id}/study_artifacts/flagship_study.json"
        self.store.write_json(flagship_path, flagship)

        menu_expansions = tuple(
            self._run_menu_expansion(manifest.study_id, manifest.primary_budget, context)
            for context in contexts
        )
        export = DeterministicJournalExportBuilder(self.store).build(
            study_id=manifest.study_id,
            flagship=flagship,
            snapshot_contexts=contexts,
        )
        self.store.write_json(f"studies/{manifest.study_id}/study_artifacts/study_export.json", export)
        return flagship, export, menu_expansions

    def load_persisted_snapshot_context(self, study_id: str, snapshot_id: str) -> PersistedSnapshotContext:
        base = Path(f"studies/{study_id}/snapshots/{snapshot_id}")
        return PersistedSnapshotContext(
            run_identity=self._run_identity_from_dict(self.store.read_json(base / "run_identity.json")),
            snapshot_bundle=self._snapshot_bundle_from_dict(self.store.read_json(base / "snapshot_bundle.json")),
            benchmark_artifacts=tuple(
                self._benchmark_artifact_from_dict(payload)
                for payload in self.store.read_json(base / "benchmark_artifacts.json")
            ),
            stability_evidence=self._stability_evidence_from_dict(self.store.read_json(base / "stability_evidence.json")),
            memo=self._memo_from_dict(self.store.read_json(base / "memo.json")),
            menu=self._menu_manifest_from_dict(self.store.read_json(base / "menu_manifest.json")),
            constraints=self._constraint_set_from_dict(self.store.read_json(base / "constraint_set.json")),
            world_nodes=tuple(self._world_node_from_dict(payload) for payload in self.store.read_json(base / "world_nodes.json")),
            surface_fit=self._surface_fit_from_dict(self.store.read_json(base / "surface_fit.json")),
            completed_surfaces=tuple(
                self._completed_surface_from_dict(payload) for payload in self.store.read_json(base / "completed_surfaces.json")
            ),
            normalized_quotes=tuple(
                self._option_normalized_quote_from_dict(payload) for payload in self.store.read_json(base / "normalized_quotes.json")
            ),
            future_quotes=tuple(self._future_quote_from_dict(payload) for payload in self.store.read_json(base / "future_quotes.json")),
        )

    def _persist_snapshot_context(
        self,
        study_id: str,
        snapshot_input: HistoricalSnapshotInput,
        context: PersistedSnapshotContext,
    ) -> None:
        base = Path(f"studies/{study_id}/snapshots/{snapshot_input.snapshot_id}")
        self.store.write_json(base / "snapshot_input.json", snapshot_input)
        self.store.write_json(base / "run_identity.json", context.run_identity)
        self.store.write_json(base / "normalized_quotes.json", context.normalized_quotes)
        self.store.write_json(base / "future_quotes.json", context.future_quotes)
        self.store.write_json(base / "surface_fit.json", context.surface_fit)
        self.store.write_json(base / "world_nodes.json", context.world_nodes)
        self.store.write_json(base / "completed_surfaces.json", context.completed_surfaces)
        self.store.write_json(base / "menu_manifest.json", context.menu)
        self.store.write_json(base / "constraint_set.json", context.constraints)
        self.store.write_json(base / "payoff_cube.json", context.snapshot_bundle.payoff_cube)
        self.store.write_json(base / "jacobian_cube.json", context.snapshot_bundle.jacobian_cube)
        self.store.write_json(base / "pairwise_matrix.json", context.snapshot_bundle.pairwise)
        self.store.write_json(base / "tensor.json", context.snapshot_bundle.tensor)
        self.store.write_json(base / "partition.json", context.snapshot_bundle.partition)
        self.store.write_json(base / "benchmark_artifacts.json", context.benchmark_artifacts)
        self.store.write_json(base / "stability_evidence.json", context.stability_evidence)
        self.store.write_json(base / "snapshot_bundle.json", context.snapshot_bundle)
        self.store.write_json(base / "memo.json", context.memo)

    def _run_menu_expansion(
        self,
        study_id: str,
        primary_budget: float,
        context: PersistedSnapshotContext,
    ):
        if not context.snapshot_bundle.tensor.identified:
            artifact = MenuExpansionStudyArtifact(
                artifact_id=stable_sha256(
                    {
                        "snapshot_id": context.snapshot_bundle.snapshot_id,
                        "underresolved": True,
                        "instrument_ids": context.snapshot_bundle.menu_instrument_ids,
                    }
                ),
                snapshot_id=context.snapshot_bundle.snapshot_id,
                baseline_block_ids=(),
                ordered_block_ids=(),
                steps=(),
                outputs={
                    "baseline_instrument_count": float(len(context.menu.instruments)),
                    "final_instrument_count": float(len(context.menu.instruments)),
                    "best_block_id": "",
                    "best_block_score": 0.0,
                    "final_blind_subspace_dimension": 4.0,
                    "final_accept_count": 0.0,
                    "final_mean_pairwise_cost": 0.0,
                    "underresolved_snapshot": 1.0,
                },
            )
            self.store.write_json(
                f"studies/{study_id}/snapshots/{context.snapshot_bundle.snapshot_id}/menu_expansion.json",
                artifact,
            )
            return artifact
        artifact = DeterministicMenuExpansionEngine(
            snapshot_id=context.snapshot_bundle.snapshot_id,
            menu=context.menu,
            constraints=context.constraints,
            payoff_cube=context.snapshot_bundle.payoff_cube,
            jacobian_records=context.snapshot_bundle.jacobian_cube.records,
            world_nodes=tuple(node for node in context.world_nodes if node.layer == "local"),
            chart_point=context.snapshot_bundle.tensor.chart_point,
            horizon_trading_days=context.run_identity.horizon_trading_days,
            primary_budget=primary_budget,
        ).run()
        self.store.write_json(
            f"studies/{study_id}/snapshots/{context.snapshot_bundle.snapshot_id}/menu_expansion.json",
            artifact,
        )
        return artifact

    @staticmethod
    def _is_under_resolved_snapshot(
        fit: SurfaceFitRecord,
        local_world_nodes: tuple[WorldNode, ...],
    ) -> bool:
        return (
            fit.fit_status != "SUCCESS"
            or "base_forward" not in fit.parameter_blob
            or len(local_world_nodes) < 3
        )

    def _build_underresolved_snapshot_context(
        self,
        *,
        snapshot_input: HistoricalSnapshotInput,
        manifest: HistoricalStudyManifest,
        normalized_quotes: tuple[OptionNormalizedQuote, ...],
        future_quotes: tuple[FutureQuote, ...],
        fit: SurfaceFitRecord,
        local_world_nodes: tuple[WorldNode, ...],
        menu: MenuManifest,
        constraints: ConstraintSet,
        notes: tuple[str, ...],
    ) -> PersistedSnapshotContext:
        if not local_world_nodes:
            raise ValueError("underresolved snapshot handling requires at least one local world node")

        center_world_id = next(
            (node.node_id for node in local_world_nodes if node.metadata.get("axis") == "center"),
            local_world_nodes[0].node_id,
        )
        world_ids = tuple(node.node_id for node in local_world_nodes)
        instrument_ids = tuple(instrument.instrument_id for instrument in menu.instruments)
        zero_rows = tuple(tuple(0.0 for _ in instrument_ids) for _ in world_ids)
        payoff_cube = PayoffCubeArtifact(
            artifact_id=stable_sha256({"world_ids": world_ids, "instrument_ids": instrument_ids, "underresolved": True}),
            world_ids=world_ids,
            instrument_ids=instrument_ids,
            values=zero_rows,
            center_world_id=center_world_id,
        )
        zero_derivatives = {"x": 0.0, "xx": 0.0, "a": 0.0, "s": 0.0, "tau": 0.0}
        jacobian_cube = JacobianCubeArtifact(
            artifact_id=stable_sha256({"center_world_id": center_world_id, "instrument_ids": instrument_ids, "underresolved": True}),
            center_world_id=center_world_id,
            records=tuple(
                JacobianRecord(
                    node_id=center_world_id,
                    instrument_id=instrument_id,
                    derivatives=zero_derivatives,
                )
                for instrument_id in instrument_ids
            ),
        )
        chart_point = {
            "x": float(fit.residual_summary.get("center_x", 0.0)),
            "a": float(fit.residual_summary.get("center_a", 0.0)),
            "s": float(fit.residual_summary.get("center_s", 0.0)),
            "tau": float(fit.residual_summary.get("center_tau", 0.0)),
        }
        tensor = TensorArtifact(
            artifact_id=stable_sha256({"chart_point": chart_point, "underresolved": True}),
            chart_point=chart_point,
            matrix=((0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0)),
            eigenvalues=(0.0, 0.0, 0.0, 0.0),
            eigenvectors=((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)),
            probe_disagreement=1.0,
            identified=False,
        )
        pairwise_values = tuple(
            tuple(0.0 if i == j else None for j, _ in enumerate(world_ids))
            for i, _ in enumerate(world_ids)
        )
        pairwise_mask = tuple(
            tuple(i == j for j, _ in enumerate(world_ids))
            for i, _ in enumerate(world_ids)
        )
        pairwise = PairwiseMatrixArtifact(
            artifact_id=stable_sha256({"world_ids": world_ids, "underresolved": True, "pairwise": True}),
            world_ids=world_ids,
            values=pairwise_values,
            feasibility_mask=pairwise_mask,
        )
        components = (tuple(world_ids),)
        partition = PartitionArtifact(
            artifact_id=stable_sha256({"world_ids": world_ids, "budgets": constraints.budget_ladder, "underresolved": True}),
            budgets=constraints.budget_ladder,
            components_by_budget={str(budget): components for budget in constraints.budget_ladder},
            topology_summary={"mean_component_count": 1.0, "underresolved_snapshot": 1.0},
        )

        thesis_service = CanonicalThesisService(
            ThesisContext(world_nodes=local_world_nodes, tensor=tensor, constraints=constraints)
        )
        thesis_records: dict[str, ThesisEvaluationRecord] = {}
        no_cone_records: dict[str, ThesisEvaluationRecord] = {}
        for definition in canonical_thesis_library():
            request = thesis_service.build_request(
                definition,
                menu_manifest_id=menu.manifest_id,
                threshold_unit=1.0,
            )
            result = OptimizationResult(
                request_id=request.request_id,
                solver_name="underresolved",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=notes),
                status="INFEASIBLE",
            )
            decision = thesis_service.build_decision(
                definition,
                result,
                primary_budget=manifest.primary_budget,
                contamination_score=None,
            )
            record = ThesisEvaluationRecord(
                definition=definition,
                target_direction=dict(request.tangent_target),
                solve_nuisance_basis=tuple(dict(basis) for basis in request.nuisance_basis),
                evaluation_nuisance_basis=tuple(dict(basis) for basis in request.nuisance_basis),
                request_threshold_unit=request.threshold_unit,
                result=result,
                decision=decision,
                contamination_score=None,
            )
            thesis_records[definition.thesis_id] = record
            no_cone_records[definition.thesis_id] = record

        friction_values = [
            (instrument.entry_cost + instrument.exit_cost_reserve) / max(abs(instrument.current_mid), 1.0)
            for instrument in menu.instruments
        ]
        benchmark_artifacts = (
            BenchmarkArtifact(
                artifact_id=stable_sha256({"snapshot_id": snapshot_input.snapshot_id, "benchmark": "rank_stack", "underresolved": True}),
                benchmark_name="rank_stack",
                outputs={
                    "snapshot_id": snapshot_input.snapshot_id,
                    "global_span_rank": 0.0,
                    "local_jacobian_rank": 0.0,
                    "greek_rank": 0.0,
                },
            ),
            BenchmarkArtifact(
                artifact_id=stable_sha256({"snapshot_id": snapshot_input.snapshot_id, "benchmark": "naive_friction", "underresolved": True}),
                benchmark_name="naive_friction",
                outputs={
                    "snapshot_id": snapshot_input.snapshot_id,
                    "mean_relative_friction": float(np.mean(friction_values) if friction_values else 0.0),
                    "max_relative_friction": float(np.max(friction_values) if friction_values else 0.0),
                    "instrument_count": float(len(menu.instruments)),
                },
            ),
            BenchmarkArtifact(
                artifact_id=stable_sha256({"snapshot_id": snapshot_input.snapshot_id, "benchmark": "pairwise_proxy", "underresolved": True}),
                benchmark_name="pairwise_proxy",
                outputs={
                    "snapshot_id": snapshot_input.snapshot_id,
                    "median_pairwise_cost": 0.0,
                    "mean_pairwise_cost": 0.0,
                    "mean_partition_component_count": 1.0,
                },
            ),
            BenchmarkArtifact(
                artifact_id=stable_sha256({"snapshot_id": snapshot_input.snapshot_id, "benchmark": "no_cone_labels", "underresolved": True}),
                benchmark_name="no_cone_labels",
                outputs={"snapshot_id": snapshot_input.snapshot_id, "no_cone_label_agreement": 1.0},
            ),
        )
        snapshot_bundle = SnapshotBundle(
            artifact_id=stable_sha256(
                {
                    "snapshot_id": snapshot_input.snapshot_id,
                    "tensor_id": tensor.artifact_id,
                    "pairwise_id": pairwise.artifact_id,
                    "partition_id": partition.artifact_id,
                    "underresolved": True,
                }
            ),
            snapshot_id=snapshot_input.snapshot_id,
            snapshot_ts=snapshot_input.snapshot_ts,
            market=snapshot_input.market,
            menu_instrument_ids=tuple(sorted(instrument_ids)),
            payoff_cube=payoff_cube,
            jacobian_cube=jacobian_cube,
            tensor=tensor,
            pairwise=pairwise,
            partition=partition,
            thesis_records=thesis_records,
            no_cone_records=no_cone_records,
            benchmark_artifact_ids=tuple(artifact.artifact_id for artifact in benchmark_artifacts),
        )
        stability_evidence = StabilityEvidence(
            snapshot_id=snapshot_input.snapshot_id,
            chart_label_agreement=0.0,
            chart_partition_edit_distance=1.0,
            quote_pairwise_cv=0.0,
            duplication_cost_rel_error=0.0,
        )
        memo = InstitutionalMemoBuilder().build(
            snapshot_ts=snapshot_input.snapshot_ts,
            market=snapshot_input.market,
            horizon_trading_days=manifest.horizon_trading_days,
            thesis_decisions=tuple(record.decision for record in thesis_records.values()),
            failure_artifacts=("chart_under_resolved",),
        )
        run_identity = RunIdentity(
            timestamp=snapshot_input.snapshot_ts,
            market=snapshot_input.market,
            horizon_trading_days=manifest.horizon_trading_days,
            quote_snapshot_hash=stable_sha256(
                {
                    "raw_quotes": snapshot_input.option_raw_quotes,
                    "normalized_quotes": normalized_quotes,
                    "future_quotes": future_quotes,
                    "source_artifact_ids": snapshot_input.source_artifact_ids,
                }
            ),
            menu_manifest_hash=menu.manifest_id,
            chart_version=self.chart_config["chart_version"],
            payoff_engine_version=PAYOFF_ENGINE_VERSION,
            constraint_hash=stable_sha256(constraints),
            solver_config_version=str(self.solver_config["solver_config_version"]),
            code_commit=manifest.code_commit,
        )
        completed_surfaces = tuple(
            CompletedSurfaceNode(
                node_id=node.node_id,
                completion_version=str(self.chart_config["completion"]["objective"]),
                fit_status="UNDER_RESOLVED",
                objective_value=0.0,
                residual_anchor_distance=0.0,
                arbitrage_checks={"positive_total_variance": False, "theta_monotone": False, "convex_in_log_moneyness": False},
                surface_payload={},
            )
            for node in local_world_nodes
        )
        return PersistedSnapshotContext(
            run_identity=run_identity,
            snapshot_bundle=snapshot_bundle,
            benchmark_artifacts=benchmark_artifacts,
            stability_evidence=stability_evidence,
            memo=memo,
            menu=menu,
            constraints=constraints,
            world_nodes=local_world_nodes,
            surface_fit=fit,
            completed_surfaces=completed_surfaces,
            normalized_quotes=normalized_quotes,
            future_quotes=future_quotes,
        )

    def _normalize_raw_snapshot(self, snapshot_input: HistoricalSnapshotInput) -> tuple[OptionNormalizedQuote, ...]:
        forward = self._forward_anchor_hint(snapshot_input)
        normalizer = QuoteNormalizer(self._normalization_policy())
        return tuple(normalizer.normalize_option(quote, forward) for quote in snapshot_input.option_raw_quotes)

    @staticmethod
    def _validate_snapshot_input(
        snapshot_input: HistoricalSnapshotInput,
        manifest: HistoricalStudyManifest,
    ) -> None:
        if snapshot_input.market != manifest.market:
            raise ValueError("snapshot_input market does not match study manifest market")
        if snapshot_input.market != "SPX":
            raise ValueError("historical runner is restricted to SPX for the first production build")
        if not snapshot_input.option_raw_quotes and not snapshot_input.option_normalized_quotes:
            raise ValueError("historical runner requires raw or normalized option quotes")
        if (
            snapshot_input.option_raw_quotes
            and not snapshot_input.option_normalized_quotes
            and not DeterministicHistoricalSPXStudyRunner._has_forward_anchor(snapshot_input)
        ):
            raise ValueError(
                "historical runner requires futures, underlying hints, or matched call-put pairs for raw quote forward anchoring"
            )
        snapshot_ts = snapshot_input.snapshot_ts
        raw_ts = {quote.snapshot_ts for quote in snapshot_input.option_raw_quotes}
        norm_ts = {quote.snapshot_ts for quote in snapshot_input.option_normalized_quotes}
        future_ts = {quote.snapshot_ts for quote in snapshot_input.future_quotes}
        for observed in (raw_ts | norm_ts | future_ts):
            if observed != snapshot_ts:
                raise ValueError("snapshot input contains mixed timestamps")

    @staticmethod
    def _has_forward_anchor(snapshot_input: HistoricalSnapshotInput) -> bool:
        if snapshot_input.future_quotes:
            return True
        for quote in snapshot_input.option_raw_quotes:
            if quote.active_underlying_price is not None and quote.active_underlying_price > 0:
                return True
            if (
                quote.underlying_bid is not None
                and quote.underlying_ask is not None
                and quote.underlying_bid > 0
                and quote.underlying_ask > 0
            ):
                return True
        return DeterministicHistoricalSPXStudyRunner._parity_forward_hint(snapshot_input.option_raw_quotes) is not None

    @staticmethod
    def _parity_forward_hint(option_raw_quotes: tuple[OptionRawQuote, ...]) -> float | None:
        paired: dict[tuple[str, float], dict[str, OptionRawQuote]] = {}
        for quote in option_raw_quotes:
            if quote.bid < 0 or quote.ask < 0:
                continue
            option_type = quote.option_type.upper()
            if option_type not in {"C", "P"}:
                continue
            paired.setdefault((quote.expiry, float(quote.strike)), {})[option_type] = quote

        forwards: list[float] = []
        for (_, strike), bucket in paired.items():
            call = bucket.get("C")
            put = bucket.get("P")
            if call is None or put is None:
                continue
            call_mid = (call.bid + call.ask) / 2.0
            put_mid = (put.bid + put.ask) / 2.0
            forward = float(strike + (call_mid - put_mid))
            if np.isfinite(forward) and forward > 0:
                forwards.append(forward)

        if not forwards:
            return None
        median = float(np.median(forwards))
        mad = float(np.median(np.abs(np.asarray(forwards) - median)))
        if mad > 0:
            forwards = [value for value in forwards if abs(value - median) <= 5.0 * mad]
        return float(np.median(forwards)) if forwards else median

    @classmethod
    def _forward_anchor_hint(cls, snapshot_input: HistoricalSnapshotInput) -> float:
        future_mids = [
            quote.mid for quote in snapshot_input.future_quotes if np.isfinite(quote.mid) and quote.mid > 0
        ]
        if future_mids:
            return float(np.median(future_mids))

        parity_hint = cls._parity_forward_hint(snapshot_input.option_raw_quotes)
        if parity_hint is not None:
            return parity_hint

        active_underlying = [
            quote.active_underlying_price
            for quote in snapshot_input.option_raw_quotes
            if quote.active_underlying_price is not None
            and np.isfinite(quote.active_underlying_price)
            and quote.active_underlying_price > 0
        ]
        if active_underlying:
            return float(np.median(active_underlying))

        underlying_midpoints = [
            (float(quote.underlying_bid) + float(quote.underlying_ask)) / 2.0
            for quote in snapshot_input.option_raw_quotes
            if quote.underlying_bid is not None
            and quote.underlying_ask is not None
            and np.isfinite(quote.underlying_bid)
            and np.isfinite(quote.underlying_ask)
            and quote.underlying_bid > 0
            and quote.underlying_ask > 0
        ]
        if underlying_midpoints:
            return float(np.median(underlying_midpoints))

        strikes = [
            quote.strike for quote in snapshot_input.option_raw_quotes if np.isfinite(quote.strike) and quote.strike > 0
        ]
        if not strikes:
            raise ValueError("unable to determine forward anchor from raw snapshot")
        return float(np.median(strikes))

    def _normalization_policy(self) -> NormalizationPolicy:
        eligibility = self.constraint_config["eligibility"]
        staleness = self.constraint_config["staleness"]
        return NormalizationPolicy(
            min_open_interest_for_shorts=int(eligibility["min_open_interest_for_shorts"]),
            min_daily_volume_for_shorts=int(eligibility["min_daily_volume_for_shorts"]),
            max_mid_width_pct_atm=float(eligibility["max_mid_width_pct_atm"]),
            max_mid_width_pct_wings=float(eligibility["max_mid_width_pct_wings"]),
            max_snapshot_deviation_seconds=int(staleness["max_snapshot_deviation_seconds"]),
        )

    def _tensor_and_partition(
        self,
        fit: SurfaceFitRecord,
        menu: MenuManifest,
        constraints: ConstraintSet,
        jacobian_cube: JacobianCubeArtifact,
        pairwise: PairwiseMatrixArtifact,
    ) -> tuple[TensorArtifact, PartitionArtifact]:
        cost_map = {
            instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve
            for instrument in menu.instruments
        }
        jacobian_map = {record.instrument_id: record.derivatives for record in jacobian_cube.records}
        engine = DeterministicTensorPartitionEngine(
            chart_point={
                "x": fit.parameter_blob["center_x"],
                "a": fit.parameter_blob["center_a"],
                "s": fit.parameter_blob["center_s"],
                "tau": fit.parameter_blob["center_tau"],
            },
            jacobian_by_instrument=jacobian_map,
            cost_by_instrument=cost_map,
            budgets=constraints.budget_ladder[:2],
        )
        tensor = engine.build_tensor()
        partition = engine.build_partition(pairwise)
        return tensor, partition

    @staticmethod
    def _read_json_path(path: str | Path) -> Any:
        path = Path(path)
        import json

        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    @staticmethod
    def _load_study_manifest(payload: Mapping[str, Any]) -> HistoricalStudyManifest:
        return HistoricalStudyManifest(
            study_id=str(payload["study_id"]),
            market=str(payload["market"]),
            horizon_trading_days=int(payload["horizon_trading_days"]),
            primary_budget=float(payload["primary_budget"]),
            snapshot_ids=tuple(str(snapshot_id) for snapshot_id in payload["snapshot_ids"]),
            code_commit=str(payload["code_commit"]),
        )

    @staticmethod
    def _load_snapshot_input(payload: Mapping[str, Any]) -> HistoricalSnapshotInput:
        return HistoricalSnapshotInput(
            snapshot_id=str(payload["snapshot_id"]),
            snapshot_ts=str(payload["snapshot_ts"]),
            market=str(payload["market"]),
            option_raw_quotes=tuple(
                DeterministicHistoricalSPXStudyRunner._option_raw_quote_from_dict(item)
                for item in payload.get("option_raw_quotes", [])
            ),
            option_normalized_quotes=tuple(
                DeterministicHistoricalSPXStudyRunner._option_normalized_quote_from_dict(item)
                for item in payload.get("option_normalized_quotes", [])
            ),
            future_quotes=tuple(
                DeterministicHistoricalSPXStudyRunner._future_quote_from_dict(item)
                for item in payload.get("future_quotes", [])
            ),
            historical_chart_points=tuple(
                DeterministicHistoricalSPXStudyRunner._chart_point_from_dict(item)
                for item in payload.get("historical_chart_points", [])
            ),
            source_artifact_ids=tuple(str(value) for value in payload.get("source_artifact_ids", [])),
        )

    @staticmethod
    def _run_identity_from_dict(payload: Mapping[str, Any]) -> RunIdentity:
        return RunIdentity(**payload)

    @staticmethod
    def _chart_point_from_dict(payload: Mapping[str, Any]) -> ChartPoint:
        return ChartPoint(x=float(payload["x"]), a=float(payload["a"]), s=float(payload["s"]), tau=float(payload["tau"]))

    @staticmethod
    def _quantile_chart_point_from_dict(payload: Mapping[str, Any]) -> QuantileChartPoint:
        return QuantileChartPoint(
            qx=float(payload["qx"]),
            qa=float(payload["qa"]),
            qs=float(payload["qs"]),
            qtau=float(payload["qtau"]),
        )

    @staticmethod
    def _world_node_from_dict(payload: Mapping[str, Any]) -> WorldNode:
        return WorldNode(
            node_id=str(payload["node_id"]),
            layer=str(payload["layer"]),
            horizon_trading_days=int(payload["horizon_trading_days"]),
            chart_point=DeterministicHistoricalSPXStudyRunner._chart_point_from_dict(payload["chart_point"]),
            quantile_chart_point=DeterministicHistoricalSPXStudyRunner._quantile_chart_point_from_dict(payload["quantile_chart_point"]),
            construction_method=str(payload["construction_method"]),
            parent_snapshot_ts=str(payload["parent_snapshot_ts"]),
            metadata=dict(payload.get("metadata", {})),
        )

    @staticmethod
    def _completed_surface_from_dict(payload: Mapping[str, Any]) -> CompletedSurfaceNode:
        return CompletedSurfaceNode(
            node_id=str(payload["node_id"]),
            completion_version=str(payload["completion_version"]),
            fit_status=str(payload["fit_status"]),
            objective_value=float(payload["objective_value"]),
            residual_anchor_distance=float(payload["residual_anchor_distance"]),
            arbitrage_checks=dict(payload["arbitrage_checks"]),
            surface_payload=dict(payload["surface_payload"]),
        )

    @staticmethod
    def _surface_fit_from_dict(payload: Mapping[str, Any]) -> SurfaceFitRecord:
        return SurfaceFitRecord(
            snapshot_ts=str(payload["snapshot_ts"]),
            underlying=str(payload["underlying"]),
            chart_version=str(payload["chart_version"]),
            surface_model=str(payload["surface_model"]),
            fit_status=str(payload["fit_status"]),
            objective_value=float(payload["objective_value"]),
            parameter_blob=dict(payload["parameter_blob"]),
            arbitrage_checks=dict(payload["arbitrage_checks"]),
            residual_summary=dict(payload["residual_summary"]),
        )

    @staticmethod
    def _option_raw_quote_from_dict(payload: Mapping[str, Any]) -> OptionRawQuote:
        return OptionRawQuote(**payload)

    @staticmethod
    def _option_normalized_quote_from_dict(payload: Mapping[str, Any]) -> OptionNormalizedQuote:
        return OptionNormalizedQuote(
            instrument_id=str(payload["instrument_id"]),
            snapshot_ts=str(payload["snapshot_ts"]),
            underlying=str(payload["underlying"]),
            contract_root=None if payload.get("contract_root") is None else str(payload["contract_root"]),
            option_type=str(payload["option_type"]),
            expiry=str(payload["expiry"]),
            strike=float(payload["strike"]),
            bid=float(payload["bid"]),
            ask=float(payload["ask"]),
            mid=float(payload["mid"]),
            width=float(payload["width"]),
            width_pct_mid=None if payload["width_pct_mid"] is None else float(payload["width_pct_mid"]),
            volume=int(payload["volume"]),
            open_interest=int(payload["open_interest"]),
            stale=bool(payload["stale"]),
            short_eligible=bool(payload["short_eligible"]),
            long_eligible=bool(payload["long_eligible"]),
            wing_bucket=str(payload["wing_bucket"]),
            expiry_bucket=str(payload["expiry_bucket"]),
            delta_proxy=None if payload["delta_proxy"] is None else float(payload["delta_proxy"]),
            quality_flags=tuple(str(value) for value in payload.get("quality_flags", [])),
        )

    @staticmethod
    def _future_quote_from_dict(payload: Mapping[str, Any]) -> FutureQuote:
        return FutureQuote(
            instrument_id=str(payload["instrument_id"]),
            snapshot_ts=str(payload["snapshot_ts"]),
            symbol=str(payload["symbol"]),
            expiry=str(payload["expiry"]),
            bid=float(payload["bid"]),
            ask=float(payload["ask"]),
            mid=float(payload["mid"]),
            volume=None if payload.get("volume") is None else int(payload["volume"]),
            source=None if payload.get("source") is None else str(payload["source"]),
        )

    @staticmethod
    def _menu_instrument_from_dict(payload: Mapping[str, Any]) -> MenuInstrument:
        return MenuInstrument(
            instrument_id=str(payload["instrument_id"]),
            asset_class=str(payload["asset_class"]),
            long_eligible=bool(payload["long_eligible"]),
            short_eligible=bool(payload["short_eligible"]),
            entry_cost=float(payload["entry_cost"]),
            exit_cost_reserve=float(payload["exit_cost_reserve"]),
            impact_bucket=str(payload["impact_bucket"]),
            expiry_bucket=str(payload["expiry_bucket"]),
            strike_bucket=str(payload["strike_bucket"]),
            current_mid=float(payload["current_mid"]),
            multiplier=float(payload["multiplier"]),
            open_interest=float(payload["open_interest"]),
            average_daily_volume=float(payload["average_daily_volume"]),
            days_to_expiry=int(payload["days_to_expiry"]),
            current_forward=float(payload["current_forward"]),
            metadata=dict(payload.get("metadata", {})),
        )

    @staticmethod
    def _menu_manifest_from_dict(payload: Mapping[str, Any]) -> MenuManifest:
        return MenuManifest(
            manifest_id=str(payload["manifest_id"]),
            market=str(payload["market"]),
            snapshot_ts=str(payload["snapshot_ts"]),
            chart_version=str(payload["chart_version"]),
            instruments=tuple(
                DeterministicHistoricalSPXStudyRunner._menu_instrument_from_dict(item) for item in payload["instruments"]
            ),
            dropped_instruments=dict(payload.get("dropped_instruments", {})),
        )

    @staticmethod
    def _constraint_set_from_dict(payload: Mapping[str, Any]) -> ConstraintSet:
        return ConstraintSet(
            constraint_version=str(payload["constraint_version"]),
            budget_ladder=tuple(float(value) for value in payload["budget_ladder"]),
            contamination_rho=float(payload["contamination_rho"]),
            nuisance_pair_cap_unit=float(payload["nuisance_pair_cap_unit"]),
            hard_limits={str(key): float(value) for key, value in payload["hard_limits"].items()},
            soft_limits={str(key): float(value) for key, value in payload.get("soft_limits", {}).items()},
        )

    @staticmethod
    def _payoff_cube_from_dict(payload: Mapping[str, Any]) -> PayoffCubeArtifact:
        return PayoffCubeArtifact(
            artifact_id=str(payload["artifact_id"]),
            world_ids=tuple(str(value) for value in payload["world_ids"]),
            instrument_ids=tuple(str(value) for value in payload["instrument_ids"]),
            values=tuple(tuple(float(item) for item in row) for row in payload["values"]),
            center_world_id=str(payload["center_world_id"]),
        )

    @staticmethod
    def _jacobian_record_from_dict(payload: Mapping[str, Any]) -> JacobianRecord:
        return JacobianRecord(
            node_id=str(payload["node_id"]),
            instrument_id=str(payload["instrument_id"]),
            derivatives={str(key): float(value) for key, value in payload["derivatives"].items()},
        )

    @staticmethod
    def _jacobian_cube_from_dict(payload: Mapping[str, Any]) -> JacobianCubeArtifact:
        return JacobianCubeArtifact(
            artifact_id=str(payload["artifact_id"]),
            center_world_id=str(payload["center_world_id"]),
            records=tuple(
                DeterministicHistoricalSPXStudyRunner._jacobian_record_from_dict(item)
                for item in payload["records"]
            ),
        )

    @staticmethod
    def _pairwise_artifact_from_dict(payload: Mapping[str, Any]) -> PairwiseMatrixArtifact:
        return PairwiseMatrixArtifact(
            artifact_id=str(payload["artifact_id"]),
            world_ids=tuple(str(value) for value in payload["world_ids"]),
            values=tuple(
                tuple(None if item is None else float(item) for item in row)
                for row in payload["values"]
            ),
            feasibility_mask=tuple(tuple(bool(item) for item in row) for row in payload["feasibility_mask"]),
        )

    @staticmethod
    def _tensor_artifact_from_dict(payload: Mapping[str, Any]) -> TensorArtifact:
        return TensorArtifact(
            artifact_id=str(payload["artifact_id"]),
            chart_point={str(key): float(value) for key, value in payload["chart_point"].items()},
            matrix=tuple(tuple(float(item) for item in row) for row in payload["matrix"]),
            eigenvalues=tuple(float(value) for value in payload["eigenvalues"]),
            eigenvectors=tuple(tuple(float(item) for item in row) for row in payload["eigenvectors"]),
            probe_disagreement=float(payload["probe_disagreement"]),
            identified=bool(payload["identified"]),
        )

    @staticmethod
    def _partition_artifact_from_dict(payload: Mapping[str, Any]) -> PartitionArtifact:
        return PartitionArtifact(
            artifact_id=str(payload["artifact_id"]),
            budgets=tuple(float(value) for value in payload["budgets"]),
            components_by_budget={
                str(key): tuple(tuple(str(item) for item in component) for component in value)
                for key, value in payload["components_by_budget"].items()
            },
            topology_summary={str(key): float(value) for key, value in payload["topology_summary"].items()},
        )

    @staticmethod
    def _benchmark_artifact_from_dict(payload: Mapping[str, Any]) -> BenchmarkArtifact:
        return BenchmarkArtifact(
            artifact_id=str(payload["artifact_id"]),
            benchmark_name=str(payload["benchmark_name"]),
            outputs=dict(payload["outputs"]),
        )

    @staticmethod
    def _diagnostics_from_dict(payload: Mapping[str, Any]) -> Diagnostics:
        return Diagnostics(
            primal_feasibility=None if payload.get("primal_feasibility") is None else float(payload["primal_feasibility"]),
            dual_feasibility=None if payload.get("dual_feasibility") is None else float(payload["dual_feasibility"]),
            relative_gap=None if payload.get("relative_gap") is None else float(payload["relative_gap"]),
            instability_score=None if payload.get("instability_score") is None else float(payload["instability_score"]),
            active_constraints=tuple(str(value) for value in payload.get("active_constraints", [])),
            notes=tuple(str(value) for value in payload.get("notes", [])),
        )

    @staticmethod
    def _optimization_result_from_dict(payload: Mapping[str, Any]) -> OptimizationResult:
        return OptimizationResult(
            request_id=str(payload["request_id"]),
            solver_name=str(payload["solver_name"]),
            objective_value=None if payload["objective_value"] is None else float(payload["objective_value"]),
            feasible=bool(payload["feasible"]),
            portfolio_weights={str(key): float(value) for key, value in payload["portfolio_weights"].items()},
            dual_values={str(key): float(value) for key, value in payload["dual_values"].items()},
            diagnostics=DeterministicHistoricalSPXStudyRunner._diagnostics_from_dict(payload["diagnostics"]),
            status=str(payload["status"]),
        )

    @staticmethod
    def _thesis_definition_from_dict(payload: Mapping[str, Any]) -> ThesisDefinition:
        return ThesisDefinition(
            thesis_id=str(payload["thesis_id"]),
            label=str(payload["label"]),
            target_direction={str(key): float(value) for key, value in payload["target_direction"].items()},
            nuisance_basis_ids=tuple(str(value) for value in payload["nuisance_basis_ids"]),
            normalization_rule=str(payload["normalization_rule"]),
        )

    @staticmethod
    def _thesis_decision_from_dict(payload: Mapping[str, Any]) -> ThesisDecision:
        return ThesisDecision(
            thesis_id=str(payload["thesis_id"]),
            status=ArtifactStatus(str(payload["status"])),
            resolution_score=None if payload["resolution_score"] is None else float(payload["resolution_score"]),
            contamination_score=None if payload["contamination_score"] is None else float(payload["contamination_score"]),
            minimum_capital_to_isolation=None
            if payload["minimum_capital_to_isolation"] is None
            else float(payload["minimum_capital_to_isolation"]),
            blocking_constraints=tuple(str(value) for value in payload.get("blocking_constraints", [])),
            rationale=tuple(str(value) for value in payload.get("rationale", [])),
        )

    @staticmethod
    def _thesis_evaluation_record_from_dict(payload: Mapping[str, Any]) -> ThesisEvaluationRecord:
        return ThesisEvaluationRecord(
            definition=DeterministicHistoricalSPXStudyRunner._thesis_definition_from_dict(payload["definition"]),
            target_direction={str(key): float(value) for key, value in payload["target_direction"].items()},
            solve_nuisance_basis=tuple(
                {str(key): float(value) for key, value in basis.items()} for basis in payload["solve_nuisance_basis"]
            ),
            evaluation_nuisance_basis=tuple(
                {str(key): float(value) for key, value in basis.items()} for basis in payload["evaluation_nuisance_basis"]
            ),
            request_threshold_unit=float(payload["request_threshold_unit"]),
            result=DeterministicHistoricalSPXStudyRunner._optimization_result_from_dict(payload["result"]),
            decision=DeterministicHistoricalSPXStudyRunner._thesis_decision_from_dict(payload["decision"]),
            contamination_score=None if payload["contamination_score"] is None else float(payload["contamination_score"]),
        )

    @staticmethod
    def _snapshot_bundle_from_dict(payload: Mapping[str, Any]) -> SnapshotBundle:
        return SnapshotBundle(
            artifact_id=str(payload["artifact_id"]),
            snapshot_id=str(payload["snapshot_id"]),
            snapshot_ts=str(payload["snapshot_ts"]),
            market=str(payload["market"]),
            menu_instrument_ids=tuple(str(value) for value in payload["menu_instrument_ids"]),
            payoff_cube=DeterministicHistoricalSPXStudyRunner._payoff_cube_from_dict(payload["payoff_cube"]),
            jacobian_cube=DeterministicHistoricalSPXStudyRunner._jacobian_cube_from_dict(payload["jacobian_cube"]),
            tensor=DeterministicHistoricalSPXStudyRunner._tensor_artifact_from_dict(payload["tensor"]),
            pairwise=DeterministicHistoricalSPXStudyRunner._pairwise_artifact_from_dict(payload["pairwise"]),
            partition=DeterministicHistoricalSPXStudyRunner._partition_artifact_from_dict(payload["partition"]),
            thesis_records={
                str(key): DeterministicHistoricalSPXStudyRunner._thesis_evaluation_record_from_dict(value)
                for key, value in payload["thesis_records"].items()
            },
            no_cone_records={
                str(key): DeterministicHistoricalSPXStudyRunner._thesis_evaluation_record_from_dict(value)
                for key, value in payload["no_cone_records"].items()
            },
            benchmark_artifact_ids=tuple(str(value) for value in payload.get("benchmark_artifact_ids", [])),
        )

    @staticmethod
    def _stability_evidence_from_dict(payload: Mapping[str, Any]) -> StabilityEvidence:
        return StabilityEvidence(
            snapshot_id=str(payload["snapshot_id"]),
            chart_label_agreement=float(payload["chart_label_agreement"]),
            chart_partition_edit_distance=float(payload["chart_partition_edit_distance"]),
            quote_pairwise_cv=float(payload["quote_pairwise_cv"]),
            duplication_cost_rel_error=float(payload["duplication_cost_rel_error"]),
        )

    @staticmethod
    def _memo_from_dict(payload: Mapping[str, Any]) -> MemoArtifact:
        return MemoArtifact(
            artifact_id=str(payload["artifact_id"]),
            snapshot_ts=str(payload["snapshot_ts"]),
            market=str(payload["market"]),
            horizon_trading_days=int(payload["horizon_trading_days"]),
            headline=str(payload["headline"]),
            thesis_decisions=tuple(
                DeterministicHistoricalSPXStudyRunner._thesis_decision_from_dict(item)
                for item in payload["thesis_decisions"]
            ),
            key_findings=tuple(str(value) for value in payload["key_findings"]),
            failure_artifacts=tuple(str(value) for value in payload.get("failure_artifacts", [])),
        )
