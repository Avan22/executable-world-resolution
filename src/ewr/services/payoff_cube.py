from __future__ import annotations

from math import exp, log, sqrt

import numpy as np

from ewr.contracts.artifacts import JacobianCubeArtifact, PayoffCubeArtifact
from ewr.contracts.market_data import SurfaceFitRecord
from ewr.contracts.optimization import MenuManifest
from ewr.contracts.world import CompletedSurfaceNode, JacobianRecord, WorldNode
from ewr.registry.hash_utils import stable_sha256
from ewr.services.surface_world import _black_forward_price


class DeterministicPayoffCubeBuilder:
    def __init__(self, horizon_trading_days: int, fit: SurfaceFitRecord) -> None:
        self.horizon_trading_days = horizon_trading_days
        self.fit = fit

    def build(
        self,
        menu: MenuManifest,
        world_nodes: tuple[WorldNode, ...],
        completed_nodes: tuple[CompletedSurfaceNode, ...],
    ) -> PayoffCubeArtifact:
        completed_by_id = {node.node_id: node for node in completed_nodes}
        instrument_ids = tuple(instrument.instrument_id for instrument in menu.instruments)
        world_ids = tuple(node.node_id for node in world_nodes)

        rows: list[tuple[float, ...]] = []
        for node in world_nodes:
            completed = completed_by_id[node.node_id]
            node_forward = self._node_forward(node)
            row = []
            for instrument in menu.instruments:
                row.append(self._value_instrument(instrument, node_forward, completed))
            rows.append(tuple(float(x) for x in row))

        center_world_id = self._center_world_id(world_nodes)
        payload = {
            "world_ids": world_ids,
            "instrument_ids": instrument_ids,
            "values": rows,
            "center_world_id": center_world_id,
        }
        return PayoffCubeArtifact(
            artifact_id=stable_sha256(payload),
            world_ids=world_ids,
            instrument_ids=instrument_ids,
            values=tuple(rows),
            center_world_id=center_world_id,
        )

    def build_local_jacobian(
        self,
        payoff_cube: PayoffCubeArtifact,
        world_nodes: tuple[WorldNode, ...],
    ) -> JacobianCubeArtifact:
        center_node = next(node for node in world_nodes if node.node_id == payoff_cube.center_world_id)
        local_nodes = [node for node in world_nodes if node.layer == "local"]
        payoff_by_world = {
            world_id: dict(zip(payoff_cube.instrument_ids, values, strict=True))
            for world_id, values in zip(payoff_cube.world_ids, payoff_cube.values, strict=True)
        }

        node_lookup = {
            (node.metadata.get("axis"), node.metadata.get("sign"), node.metadata.get("radius")): node
            for node in local_nodes
            if node.metadata.get("axis") and node.metadata.get("axis") != "center"
        }
        axis_map = {"qx": "x", "qa": "a", "qs": "s", "qtau": "tau"}
        smallest_radius = min(
            float(node.metadata["radius"])
            for node in local_nodes
            if node.metadata.get("radius") and node.metadata["radius"] != "0.0"
        )
        radius_label = f"{smallest_radius:.4f}"

        records: list[JacobianRecord] = []
        for instrument_id in payoff_cube.instrument_ids:
            derivatives: dict[str, float] = {}
            center_value = payoff_by_world[center_node.node_id][instrument_id]
            for axis_key, coordinate in axis_map.items():
                plus_node = node_lookup[(axis_key, "+1", radius_label)]
                minus_node = node_lookup[(axis_key, "-1", radius_label)]
                x_coords = np.asarray(
                    [
                        getattr(minus_node.chart_point, coordinate),
                        getattr(center_node.chart_point, coordinate),
                        getattr(plus_node.chart_point, coordinate),
                    ],
                    dtype=float,
                )
                y_values = np.asarray(
                    [
                        payoff_by_world[minus_node.node_id][instrument_id],
                        center_value,
                        payoff_by_world[plus_node.node_id][instrument_id],
                    ],
                    dtype=float,
                )
                degree = 2 if np.unique(x_coords).size >= 3 else 1
                coeffs = np.polyfit(x_coords, y_values, deg=degree)
                if degree == 2:
                    a2, a1, _ = coeffs
                    derivatives[coordinate] = float(2.0 * a2 * getattr(center_node.chart_point, coordinate) + a1)
                    if coordinate == "x":
                        derivatives["xx"] = float(2.0 * a2)
                else:
                    slope, _ = coeffs
                    derivatives[coordinate] = float(slope)
                    if coordinate == "x":
                        derivatives["xx"] = 0.0
            records.append(
                JacobianRecord(
                    node_id=center_node.node_id,
                    instrument_id=instrument_id,
                    derivatives=derivatives,
                )
            )

        payload = {
            "center_world_id": center_node.node_id,
            "records": [
                {"instrument_id": record.instrument_id, "derivatives": record.derivatives}
                for record in records
            ],
        }
        return JacobianCubeArtifact(
            artifact_id=stable_sha256(payload),
            center_world_id=center_node.node_id,
            records=tuple(records),
        )

    def _center_world_id(self, world_nodes: tuple[WorldNode, ...]) -> str:
        for node in world_nodes:
            if node.layer == "local" and node.metadata.get("axis") == "center":
                return node.node_id
        raise ValueError("local center node not found")

    def _node_forward(self, node: WorldNode) -> float:
        base_forward = float(self.fit.parameter_blob["base_forward"])
        return float(base_forward * exp(node.chart_point.x))

    def _value_instrument(self, instrument, node_forward: float, completed: CompletedSurfaceNode) -> float:
        if instrument.asset_class == "future":
            return float(node_forward * instrument.multiplier)

        strike = float(instrument.metadata["strike"])
        option_type = instrument.metadata["option_type"].upper()
        remaining_days = max(instrument.days_to_expiry - self.horizon_trading_days, 1)
        maturity = remaining_days / 365.0
        if remaining_days <= 1:
            intrinsic = max(node_forward - strike, 0.0) if option_type == "C" else max(strike - node_forward, 0.0)
            return float(intrinsic * instrument.multiplier)

        total_variance = self._interpolate_total_variance(completed.surface_payload, remaining_days, log(strike / node_forward))
        vol = sqrt(max(total_variance / maturity, 1.0e-12))
        price = _black_forward_price(node_forward, strike, vol, maturity, option_type == "C")
        return float(price * instrument.multiplier)

    @staticmethod
    def _interpolate_total_variance(surface_payload: dict | object, remaining_days: int, log_moneyness: float) -> float:
        payload = dict(surface_payload)
        tenor_grid = np.asarray([1.0, 14.0, 30.0, 60.0], dtype=float)
        theta_14 = float(payload["theta_14"])
        linear_14 = float(payload["linear_14"])
        curvature_14 = float(payload["curvature_14"])

        theta_grid = np.asarray(
            [
                max(theta_14 / 14.0, 1.0e-8),
                theta_14,
                float(payload["theta_30"]),
                float(payload["theta_60"]),
            ],
            dtype=float,
        )
        linear_grid = np.asarray(
            [
                max(linear_14 / 14.0, 0.0),
                linear_14,
                float(payload["linear_30"]),
                float(payload["linear_60"]),
            ],
            dtype=float,
        )
        curvature_grid = np.asarray(
            [
                max(curvature_14 / 14.0, 1.0e-8),
                curvature_14,
                float(payload["curvature_30"]),
                float(payload["curvature_60"]),
            ],
            dtype=float,
        )
        x = np.sqrt(tenor_grid)
        xp = sqrt(float(np.clip(remaining_days, 1.0, 60.0)))
        theta = float(np.interp(xp, x, theta_grid, left=theta_grid[0], right=theta_grid[-1]))
        linear = float(np.interp(xp, x, linear_grid, left=linear_grid[0], right=linear_grid[-1]))
        curvature = float(np.interp(xp, x, curvature_grid, left=curvature_grid[0], right=curvature_grid[-1]))
        total_variance = theta - linear * log_moneyness + curvature * log_moneyness * log_moneyness
        return float(max(total_variance, 1.0e-8))
