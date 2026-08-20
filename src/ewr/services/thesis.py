from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ewr.contracts.artifacts import TensorArtifact
from ewr.contracts.common import ArtifactStatus
from ewr.contracts.optimization import ConstraintSet, OptimizationResult, ThesisIsolationRequest
from ewr.contracts.thesis import CanonicalThesisId, ThesisDecision, ThesisDefinition
from ewr.contracts.world import WorldNode
from ewr.registry.hash_utils import stable_sha256


def canonical_thesis_library() -> tuple[ThesisDefinition, ...]:
    return (
        ThesisDefinition(
            thesis_id=CanonicalThesisId.DOWNSIDE_NO_VOL_SHIFT.value,
            label="Pure downside without volatility regime shift",
            target_direction={"x": -1.0, "a": 0.0, "s": 0.0, "tau": 0.0},
            nuisance_basis_ids=("a", "s", "tau", "blind"),
            normalization_rule="local_axis_standardization",
        ),
        ThesisDefinition(
            thesis_id=CanonicalThesisId.VOL_REPRICING_NO_SPOT_CRASH.value,
            label="Pure short-end vol repricing without spot crash",
            target_direction={"x": 0.0, "a": 1.0, "s": 0.0, "tau": 0.0},
            nuisance_basis_ids=("x", "s", "tau", "blind"),
            normalization_rule="local_axis_standardization",
        ),
        ThesisDefinition(
            thesis_id=CanonicalThesisId.SKEW_STEEPENING_FLAT_ATM.value,
            label="Pure skew steepening at flat ATM volatility",
            target_direction={"x": 0.0, "a": 0.0, "s": 1.0, "tau": 0.0},
            nuisance_basis_ids=("x", "a", "tau", "blind"),
            normalization_rule="local_axis_standardization",
        ),
        ThesisDefinition(
            thesis_id=CanonicalThesisId.TERM_STEEPENING_FLAT_SPOT_VOL.value,
            label="Pure term steepening at flat spot and ATM vol",
            target_direction={"x": 0.0, "a": 0.0, "s": 0.0, "tau": 1.0},
            nuisance_basis_ids=("x", "a", "s", "blind"),
            normalization_rule="local_axis_standardization",
        ),
    )


@dataclass(frozen=True)
class ThesisContext:
    world_nodes: tuple[WorldNode, ...]
    tensor: TensorArtifact
    constraints: ConstraintSet


