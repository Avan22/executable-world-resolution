from __future__ import annotations

from dataclasses import dataclass
from math import log
from typing import Mapping

import numpy as np

from ewr.contracts.artifacts import (
    MenuExpansionStepArtifact,
    MenuExpansionStudyArtifact,
    PayoffCubeArtifact,
)
from ewr.contracts.common import ArtifactStatus
from ewr.contracts.optimization import ConstraintSet, MenuManifest
from ewr.contracts.world import JacobianRecord, WorldNode
from ewr.registry.hash_utils import stable_sha256
from ewr.services.optimization import DeterministicLPOptimizationEngine
from ewr.services.tensor_partition import DeterministicTensorPartitionEngine
from ewr.services.thesis import CanonicalThesisService, ThesisContext


@dataclass(frozen=True)
class _ExpansionMetrics:
    blind_subspace_dimension: int
    smallest_positive_eigenvalue: float
    mean_pairwise_cost: float
    mean_component_count: float
    accept_count: int
    reroute_count: int


class DeterministicMenuExpansionEngine:
    def __init__(
        self,
        snapshot_id: str,
        menu: MenuManifest,
        constraints: ConstraintSet,
        payoff_cube: PayoffCubeArtifact,
        jacobian_records: tuple[JacobianRecord, ...],
        world_nodes: tuple[WorldNode, ...],
        chart_point: Mapping[str, float],
        horizon_trading_days: int,
        primary_budget: float,
    ) -> None:
        self.snapshot_id = snapshot_id
        self.menu = menu
        self.constraints = constraints
        self.payoff_cube = payoff_cube
        self.jacobian_records = jacobian_records
        self.world_nodes = world_nodes
        self.chart_point = dict(chart_point)
        self.horizon_trading_days = horizon_trading_days
        self.primary_budget = primary_budget
        self.instrument_by_id = {instrument.instrument_id: instrument for instrument in menu.instruments}
        self.blocks = self._build_blocks()

    def run(
        self,
        baseline_block_ids: tuple[str, ...] | None = None,
    ) -> MenuExpansionStudyArtifact:
        baseline = tuple(baseline_block_ids or self._default_baseline_blocks())
        active_blocks = list(baseline)
        remaining = [block_id for block_id in self.blocks if block_id not in active_blocks]
        current_metrics = self._evaluate_blocks(tuple(active_blocks))
        ordered_steps: list[MenuExpansionStepArtifact] = []
        ordered_block_ids: list[str] = []

        while remaining:
            candidates = []
            for block_id in remaining:
                trial_blocks = tuple(active_blocks + [block_id])
                metrics = self._evaluate_blocks(trial_blocks)
                score = self._expansion_score(current_metrics, metrics)
                candidates.append((score, block_id, metrics))
            candidates.sort(key=lambda item: (-item[0], item[1]))
            score, selected_block_id, selected_metrics = candidates[0]
            active_blocks.append(selected_block_id)
            remaining.remove(selected_block_id)
            ordered_block_ids.append(selected_block_id)
            ordered_steps.append(
                MenuExpansionStepArtifact(
                    artifact_id=stable_sha256(
                        {
                            "snapshot_id": self.snapshot_id,
                            "step_index": len(ordered_steps) + 1,
                            "added_block_id": selected_block_id,
                            "metrics": selected_metrics.__dict__,
                            "score": score,
                        }
                    ),
                    snapshot_id=self.snapshot_id,
                    step_index=len(ordered_steps) + 1,
                    added_block_id=selected_block_id,
                    instrument_count=len(self._instrument_ids_for_blocks(tuple(active_blocks))),
                    blind_subspace_dimension=selected_metrics.blind_subspace_dimension,
                    smallest_positive_eigenvalue=selected_metrics.smallest_positive_eigenvalue,
                    mean_pairwise_cost=selected_metrics.mean_pairwise_cost,
                    mean_component_count=selected_metrics.mean_component_count,
                    accept_count=selected_metrics.accept_count,
                    reroute_count=selected_metrics.reroute_count,
                    expansion_score=score,
                    outputs={
                        "baseline_blind_subspace_dimension": float(current_metrics.blind_subspace_dimension),
                        "baseline_accept_count": float(current_metrics.accept_count),
                        "baseline_mean_pairwise_cost": float(current_metrics.mean_pairwise_cost),
                    },
                )
            )
            current_metrics = selected_metrics

        outputs = {
            "baseline_instrument_count": float(len(self._instrument_ids_for_blocks(baseline))),
            "final_instrument_count": float(len(self.menu.instruments)),
            "best_block_id": ordered_block_ids[0] if ordered_block_ids else "",
            "best_block_score": float(ordered_steps[0].expansion_score if ordered_steps else 0.0),
            "final_blind_subspace_dimension": float(current_metrics.blind_subspace_dimension),
            "final_accept_count": float(current_metrics.accept_count),
            "final_mean_pairwise_cost": float(current_metrics.mean_pairwise_cost),
        }
        payload = {
            "snapshot_id": self.snapshot_id,
            "baseline_block_ids": baseline,
            "ordered_block_ids": ordered_block_ids,
            "step_ids": [step.artifact_id for step in ordered_steps],
            "outputs": outputs,
        }
        return MenuExpansionStudyArtifact(
            artifact_id=stable_sha256(payload),
            snapshot_id=self.snapshot_id,
            baseline_block_ids=baseline,
            ordered_block_ids=tuple(ordered_block_ids),
            steps=tuple(ordered_steps),
            outputs=outputs,
        )

    def _build_blocks(self) -> dict[str, tuple[str, ...]]:
        blocks: dict[str, list[str]] = {}
        for instrument in self.menu.instruments:
            block_id = self._block_id(instrument)
            blocks.setdefault(block_id, []).append(instrument.instrument_id)
        return {block_id: tuple(sorted(instrument_ids)) for block_id, instrument_ids in sorted(blocks.items())}

    @staticmethod
    def _block_id(instrument) -> str:
        if instrument.asset_class == "future":
            return "future"
        strike_bucket = instrument.strike_bucket
        if strike_bucket == "near_atm":
            wing_family = "near_atm"
        elif "downside" in strike_bucket:
            wing_family = "downside_wings"
        else:
            wing_family = "upside_wings"
        return f"{instrument.expiry_bucket}:{wing_family}"

    def _default_baseline_blocks(self) -> tuple[str, ...]:
        blocks = list(self.blocks)
        baseline = [block_id for block_id in blocks if block_id == "future"]
        near_atm_blocks = [block_id for block_id in blocks if block_id.endswith(":near_atm")]
        if near_atm_blocks:
            best_core = max(
                near_atm_blocks,
                key=lambda block_id: (len(self.blocks[block_id]), block_id == "25-35:near_atm", block_id),
            )
            baseline.append(best_core)
        return tuple(dict.fromkeys(baseline))

    def _instrument_ids_for_blocks(self, block_ids: tuple[str, ...]) -> tuple[str, ...]:
        instrument_ids: list[str] = []
        for block_id in block_ids:
            instrument_ids.extend(self.blocks.get(block_id, ()))
        return tuple(sorted(dict.fromkeys(instrument_ids)))

    def _evaluate_blocks(self, block_ids: tuple[str, ...]) -> _ExpansionMetrics:
        instrument_ids = self._instrument_ids_for_blocks(block_ids)
        sub_menu = self._subset_menu(instrument_ids)
        sub_payoff = self._subset_payoff_cube(instrument_ids)
        sub_jacobian = tuple(record for record in self.jacobian_records if record.instrument_id in instrument_ids)
        optimization = DeterministicLPOptimizationEngine(
            menu=sub_menu,
            constraints=self.constraints,
            payoff_cube=sub_payoff,
            jacobian_cube=self._subset_jacobian_cube(sub_menu.manifest_id, sub_payoff.center_world_id, sub_jacobian),
            world_nodes=self.world_nodes,
            horizon_trading_days=self.horizon_trading_days,
        )
        pairwise = optimization.build_pairwise_matrix_artifact(threshold_unit=1000.0)
        tensor = DeterministicTensorPartitionEngine(
            chart_point=self.chart_point,
            jacobian_by_instrument=optimization.jacobian_by_instrument(),
            cost_by_instrument={
                instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve
                for instrument in sub_menu.instruments
            },
            budgets=self.constraints.budget_ladder[:2],
        ).build_tensor()
        partition = DeterministicTensorPartitionEngine(
            chart_point=self.chart_point,
            jacobian_by_instrument=optimization.jacobian_by_instrument(),
            cost_by_instrument={
                instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve
                for instrument in sub_menu.instruments
            },
            budgets=self.constraints.budget_ladder[:2],
        ).build_partition(pairwise)
        thesis_service = CanonicalThesisService(
            ThesisContext(world_nodes=self.world_nodes, tensor=tensor, constraints=self.constraints)
        )
        decisions = thesis_service.evaluate_library(
            optimization_engine=optimization,
            menu_manifest_id=sub_menu.manifest_id,
            primary_budget=self.primary_budget,
            threshold_unit=1.0,
        )
        mean_pairwise_cost = self._mean_pairwise_cost(pairwise)
        mean_component_count = float(np.mean([len(value) for value in partition.components_by_budget.values()]))
        blind_dimension = int(sum(1 for value in tensor.eigenvalues if float(value) <= 1.0e-8))
        smallest_positive = min((float(value) for value in tensor.eigenvalues if float(value) > 1.0e-8), default=0.0)
        accept_count = sum(1 for decision in decisions if decision.status == ArtifactStatus.ACCEPT)
        reroute_count = sum(1 for decision in decisions if decision.status == ArtifactStatus.REROUTE)
        return _ExpansionMetrics(
            blind_subspace_dimension=blind_dimension,
            smallest_positive_eigenvalue=float(smallest_positive),
            mean_pairwise_cost=mean_pairwise_cost,
            mean_component_count=mean_component_count,
            accept_count=int(accept_count),
            reroute_count=int(reroute_count),
        )

    @staticmethod
    def _expansion_score(before: _ExpansionMetrics, after: _ExpansionMetrics) -> float:
        score = 0.0
        score += 2.0 * max(before.blind_subspace_dimension - after.blind_subspace_dimension, 0)
        score += 1.5 * max(after.accept_count - before.accept_count, 0)
        score += 0.75 * max(after.reroute_count - before.reroute_count, 0)
        score += 0.35 * max(after.mean_component_count - before.mean_component_count, 0.0)
        if before.mean_pairwise_cost > 0.0 and after.mean_pairwise_cost > 0.0:
            score += 0.25 * max(log(before.mean_pairwise_cost / after.mean_pairwise_cost), 0.0)
        if before.smallest_positive_eigenvalue > 0.0 and after.smallest_positive_eigenvalue > 0.0:
            score += 0.25 * max(
                log(after.smallest_positive_eigenvalue / before.smallest_positive_eigenvalue),
                0.0,
            )
        return float(score)

    def _subset_menu(self, instrument_ids: tuple[str, ...]) -> MenuManifest:
        instruments = tuple(
            instrument for instrument in self.menu.instruments if instrument.instrument_id in set(instrument_ids)
        )
        return MenuManifest(
            manifest_id=stable_sha256(
                {
                    "parent_manifest_id": self.menu.manifest_id,
                    "instrument_ids": [instrument.instrument_id for instrument in instruments],
                }
            ),
            market=self.menu.market,
            snapshot_ts=self.menu.snapshot_ts,
            chart_version=self.menu.chart_version,
            instruments=instruments,
            dropped_instruments=self.menu.dropped_instruments,
        )

    def _subset_payoff_cube(self, instrument_ids: tuple[str, ...]) -> PayoffCubeArtifact:
        index = {instrument_id: idx for idx, instrument_id in enumerate(self.payoff_cube.instrument_ids)}
        selected = [index[instrument_id] for instrument_id in instrument_ids]
        values = tuple(
            tuple(float(row[idx]) for idx in selected)
            for row in self.payoff_cube.values
        )
        return PayoffCubeArtifact(
            artifact_id=stable_sha256(
                {"parent_id": self.payoff_cube.artifact_id, "instrument_ids": list(instrument_ids), "values": values}
            ),
            world_ids=self.payoff_cube.world_ids,
            instrument_ids=instrument_ids,
            values=values,
            center_world_id=self.payoff_cube.center_world_id,
        )

    @staticmethod
    def _subset_jacobian_cube(
        manifest_id: str,
        center_world_id: str,
        records: tuple[JacobianRecord, ...],
    ):
        from ewr.contracts.artifacts import JacobianCubeArtifact

        return JacobianCubeArtifact(
            artifact_id=stable_sha256(
                {
                    "manifest_id": manifest_id,
                    "center_world_id": center_world_id,
                    "records": [{"instrument_id": record.instrument_id, "derivatives": record.derivatives} for record in records],
                }
            ),
            center_world_id=center_world_id,
            records=records,
        )

    @staticmethod
    def _mean_pairwise_cost(pairwise) -> float:
        costs = [
            float(value)
            for i, row in enumerate(pairwise.values)
            for j, value in enumerate(row)
            if j > i and value is not None and pairwise.feasibility_mask[i][j]
        ]
        return float(np.mean(costs) if costs else 0.0)
