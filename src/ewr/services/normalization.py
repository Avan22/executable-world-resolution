from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ewr.contracts.market_data import OptionNormalizedQuote, OptionRawQuote


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    return datetime.fromisoformat(normalized)


def _days_to_expiry(snapshot_ts: str, expiry: str) -> int:
    snap = _parse_ts(snapshot_ts)
    exp = datetime.fromisoformat(f"{expiry}T00:00:00+00:00")
    if snap is None:
        return 0
    return max((exp.date() - snap.date()).days, 0)


def _expiry_bucket(dte: int) -> str:
    if dte <= 16:
        return "10-16"
    if dte <= 24:
        return "17-24"
    if dte <= 35:
        return "25-35"
    if dte <= 45:
        return "36-45"
    return "46-60"


def _wing_bucket(strike: float, forward: float) -> str:
    if forward <= 0:
        return "unknown"
    m = strike / forward
    if m < 0.85:
        return "deep_downside_wing"
    if m < 0.95:
        return "downside_wing"
    if m <= 1.05:
        return "near_atm"
    if m <= 1.15:
        return "upside_wing"
    return "deep_upside_wing"


@dataclass(frozen=True)
class NormalizationPolicy:
    min_open_interest_for_shorts: int
    min_daily_volume_for_shorts: int
    max_mid_width_pct_atm: float
    max_mid_width_pct_wings: float
    max_snapshot_deviation_seconds: int


class QuoteNormalizer:
    def __init__(self, policy: NormalizationPolicy) -> None:
        self.policy = policy

    def normalize_option(self, quote: OptionRawQuote, forward: float) -> OptionNormalizedQuote:
        mid = (quote.bid + quote.ask) / 2.0 if quote.bid is not None and quote.ask is not None else 0.0
        width = max(quote.ask - quote.bid, 0.0)
        width_pct_mid = (width / mid) if mid > 0 else None

        snapshot_dt = _parse_ts(quote.snapshot_ts)
        quote_dt = _parse_ts(quote.quote_ts)
        stale = False
        if snapshot_dt is not None and quote_dt is not None:
            stale = abs((snapshot_dt - quote_dt).total_seconds()) > self.policy.max_snapshot_deviation_seconds

        dte = _days_to_expiry(quote.snapshot_ts, quote.expiry)
        expiry_bucket = _expiry_bucket(dte)
        wing_bucket = _wing_bucket(quote.strike, forward)
        width_limit = (
            self.policy.max_mid_width_pct_atm if wing_bucket == "near_atm" else self.policy.max_mid_width_pct_wings
        )

        has_quality_width = width_pct_mid is not None and width_pct_mid <= width_limit
        long_eligible = quote.ask > 0 and not stale and has_quality_width
        short_eligible = (
            quote.bid > 0
            and not stale
            and has_quality_width
            and (quote.open_interest or 0) >= self.policy.min_open_interest_for_shorts
            and (quote.volume or 0) >= self.policy.min_daily_volume_for_shorts
        )

        flags: list[str] = []
        if stale:
            flags.append("stale_quote")
        if not has_quality_width:
            flags.append("width_rejected")
        if (quote.open_interest or 0) < self.policy.min_open_interest_for_shorts:
            flags.append("insufficient_open_interest_for_shorts")
        if (quote.volume or 0) < self.policy.min_daily_volume_for_shorts:
            flags.append("insufficient_volume_for_shorts")
        if quote.bid <= 0:
            flags.append("non_positive_bid")

        contract_root = (quote.contract_root or quote.underlying).upper()
        instrument_id = f"{quote.underlying}:{contract_root}:{quote.expiry}:{quote.option_type}:{quote.strike:.4f}"
        return OptionNormalizedQuote(
            instrument_id=instrument_id,
            snapshot_ts=quote.snapshot_ts,
            underlying=quote.underlying,
            contract_root=contract_root,
            option_type=quote.option_type,
            expiry=quote.expiry,
            strike=quote.strike,
            bid=quote.bid,
            ask=quote.ask,
            mid=mid,
            width=width,
            width_pct_mid=width_pct_mid,
            volume=quote.volume or 0,
            open_interest=quote.open_interest or 0,
            stale=stale,
            short_eligible=short_eligible,
            long_eligible=long_eligible,
            wing_bucket=wing_bucket,
            expiry_bucket=expiry_bucket,
            delta_proxy=None,
            quality_flags=tuple(flags),
        )
