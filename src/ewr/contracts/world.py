from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class ChartPoint:
    x: float
    a: float
    s: float
    tau: float


@dataclass(frozen=True)
class QuantileChartPoint:
    qx: float
    qa: float
    qs: float
    qtau: float


@dataclass(frozen=True)
class WorldNode:
    node_id: str
    layer: str
    horizon_trading_days: int
    chart_point: ChartPoint
    quantile_chart_point: QuantileChartPoint
    construction_method: str
    parent_snapshot_ts: str
    metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class CompletedSurfaceNode:
    node_id: str
    completion_version: str
    fit_status: str
    objective_value: float
    residual_anchor_distance: float
    arbitrage_checks: Mapping[str, bool]
    surface_payload: Mapping[str, float]


@dataclass(frozen=True)
class JacobianRecord:
    node_id: str
    instrument_id: str
    derivatives: Mapping[str, float]