class CanonicalThesisService:
    def __init__(self, context: ThesisContext) -> None:
        self.context = context
        self.axis_scale = self._axis_scales(context.world_nodes)
        self.tensor_matrix = np.asarray(context.tensor.matrix, dtype=float)
        self.coordinate_order = ("x", "a", "s", "tau")

    def standardized_target(self, definition: ThesisDefinition) -> dict[str, float]:
        direction = np.asarray([float(definition.target_direction.get(c, 0.0)) for c in self.coordinate_order], dtype=float)
        scaled = direction / np.asarray([self.axis_scale[c] for c in self.coordinate_order], dtype=float)
        norm = np.linalg.norm(scaled)
        if norm <= 1.0e-12:
            return {c: 0.0 for c in self.coordinate_order}
        scaled /= norm
        return {coordinate: float(value) for coordinate, value in zip(self.coordinate_order, scaled, strict=True)}

    def nuisance_basis(self, definition: ThesisDefinition) -> tuple[dict[str, float], ...]:
        basis: list[dict[str, float]] = []
        for nuisance_id in definition.nuisance_basis_ids:
            if nuisance_id == "blind":
                blind = self._blind_direction()
                basis.append({coordinate: float(value) for coordinate, value in zip(self.coordinate_order, blind, strict=True)})
            else:
                vec = np.zeros(4, dtype=float)
                vec[self.coordinate_order.index(nuisance_id)] = 1.0 / self.axis_scale[nuisance_id]
                vec /= np.linalg.norm(vec)
                basis.append({coordinate: float(value) for coordinate, value in zip(self.coordinate_order, vec, strict=True)})
        return tuple(basis)

    def build_request(
        self,
        definition: ThesisDefinition,
        menu_manifest_id: str,
        threshold_unit: float = 1.0,
    ) -> ThesisIsolationRequest:
        target = self.standardized_target(definition)
        nuisance = self.nuisance_basis(definition)
        return ThesisIsolationRequest(
            request_id=stable_sha256(
                {
                    "thesis_id": definition.thesis_id,
                    "target": target,
                    "nuisance": nuisance,
                    "threshold_unit": threshold_unit,
                }
            ),
            thesis_id=definition.thesis_id,
            tangent_target=target,
            nuisance_basis=nuisance,
            threshold_unit=threshold_unit,
            menu_manifest_id=menu_manifest_id,
            constraint_version=self.context.constraints.constraint_version,
        )

    def build_decision(
        self,
        definition: ThesisDefinition,
        result: OptimizationResult,
        primary_budget: float,
        contamination_score: float | None,
    ) -> ThesisDecision:
        resolution_score = self._resolution_score(self.standardized_target(definition))

        if not self.context.tensor.identified:
            return ThesisDecision(
                thesis_id=definition.thesis_id,
                status=ArtifactStatus.UNIDENTIFIED,
                resolution_score=resolution_score,
                contamination_score=None,
                minimum_capital_to_isolation=None,
                rationale=("tensor_not_identified",),
            )

        if not result.feasible or result.objective_value is None:
            return ThesisDecision(
                thesis_id=definition.thesis_id,
                status=ArtifactStatus.KILL,
                resolution_score=resolution_score,
                contamination_score=contamination_score,
                minimum_capital_to_isolation=None,
                blocking_constraints=result.diagnostics.active_constraints,
                rationale=tuple(result.diagnostics.notes) or ("thesis_infeasible",),
            )

        cost = float(result.objective_value)
        max_budget = max(self.context.constraints.budget_ladder)
        if contamination_score is not None and contamination_score > float(self.context.constraints.contamination_rho) + 1.0e-6:
            status = ArtifactStatus.KILL
        elif cost <= primary_budget:
            status = ArtifactStatus.ACCEPT
        elif cost <= max_budget:
            status = ArtifactStatus.REROUTE
        else:
            status = ArtifactStatus.KILL

        rationale = [f"primary_budget={primary_budget:.2f}", f"max_budget={max_budget:.2f}"]
        if contamination_score is not None:
            rationale.append(f"contamination={contamination_score:.6f}")
        return ThesisDecision(
            thesis_id=definition.thesis_id,
            status=status,
            resolution_score=resolution_score,
            contamination_score=contamination_score,
            minimum_capital_to_isolation=cost,
            blocking_constraints=result.diagnostics.active_constraints,
            rationale=tuple(rationale),
        )

    def evaluate_library(
        self,
        optimization_engine,
        menu_manifest_id: str,
        primary_budget: float,
        threshold_unit: float = 1.0,
    ) -> tuple[ThesisDecision, ...]:
        decisions = []
        for definition in canonical_thesis_library():
            request = self.build_request(definition, menu_manifest_id=menu_manifest_id, threshold_unit=threshold_unit)
            result = optimization_engine.solve_thesis(request)
            contamination = self.portfolio_contamination_score(
                result.portfolio_weights,
                request.tangent_target,
                request.nuisance_basis,
                optimization_engine.jacobian_by_instrument(),
            )
            decisions.append(self.build_decision(definition, result, primary_budget=primary_budget, contamination_score=contamination))
        return tuple(decisions)

    def portfolio_contamination_score(
        self,
        weights: dict[str, float],
        target: dict[str, float],
        nuisance_basis: tuple[dict[str, float], ...],
        jacobian_by_instrument: dict[str, dict[str, float]],
    ) -> float | None:
        target_vec = np.asarray([target[c] for c in self.coordinate_order], dtype=float)
        target_exp = 0.0
        nuisance_exposures = []
        for nuisance in nuisance_basis:
            nuisance_vec = np.asarray([nuisance[c] for c in self.coordinate_order], dtype=float)
            exposure = 0.0
            for instrument_id, weight in weights.items():
                jac = jacobian_by_instrument.get(instrument_id, {})
                exposure += weight * float(np.dot(nuisance_vec, [jac.get(c, 0.0) for c in self.coordinate_order]))
            nuisance_exposures.append(exposure)
        for instrument_id, weight in weights.items():
            jac = jacobian_by_instrument.get(instrument_id, {})
            target_exp += weight * float(np.dot(target_vec, [jac.get(c, 0.0) for c in self.coordinate_order]))
        if abs(target_exp) <= 1.0e-12:
            return None
        nuisance_norm = float(np.linalg.norm(np.asarray(nuisance_exposures, dtype=float)))
        return nuisance_norm / abs(target_exp)

    def _blind_direction(self) -> np.ndarray:
        eigenvalues = np.asarray(self.context.tensor.eigenvalues, dtype=float)
        eigenvectors = np.asarray(self.context.tensor.eigenvectors, dtype=float).T
        idx = int(np.argmin(eigenvalues))
        direction = eigenvectors[:, idx]
        norm = np.linalg.norm(direction)
        if norm <= 1.0e-12:
            direction = np.asarray([0.0, 0.0, 0.0, 1.0], dtype=float)
            norm = 1.0
        return direction / norm

    def _resolution_score(self, target: dict[str, float]) -> float:
        vector = np.asarray([target[c] for c in self.coordinate_order], dtype=float)
        return float(vector.T @ self.tensor_matrix @ vector)

    @staticmethod
    def _axis_scales(world_nodes: tuple[WorldNode, ...]) -> dict[str, float]:
        local_nodes = [node for node in world_nodes if node.layer == "local"]
        node_lookup = {
            (node.metadata.get("axis"), node.metadata.get("sign"), node.metadata.get("radius")): node
            for node in local_nodes
            if node.metadata.get("axis") and node.metadata.get("axis") != "center"
        }
        smallest_radius = min(
            float(node.metadata["radius"])
            for node in local_nodes
            if node.metadata.get("radius") and node.metadata["radius"] != "0.0"
        )
        radius_label = f"{smallest_radius:.4f}"
        scale_map = {}
        for axis_key, coordinate in (("qx", "x"), ("qa", "a"), ("qs", "s"), ("qtau", "tau")):
            plus_node = node_lookup[(axis_key, "+1", radius_label)]
            minus_node = node_lookup[(axis_key, "-1", radius_label)]
            scale = abs(getattr(plus_node.chart_point, coordinate) - getattr(minus_node.chart_point, coordinate)) / 2.0
            scale_map[coordinate] = max(float(scale), 1.0e-8)
        return scale_map
