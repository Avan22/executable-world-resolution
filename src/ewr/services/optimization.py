from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
import warnings

import cvxpy as cp
import numpy as np
from scipy.optimize import linprog

from ewr.contracts.artifacts import JacobianCubeArtifact, PairwiseMatrixArtifact, PayoffCubeArtifact
from ewr.contracts.common import Diagnostics
from ewr.contracts.optimization import (
    ConstraintSet,
    MenuInstrument,
    MenuManifest,
    OptimizationResult,
    PairwiseSeparationRequest,
    ThesisIsolationRequest,
)
from ewr.contracts.world import WorldNode
from ewr.registry.hash_utils import stable_sha256


class OptimizationEngine(Protocol):
    def solve_pairwise(self, request: PairwiseSeparationRequest) -> OptimizationResult: ...

    def solve_thesis(self, request: ThesisIsolationRequest) -> OptimizationResult: ...


@dataclass(frozen=True)
class _CollapsedInstrument:
    asset_class: str
    instrument_id: str
    long_cost: float
    short_cost: float
    long_cap: float
    short_cap: float
    expiry_bucket: str
    strike_bucket: str
    vega_proxy: float
    gamma_proxy: float
    premium_proxy: float
    margin_long: float
    margin_short: float
    notional_proxy: float
    payoff_vector: tuple[float, ...]
    diff_by_pair: dict[tuple[str, str], float]


