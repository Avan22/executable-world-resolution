from __future__ import annotations

from typing import Mapping, Protocol

import numpy as np

from ewr.contracts.artifacts import PairwiseMatrixArtifact, PartitionArtifact, TensorArtifact
from ewr.registry.hash_utils import stable_sha256


class TensorPartitionEngine(Protocol):
    def build_tensor(self) -> TensorArtifact: ...

    def build_partition(self, pairwise: PairwiseMatrixArtifact) -> PartitionArtifact: ...


def default_probe_directions() -> tuple[tuple[float, float, float, float], ...]:
    axes = [
        (1.0, 0.0, 0.0, 0.0),
        (-1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, -1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, -1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
        (0.0, 0.0, 0.0, -1.0),
    ]
    corners = []
    for s1 in (-1.0, 1.0):
        for s2 in (-1.0, 1.0):
            for s3 in (-1.0, 1.0):
                for s4 in (-1.0, 1.0):
                    direction = np.asarray([s1, s2, s3, s4], dtype=float)
                    direction /= np.linalg.norm(direction)
                    corners.append(tuple(float(x) for x in direction))
    return tuple(axes + corners)


class DeterministicTensorPartitionEngine:
    def __init__(
        self,
        chart_point: Mapping[str, float],
        jacobian_by_instrument: Mapping[str, Mapping[str, float]],
        cost_by_instrument: Mapping[str, float],
        budgets: tuple[float, ...],
        probe_directions: tuple[tuple[float, float, float, float], ...] | None = None,
        probe_costs: Mapping[int, float] | None = None,
        disagreement_threshold: float = 0.15,
        metric_regularization: float = 1.0e-6,
    ) -> None:
        self.chart_point = dict(chart_point)
        self.jacobian_by_instrument = dict(jacobian_by_instrument)
        self.cost_by_instrument = dict(cost_by_instrument)
        self.budgets = budgets
        self.probe_directions = probe_directions or default_probe_directions()
        self.probe_costs = dict(probe_costs or {})
        self.disagreement_threshold = disagreement_threshold
        self.metric_regularization = metric_regularization
        self.coordinate_order = ("x", "a", "s", "tau")

    def build_tensor(self) -> TensorArtifact:
        analytic = self._build_analytic_tensor()
        probe = self._build_probe_tensor(analytic)
        disagreement = float(
            np.linalg.norm(analytic - probe, ord="fro") / max(np.linalg.norm(analytic, ord="fro"), 1.0e-12)
        )

        eigenvalues, eigenvectors = np.linalg.eigh(analytic)
        order = np.argsort(eigenvalues)[::-1]
        eigenvalues = eigenvalues[order]
        eigenvectors = eigenvectors[:, order]
        identified = bool(
            disagreement <= self.disagreement_threshold
            and np.sum(eigenvalues > 1.0e-8) >= 1
            and np.all(np.isfinite(eigenvalues))
        )

        payload = {
            "chart_point": self.chart_point,
            "matrix": analytic.tolist(),
            "probe_disagreement": disagreement,
            "identified": identified,
        }
        return TensorArtifact(
            artifact_id=stable_sha256(payload),
            chart_point=self.chart_point,
            matrix=tuple(tuple(float(x) for x in row) for row in analytic),
            eigenvalues=tuple(float(x) for x in eigenvalues),
            eigenvectors=tuple(tuple(float(x) for x in eigenvectors[:, idx]) for idx in range(eigenvectors.shape[1])),
            probe_disagreement=disagreement,
            identified=identified,
        )

    def build_partition(self, pairwise: PairwiseMatrixArtifact) -> PartitionArtifact:
        world_ids = pairwise.world_ids
        values = pairwise.values
        feasibility = pairwise.feasibility_mask
        components_by_budget: dict[str, tuple[tuple[str, ...], ...]] = {}

        for budget in self.budgets:
            parent = {world_id: world_id for world_id in world_ids}

            def find(node: str) -> str:
                while parent[node] != node:
                    parent[node] = parent[parent[node]]
                    node = parent[node]
                return node

            def union(left: str, right: str) -> None:
                left_root = find(left)
                right_root = find(right)
                if left_root != right_root:
                    parent[right_root] = left_root

            for i, left in enumerate(world_ids):
                for j in range(i + 1, len(world_ids)):
                    right = world_ids[j]
                    pair_cost = values[i][j]
                    pair_feasible = feasibility[i][j]
                    unresolved = (not pair_feasible) or (pair_cost is None) or (pair_cost > budget)
                    if unresolved:
                        union(left, right)

            buckets: dict[str, list[str]] = {}
            for world_id in world_ids:
                buckets.setdefault(find(world_id), []).append(world_id)
            components = tuple(tuple(sorted(bucket)) for bucket in sorted(buckets.values(), key=lambda x: (len(x), x)))
            components_by_budget[str(int(budget))] = components

        component_counts = [len(components) for components in components_by_budget.values()]
        topology_summary = {
            "budget_count": float(len(self.budgets)),
            "max_component_count": float(max(component_counts) if component_counts else 0),
            "min_component_count": float(min(component_counts) if component_counts else 0),
            "mean_component_count": float(np.mean(component_counts) if component_counts else 0.0),
        }
        artifact_payload = {
            "budgets": list(self.budgets),
            "components_by_budget": components_by_budget,
            "topology_summary": topology_summary,
        }
        return PartitionArtifact(
            artifact_id=stable_sha256(artifact_payload),
            budgets=self.budgets,
            components_by_budget=components_by_budget,
            topology_summary=topology_summary,
        )

    def _build_analytic_tensor(self) -> np.ndarray:
        instruments = sorted(self.jacobian_by_instrument)
        j_matrix = np.asarray(
            [
                [float(self.jacobian_by_instrument[instrument].get(coordinate, 0.0)) for coordinate in self.coordinate_order]
                for instrument in instruments
            ],
            dtype=float,
        )
        costs = np.asarray([max(float(self.cost_by_instrument[instrument]), 1.0e-6) for instrument in instruments], dtype=float)
        inverse_metric = np.diag(1.0 / (costs * costs + self.metric_regularization))
        tensor = j_matrix.T @ inverse_metric @ j_matrix
        tensor = 0.5 * (tensor + tensor.T)
        return tensor

    def _build_probe_tensor(self, analytic_tensor: np.ndarray) -> np.ndarray:
        if not self.probe_costs:
            return analytic_tensor.copy()
        directions = [np.asarray(direction, dtype=float) / np.linalg.norm(direction) for direction in self.probe_directions]
        target_quadratics = []
        design_rows = []
        for index, direction in enumerate(directions):
            probe_cost = self.probe_costs.get(index)
            if probe_cost is None:
                quadratic = float(direction.T @ analytic_tensor @ direction)
                probe_cost = 1.0 / sqrt(max(quadratic, 1.0e-12))
            quadratic = 1.0 / max(probe_cost * probe_cost, 1.0e-12)
            target_quadratics.append(quadratic)
            design_rows.append(
                [
                    direction[0] * direction[0],
                    2.0 * direction[0] * direction[1],
                    2.0 * direction[0] * direction[2],
                    2.0 * direction[0] * direction[3],
                    direction[1] * direction[1],
                    2.0 * direction[1] * direction[2],
                    2.0 * direction[1] * direction[3],
                    direction[2] * direction[2],
                    2.0 * direction[2] * direction[3],
                    direction[3] * direction[3],
                ]
            )
        design = np.asarray(design_rows, dtype=float)
        target = np.asarray(target_quadratics, dtype=float)
        coeffs, *_ = np.linalg.lstsq(design, target, rcond=None)
        probe = np.asarray(
            [
                [coeffs[0], coeffs[1], coeffs[2], coeffs[3]],
                [coeffs[1], coeffs[4], coeffs[5], coeffs[6]],
                [coeffs[2], coeffs[5], coeffs[7], coeffs[8]],
                [coeffs[3], coeffs[6], coeffs[8], coeffs[9]],
            ],
            dtype=float,
        )
        eigenvalues, eigenvectors = np.linalg.eigh(0.5 * (probe + probe.T))
        clipped = np.clip(eigenvalues, 0.0, None)
        return eigenvectors @ np.diag(clipped) @ eigenvectors.T


def sqrt(value: float) -> float:
    return float(np.sqrt(value))
