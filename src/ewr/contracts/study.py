from __future__ import annotations

from dataclasses import dataclass, field

from ewr.contracts.market_data import FutureQuote, OptionNormalizedQuote, OptionRawQuote
from ewr.contracts.world import ChartPoint


@dataclass(frozen=True)
class HistoricalSnapshotInput:
    snapshot_id: str
    snapshot_ts: str
    market: str
    option_raw_quotes: tuple[OptionRawQuote, ...] = field(default_factory=tuple)
    option_normalized_quotes: tuple[OptionNormalizedQuote, ...] = field(default_factory=tuple)
    future_quotes: tuple[FutureQuote, ...] = field(default_factory=tuple)
    historical_chart_points: tuple[ChartPoint, ...] = field(default_factory=tuple)
    source_artifact_ids: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class HistoricalStudyManifest:
    study_id: str
    market: str
    horizon_trading_days: int
    primary_budget: float
    snapshot_ids: tuple[str, ...]
    code_commit: str
