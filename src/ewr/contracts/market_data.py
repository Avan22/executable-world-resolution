from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class OptionRawQuote:
    snapshot_ts: str
    source: str
    underlying: str
    option_type: str
    expiry: str
    strike: float
    bid: float
    ask: float
    last: float | None
    volume: int | None
    open_interest: int | None
    quote_ts: str | None
    exchange: str | None
    contract_root: str | None = None
    contract_symbol: str | None = None
    underlying_bid: float | None = None
    underlying_ask: float | None = None
    active_underlying_price: float | None = None
    multiplier: float = 100.0
    currency: str = "USD"


@dataclass(frozen=True)
class OptionNormalizedQuote:
    instrument_id: str
    snapshot_ts: str
    underlying: str
    option_type: str
    expiry: str
    strike: float
    bid: float
    ask: float
    mid: float
    width: float
    width_pct_mid: float | None
    volume: int
    open_interest: int
    stale: bool
    short_eligible: bool
    long_eligible: bool
    wing_bucket: str
    expiry_bucket: str
    delta_proxy: float | None
    contract_root: str | None = None
    quality_flags: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class FutureQuote:
    instrument_id: str
    snapshot_ts: str
    symbol: str
    expiry: str
    bid: float
    ask: float
    mid: float
    volume: int | None = None
    source: str | None = None


@dataclass(frozen=True)
class FundingCurvePoint:
    snapshot_ts: str
    tenor_days: int
    annualized_rate: float
    source: str


@dataclass(frozen=True)
class SurfaceFitRecord:
    snapshot_ts: str
    underlying: str
    chart_version: str
    surface_model: str
    fit_status: str
    objective_value: float
    parameter_blob: Mapping[str, float]
    arbitrage_checks: Mapping[str, bool]
    residual_summary: Mapping[str, float]