class DeterministicLPOptimizationEngine:
    def __init__(
        self,
        menu: MenuManifest,
        constraints: ConstraintSet,
        payoff_cube: PayoffCubeArtifact,
        jacobian_cube: JacobianCubeArtifact,
        world_nodes: tuple[WorldNode, ...],
        horizon_trading_days: int,
    ) -> None:
        self.menu = menu
        self.constraints = constraints
        self.payoff_cube = payoff_cube
        self.jacobian_cube = jacobian_cube
        self.world_nodes = world_nodes
        self.horizon_trading_days = horizon_trading_days
        self.instrument_map = {instrument.instrument_id: instrument for instrument in menu.instruments}
        self.jacobian_map = {record.instrument_id: record.derivatives for record in jacobian_cube.records}
        self.world_index = {world_id: idx for idx, world_id in enumerate(payoff_cube.world_ids)}
        self.node_by_id = {node.node_id: node for node in world_nodes}
        self.local_axis_pairs = self._local_axis_pairs()
        self._collapsed = self._collapse_economic_duplicates()
        self.coordinate_order = ("x", "a", "s", "tau")

    def solve_pairwise(self, request: PairwiseSeparationRequest) -> OptimizationResult:
        if request.menu_manifest_id != self.menu.manifest_id or request.constraint_version != self.constraints.constraint_version:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="highs",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=("request_manifest_or_constraint_mismatch",)),
                status="INFEASIBLE",
            )
        if request.threshold_unit <= 0.0:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="highs",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=("non_positive_threshold_unit",)),
                status="INFEASIBLE",
            )
        pair_key = (request.left_world_id, request.right_world_id)
        c, bounds, a_ub, b_ub, constraint_names = self._build_pairwise_lp(pair_key, request.threshold_unit)
        result = linprog(c=c, A_ub=a_ub, b_ub=b_ub, bounds=bounds, method="highs")

        if not result.success or result.x is None:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="highs",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=(str(result.message),)),
                status="INFEASIBLE",
            )

        long_weights = result.x[: len(self._collapsed)]
        short_weights = result.x[len(self._collapsed) :]
        portfolio = {
            collapsed.instrument_id: float(long_weights[idx] - short_weights[idx])
            for idx, collapsed in enumerate(self._collapsed)
            if abs(long_weights[idx] - short_weights[idx]) > 1.0e-9
        }

        marginals = getattr(getattr(result, "ineqlin", None), "marginals", None)
        dual_values = {}
        if marginals is not None:
            for idx, name in enumerate(constraint_names):
                dual_values[name] = float(marginals[idx])

        active = tuple(
            name
            for idx, name in enumerate(constraint_names)
            if abs((a_ub[idx] @ result.x) - b_ub[idx]) <= 1.0e-6
        )
        return OptimizationResult(
            request_id=request.request_id,
            solver_name="highs",
            objective_value=float(result.fun),
            feasible=True,
            portfolio_weights=portfolio,
            dual_values=dual_values,
            diagnostics=Diagnostics(
                primal_feasibility=0.0,
                dual_feasibility=0.0,
                relative_gap=0.0,
                active_constraints=active,
            ),
            status="SUCCESS",
        )

    def solve_thesis(self, request: ThesisIsolationRequest) -> OptimizationResult:
        if request.menu_manifest_id != self.menu.manifest_id or request.constraint_version != self.constraints.constraint_version:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="clarabel",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=("request_manifest_or_constraint_mismatch",)),
                status="INFEASIBLE",
            )
        if request.threshold_unit <= 0.0:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="clarabel",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=("non_positive_threshold_unit",)),
                status="INFEASIBLE",
            )
        n = len(self._collapsed)
        if n == 0:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="clarabel",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=("empty_collapsed_menu",)),
                status="INFEASIBLE",
            )

        x_plus = cp.Variable(n, nonneg=True)
        x_minus = cp.Variable(n, nonneg=True)
        weights = x_plus - x_minus
        long_costs = np.asarray([collapsed.long_cost for collapsed in self._collapsed], dtype=float)
        short_costs = np.asarray([collapsed.short_cost for collapsed in self._collapsed], dtype=float)
        objective = cp.Minimize(long_costs @ x_plus + short_costs @ x_minus)

        target_vec = np.asarray([float(request.tangent_target.get(c, 0.0)) for c in self.coordinate_order], dtype=float)
        if np.linalg.norm(target_vec) <= 1.0e-12:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name="clarabel",
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=("zero_target_direction",)),
                status="INFEASIBLE",
            )

        target_loadings = self._directional_loadings(target_vec)
        nuisance_vectors = [
            np.asarray([float(basis.get(c, 0.0)) for c in self.coordinate_order], dtype=float)
            for basis in request.nuisance_basis
        ]
        nuisance_loadings = (
            np.asarray([self._directional_loadings(vector) for vector in nuisance_vectors], dtype=float)
            if nuisance_vectors
            else np.zeros((0, n), dtype=float)
        )

        constraints: list[cp.Constraint] = []
        names: list[str] = []

        for idx, collapsed in enumerate(self._collapsed):
            constraints.append(x_plus[idx] <= collapsed.long_cap)
            names.append(f"long_cap_{collapsed.instrument_id}")
            constraints.append(x_minus[idx] <= collapsed.short_cap)
            names.append(f"short_cap_{collapsed.instrument_id}")

        constraints.append(target_loadings @ weights >= request.threshold_unit)
        names.append("target_separation")

        if nuisance_loadings.shape[0] > 0:
            constraints.append(cp.norm(nuisance_loadings @ weights, 2) <= float(self.constraints.contamination_rho) * (target_loadings @ weights))
            names.append("contamination_cone")

        linear_rows, linear_rhs, linear_names = self._shared_linear_constraints()
        for row, rhs, name in zip(linear_rows, linear_rhs, linear_names, strict=True):
            coeff_plus = row[:n]
            coeff_minus = row[n:]
            constraints.append(coeff_plus @ x_plus + coeff_minus @ x_minus <= rhs)
            names.append(name)

        for coeffs, rhs, name in self._nuisance_pair_constraints(request.nuisance_basis, request.threshold_unit):
            row = np.asarray(coeffs, dtype=float)
            constraints.append(row @ weights <= rhs)
            names.append(f"{name}_pos")
            constraints.append(-row @ weights <= rhs)
            names.append(f"{name}_neg")

        problem = cp.Problem(objective, constraints)
        installed = {solver.upper() for solver in cp.installed_solvers()}
        solver_sequence = [("clarabel", cp.CLARABEL)]
        if "SCS" in installed:
            solver_sequence.append(("scs", cp.SCS))

        solver_name = "clarabel"
        solver_notes: list[str] = []
        accepted_status: str | None = None
        for idx, (candidate_name, candidate_solver) in enumerate(solver_sequence):
            try:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    problem.solve(solver=candidate_solver, verbose=False)
                warning_notes = tuple(f"solver_warning:{warning.message}" for warning in caught)
            except Exception as exc:  # pragma: no cover
                solver_notes.append(f"{candidate_name}_exception:{exc}")
                continue
            if problem.status == cp.OPTIMAL:
                solver_name = candidate_name
                solver_notes.extend(warning_notes)
                accepted_status = problem.status
                break
            if problem.status == cp.OPTIMAL_INACCURATE and idx + 1 < len(solver_sequence):
                solver_notes.append(f"{candidate_name}_status:{problem.status}")
                solver_notes.extend(warning_notes)
                continue
            if problem.status in {cp.OPTIMAL, cp.OPTIMAL_INACCURATE}:
                solver_name = candidate_name
                solver_notes.extend(warning_notes)
                accepted_status = problem.status
                break
            if problem.status in {cp.INFEASIBLE, cp.INFEASIBLE_INACCURATE, cp.UNBOUNDED, cp.UNBOUNDED_INACCURATE}:
                solver_name = candidate_name
                solver_notes.append(f"{candidate_name}_status:{problem.status}")
                solver_notes.extend(warning_notes)
                accepted_status = None
                break
            solver_notes.append(f"{candidate_name}_status:{problem.status}")

        if accepted_status is None:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name=solver_name,
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=tuple(solver_notes) or (f"solver_status:{problem.status}",)),
                status="INFEASIBLE",
            )

        x_plus_val = np.asarray(x_plus.value, dtype=float)
        x_minus_val = np.asarray(x_minus.value, dtype=float)
        if not np.all(np.isfinite(x_plus_val)) or not np.all(np.isfinite(x_minus_val)):
            return OptimizationResult(
                request_id=request.request_id,
                solver_name=solver_name,
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=tuple(solver_notes) + ("non_finite_solution",)),
                status="INFEASIBLE",
            )
        net_weights = x_plus_val - x_minus_val
        portfolio = {
            collapsed.instrument_id: float(net_weights[idx])
            for idx, collapsed in enumerate(self._collapsed)
            if abs(net_weights[idx]) > 1.0e-9
        }

        dual_values = {}
        active_constraints = []
        for name, constraint in zip(names, constraints, strict=True):
            dual = constraint.dual_value
            if dual is None:
                continue
            dual_scalar = float(np.max(np.atleast_1d(dual)))
            dual_values[name] = dual_scalar
            if dual_scalar > 1.0e-6:
                active_constraints.append(name)

        target_exposure = float(target_loadings @ net_weights)
        nuisance_norm = float(np.linalg.norm(nuisance_loadings @ net_weights)) if nuisance_loadings.size else 0.0
        feasibility_notes: list[str] = []
        if target_exposure + 1.0e-5 < request.threshold_unit:
            feasibility_notes.append(
                f"target_violation:{request.threshold_unit - target_exposure:.8f}"
            )
        if nuisance_loadings.size:
            contamination_limit = float(self.constraints.contamination_rho) * max(target_exposure, 0.0)
            if nuisance_norm > contamination_limit + 1.0e-4:
                feasibility_notes.append(
                    f"contamination_violation:{nuisance_norm - contamination_limit:.8f}"
                )
        for idx, collapsed in enumerate(self._collapsed):
            if x_plus_val[idx] > collapsed.long_cap + 1.0e-6:
                feasibility_notes.append(f"long_cap_violation:{collapsed.instrument_id}")
                break
            if x_minus_val[idx] > collapsed.short_cap + 1.0e-6:
                feasibility_notes.append(f"short_cap_violation:{collapsed.instrument_id}")
                break
        if feasibility_notes:
            return OptimizationResult(
                request_id=request.request_id,
                solver_name=solver_name,
                objective_value=None,
                feasible=False,
                portfolio_weights={},
                dual_values={},
                diagnostics=Diagnostics(notes=tuple(solver_notes) + tuple(feasibility_notes)),
                status="INFEASIBLE",
            )
        return OptimizationResult(
            request_id=request.request_id,
            solver_name=solver_name,
            objective_value=float(problem.value),
            feasible=True,
            portfolio_weights=portfolio,
            dual_values=dual_values,
            diagnostics=Diagnostics(
                primal_feasibility=0.0,
                dual_feasibility=0.0,
                relative_gap=0.0,
                active_constraints=tuple(active_constraints),
                notes=(
                    f"target_exposure={target_exposure:.8f}",
                    f"nuisance_norm={nuisance_norm:.8f}",
                    *tuple(solver_notes),
                ),
            ),
            status="SUCCESS",
        )

    def build_pairwise_matrix_artifact(self, threshold_unit: float = 1.0) -> PairwiseMatrixArtifact:
        world_ids = self.payoff_cube.world_ids
        values: list[list[float | None]] = [[0.0 for _ in world_ids] for _ in world_ids]
        feasible: list[list[bool]] = [[True for _ in world_ids] for _ in world_ids]

        for i, left in enumerate(world_ids):
            for j in range(i + 1, len(world_ids)):
                right = world_ids[j]
                request = PairwiseSeparationRequest(
                    request_id=stable_sha256({"left": left, "right": right, "threshold": threshold_unit}),
                    left_world_id=left,
                    right_world_id=right,
                    threshold_unit=threshold_unit,
                    menu_manifest_id=self.menu.manifest_id,
                    constraint_version=self.constraints.constraint_version,
                )
                result = self.solve_pairwise(request)
                values[i][j] = result.objective_value
                values[j][i] = result.objective_value
                feasible[i][j] = result.feasible
                feasible[j][i] = result.feasible

        payload = {"world_ids": world_ids, "values": values, "feasible": feasible}
        return PairwiseMatrixArtifact(
            artifact_id=stable_sha256(payload),
            world_ids=world_ids,
            values=tuple(tuple(value for value in row) for row in values),
            feasibility_mask=tuple(tuple(value for value in row) for row in feasible),
        )

    def jacobian_by_instrument(self) -> dict[str, dict[str, float]]:
        return dict(self.jacobian_map)

    def _build_pairwise_lp(
        self,
        pair_key: tuple[str, str],
        threshold_unit: float,
    ) -> tuple[np.ndarray, list[tuple[float, float]], np.ndarray, np.ndarray, list[str]]:
        n = len(self._collapsed)
        c = np.asarray(
            [collapsed.long_cost for collapsed in self._collapsed]
            + [collapsed.short_cost for collapsed in self._collapsed],
            dtype=float,
        )
        bounds = [(0.0, collapsed.long_cap) for collapsed in self._collapsed] + [
            (0.0, collapsed.short_cap) for collapsed in self._collapsed
        ]

        rows: list[np.ndarray] = []
        rhs: list[float] = []
        names: list[str] = []

        separation = np.zeros(2 * n, dtype=float)
        for idx, collapsed in enumerate(self._collapsed):
            diff = collapsed.diff_by_pair[pair_key]
            separation[idx] = -diff
            separation[n + idx] = diff
        rows.append(separation)
        rhs.append(-threshold_unit)
        names.append("pairwise_separation")

        linear_rows, linear_rhs, linear_names = self._shared_linear_constraints()
        rows.extend(linear_rows)
        rhs.extend(linear_rhs)
        names.extend(linear_names)

        a_ub = np.asarray(rows, dtype=float)
        b_ub = np.asarray(rhs, dtype=float)
        return c, bounds, a_ub, b_ub, names

    def _shared_linear_constraints(self) -> tuple[list[np.ndarray], list[float], list[str]]:
        n = len(self._collapsed)
        rows: list[np.ndarray] = []
        rhs: list[float] = []
        names: list[str] = []

        premium_row = np.zeros(2 * n, dtype=float)
        for idx, collapsed in enumerate(self._collapsed):
            premium_row[idx] = collapsed.premium_proxy
        rows.append(premium_row)
        rhs.append(float(self.constraints.hard_limits["total_gross_premium"]))
        names.append("total_gross_premium")

        margin_row = np.zeros(2 * n, dtype=float)
        for idx, collapsed in enumerate(self._collapsed):
            margin_row[idx] = collapsed.margin_long
            margin_row[n + idx] = collapsed.margin_short
        rows.append(margin_row)
        rhs.append(float(self.constraints.hard_limits["total_gross_margin"]))
        names.append("total_gross_margin")

        expiry_buckets = sorted({collapsed.expiry_bucket for collapsed in self._collapsed})
        for expiry_bucket in expiry_buckets:
            row = np.zeros(2 * n, dtype=float)
            for idx, collapsed in enumerate(self._collapsed):
                if collapsed.expiry_bucket == expiry_bucket:
                    row[idx] = collapsed.vega_proxy
                    row[n + idx] = collapsed.vega_proxy
            rows.append(row)
            rhs.append(float(self.constraints.hard_limits["per_expiry_gross_vega"]))
            names.append(f"gross_vega_{expiry_bucket}")

        strike_buckets = sorted({collapsed.strike_bucket for collapsed in self._collapsed})
        for strike_bucket in strike_buckets:
            row = np.zeros(2 * n, dtype=float)
            for idx, collapsed in enumerate(self._collapsed):
                if collapsed.strike_bucket == strike_bucket:
                    row[idx] = collapsed.notional_proxy
                    row[n + idx] = collapsed.notional_proxy
            rows.append(row)
            rhs.append(float(self.constraints.hard_limits["per_strike_gross_notional"]))
            names.append(f"gross_notional_{strike_bucket}")

        nearest_bucket = self._nearest_expiry_bucket()
        row = np.zeros(2 * n, dtype=float)
        for idx, collapsed in enumerate(self._collapsed):
            if collapsed.expiry_bucket == nearest_bucket:
                row[idx] = collapsed.gamma_proxy
                row[n + idx] = collapsed.gamma_proxy
        rows.append(row)
        rhs.append(float(self.constraints.hard_limits["nearest_expiry_gross_gamma"]))
        names.append("nearest_expiry_gross_gamma")
        return rows, rhs, names

    def _collapse_economic_duplicates(self) -> tuple[_CollapsedInstrument, ...]:
        payoff_by_instrument = {
            instrument_id: tuple(self.payoff_cube.values[row_idx][idx] for row_idx in range(len(self.payoff_cube.world_ids)))
            for idx, instrument_id in enumerate(self.payoff_cube.instrument_ids)
        }
        signature_map: dict[tuple, _CollapsedInstrument] = {}

        for instrument in self.menu.instruments:
            sensitivities = self.jacobian_map.get(instrument.instrument_id, {})
            long_cost, short_cost = self._objective_coefficients(instrument)
            long_cap, short_cap = self._position_caps(instrument)
            payoff_vector = payoff_by_instrument[instrument.instrument_id]
            diff_by_pair = {
                (left, right): payoff_vector[self.world_index[left]] - payoff_vector[self.world_index[right]]
                for left in self.payoff_cube.world_ids
                for right in self.payoff_cube.world_ids
                if left != right
            }
            collapsed = _CollapsedInstrument(
                asset_class=instrument.asset_class,
                instrument_id=instrument.instrument_id,
                long_cost=long_cost,
                short_cost=short_cost,
                long_cap=long_cap,
                short_cap=short_cap,
                expiry_bucket=instrument.expiry_bucket,
                strike_bucket=instrument.strike_bucket,
                vega_proxy=abs(float(sensitivities.get("a", 0.0))),
                gamma_proxy=abs(float(sensitivities.get("xx", 0.0))),
                premium_proxy=max(float(instrument.current_mid), 0.0),
                margin_long=self._margin_coeff(instrument, side="long"),
                margin_short=self._margin_coeff(instrument, side="short"),
                notional_proxy=max(float(instrument.current_forward * instrument.multiplier), 0.0),
                payoff_vector=tuple(float(x) for x in payoff_vector),
                diff_by_pair=diff_by_pair,
            )
            signature = (
                instrument.asset_class,
                instrument.long_eligible,
                instrument.short_eligible,
                instrument.expiry_bucket,
                instrument.strike_bucket,
                tuple(round(x, 8) for x in collapsed.payoff_vector),
                round(collapsed.long_cost, 8),
                round(collapsed.short_cost, 8),
                round(collapsed.vega_proxy, 8),
                round(collapsed.gamma_proxy, 8),
            )
            incumbent = signature_map.get(signature)
            if incumbent is None:
                signature_map[signature] = collapsed
            else:
                signature_map[signature] = _CollapsedInstrument(
                    asset_class=incumbent.asset_class,
                    instrument_id=incumbent.instrument_id,
                    long_cost=min(incumbent.long_cost, collapsed.long_cost),
                    short_cost=min(incumbent.short_cost, collapsed.short_cost),
                    long_cap=max(incumbent.long_cap, collapsed.long_cap),
                    short_cap=max(incumbent.short_cap, collapsed.short_cap),
                    expiry_bucket=incumbent.expiry_bucket,
                    strike_bucket=incumbent.strike_bucket,
                    vega_proxy=max(incumbent.vega_proxy, collapsed.vega_proxy),
                    gamma_proxy=max(incumbent.gamma_proxy, collapsed.gamma_proxy),
                    premium_proxy=max(incumbent.premium_proxy, collapsed.premium_proxy),
                    margin_long=max(incumbent.margin_long, collapsed.margin_long),
                    margin_short=max(incumbent.margin_short, collapsed.margin_short),
                    notional_proxy=max(incumbent.notional_proxy, collapsed.notional_proxy),
                    payoff_vector=incumbent.payoff_vector,
                    diff_by_pair=incumbent.diff_by_pair,
                )

        return tuple(sorted(signature_map.values(), key=lambda item: item.instrument_id))

    def _directional_loadings(self, direction: np.ndarray) -> np.ndarray:
        return np.asarray(
            [
                float(
                    np.dot(
                        direction,
                        [self.jacobian_map.get(collapsed.instrument_id, {}).get(c, 0.0) for c in self.coordinate_order],
                    )
                )
                for collapsed in self._collapsed
            ],
            dtype=float,
        )

    def _objective_coefficients(self, instrument: MenuInstrument) -> tuple[float, float]:
        financing_rate = float(self.constraints.hard_limits["financing_spread_bps"]) / 10000.0
        horizon_scale = self.horizon_trading_days / 252.0
        long_cost = instrument.entry_cost + instrument.exit_cost_reserve + horizon_scale * financing_rate * instrument.entry_cost

        gross_short_credit = max(2.0 * instrument.current_mid - instrument.entry_cost, 0.0)
        short_credit = float(self.constraints.hard_limits["short_credit_haircut"]) * gross_short_credit
        margin_short = self._margin_coeff(instrument, side="short")
        short_cost = (
            instrument.exit_cost_reserve
            + margin_short
            + horizon_scale * financing_rate * margin_short
            + max(instrument.entry_cost - instrument.current_mid, 0.0)
            - short_credit
        )
        return max(long_cost, 1.0e-8), max(short_cost, 1.0e-8)

    def _position_caps(self, instrument: MenuInstrument) -> tuple[float, float]:
        if instrument.asset_class == "future":
            future_cap = 100.0
            return future_cap, future_cap

        base_cap = max(
            float(self.constraints.hard_limits["per_contract_oi_ratio"]) * max(instrument.open_interest, 0.0),
            1.0,
        )
        long_cap = base_cap if instrument.long_eligible else 0.0
        short_cap = base_cap if instrument.short_eligible else 0.0
        return long_cap, short_cap

    @staticmethod
    def _margin_coeff(instrument: MenuInstrument, side: str) -> float:
        if instrument.asset_class == "future":
            return 0.05 * instrument.current_forward * instrument.multiplier
        if side == "long":
            return 0.0
        return max(instrument.current_mid + 0.20 * instrument.current_forward * instrument.multiplier, instrument.current_mid)

    def _nuisance_pair_constraints(
        self,
        nuisance_basis: tuple[dict[str, float], ...],
        threshold_unit: float,
    ) -> list[tuple[np.ndarray, float, str]]:
        pair_constraints: list[tuple[np.ndarray, float, str]] = []
        seen_axes: set[str] = set()
        for idx, basis in enumerate(nuisance_basis):
            weights = np.asarray([abs(float(basis.get(c, 0.0))) for c in self.coordinate_order], dtype=float)
            if np.linalg.norm(weights) <= 1.0e-12:
                continue
            dominant_axis = self.coordinate_order[int(np.argmax(weights))]
            if dominant_axis in seen_axes:
                continue
            seen_axes.add(dominant_axis)
            pair = self.local_axis_pairs.get(dominant_axis)
            if pair is None:
                continue
            left_id, right_id = pair
            coeffs = np.asarray(
                [collapsed.diff_by_pair[(left_id, right_id)] for collapsed in self._collapsed],
                dtype=float,
            )
            pair_constraints.append(
                (
                    coeffs,
                    float(self.constraints.nuisance_pair_cap_unit) * threshold_unit,
                    f"nuisance_pair_{dominant_axis}_{idx}",
                )
            )
        return pair_constraints

    def _local_axis_pairs(self) -> dict[str, tuple[str, str]]:
        local_nodes = [node for node in self.world_nodes if node.layer == "local"]
        node_lookup = {
            (node.metadata.get("axis"), node.metadata.get("sign"), node.metadata.get("radius")): node
            for node in local_nodes
            if node.metadata.get("axis") and node.metadata.get("axis") != "center"
        }
        if not node_lookup:
            return {}
        smallest_radius = min(
            float(node.metadata["radius"])
            for node in local_nodes
            if node.metadata.get("radius") and node.metadata["radius"] != "0.0"
        )
        radius_label = f"{smallest_radius:.4f}"
        axis_map = {"qx": "x", "qa": "a", "qs": "s", "qtau": "tau"}
        pairs = {}
        for axis_key, coordinate in axis_map.items():
            plus = node_lookup.get((axis_key, "+1", radius_label))
            minus = node_lookup.get((axis_key, "-1", radius_label))
            if plus is not None and minus is not None:
                pairs[coordinate] = (plus.node_id, minus.node_id)
        return pairs

    def _nearest_expiry_bucket(self) -> str:
        def start_day(bucket: str) -> int:
            try:
                return int(bucket.split("-")[0])
            except ValueError:
                return 9999

        return min((collapsed.expiry_bucket for collapsed in self._collapsed), key=start_day)
