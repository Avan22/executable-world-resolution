from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from ewr.contracts.common import Diagnostics


@dataclass(frozen=True)
class MenuInstrument:
    instrument_id: str
    asset_class: str
    long_eligible: bool
    short_eligible: bool
    entry_cost: float
    exit_cost_reserve: float
    impact_bucket: str
    expiry_bucket: str
    strike_bucket: str
    current_mid: float
    multiplier: float
    open_interest: float
    average_daily_volume: float
    days_to_expiry: int
    current_forward: float
    metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class MenuManifest:
    manifest_id: str
    market: str
    snapshot_ts: str
    chart_version: str
    instruments: tuple[MenuInstrument, ...]
    dropped_instruments: Mapping[str, str]


@dataclass(frozen=True)
class ConstraintSet:
    constraint_version: str
    budget_ladder: tuple[float, ...]
    contamination_rho: float
    nuisance_pair_cap_unit: float
    hard_limits: Mapping[str, float]
    soft_limits: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class PairwiseSeparationRequest:
    request_id: str
    left_world_id: str
    right_world_id: str
    threshold_unit: float
    menu_manifest_id: str
    constraint_version: str


@dataclass(frozen=True)
class ThesisIsolationRequest:
    request_id: str
    thesis_id: str
    tangent_target: Mapping[str, float]
    nuisance_basis: tuple[Mapping[str, float], ...]
    threshold_unit: float
    menu_manifest_id: str
    constraint_version: str


@dataclass(frozen=True)
class OptimizationResult:
    request_id: str
    solver_name: str
    objective_value: float | None
    feasible: bool
    portfolio_weights: Mapping[str, float]
    dual_values: Mapping[str, float]
    diagnostics: Diagnostics
    status: str
