from __future__ import annotations

from datetime import datetime
from typing import Protocol

from ewr.contracts.market_data import FutureQuote, OptionNormalizedQuote
from ewr.contracts.optimization import MenuInstrument, MenuManifest
from ewr.registry.hash_utils import stable_sha256


class InstrumentMenuCompiler(Protocol):
    def compile_menu(
        self,
        option_quotes: tuple[OptionNormalizedQuote, ...],
        future_quotes: tuple[FutureQuote, ...],
    ) -> MenuManifest: ...


class DeterministicMenuCompiler:
    def __init__(self, market: str, chart_version: str) -> None:
        self.market = market
        self.chart_version = chart_version

    @staticmethod
    def _option_sort_key(quote: OptionNormalizedQuote) -> tuple[int, float, int, int]:
        width_pct = quote.width_pct_mid if quote.width_pct_mid is not None else 1.0e9
        return (1 if quote.stale else 0, width_pct, -quote.open_interest, -quote.volume)

    @staticmethod
    def _future_sort_key(quote: FutureQuote) -> tuple[float, str]:
        return (quote.mid, quote.expiry)

    @staticmethod
    def _days_to_expiry(snapshot_ts: str, expiry: str) -> int:
        snapshot_date = snapshot_ts[:10]
        try:
            expiry_date = datetime.fromisoformat(expiry).date()
        except ValueError:
            if len(expiry) == 7:
                year, month = expiry.split("-")
                expiry_date = datetime(int(year), int(month), 28).date()
            else:
                expiry_date = datetime.fromisoformat(snapshot_date).date()
        snap_date = datetime.fromisoformat(snapshot_date).date()
        return max((expiry_date - snap_date).days, 0)

    def compile_menu(
        self,
        option_quotes: tuple[OptionNormalizedQuote, ...],
        future_quotes: tuple[FutureQuote, ...],
    ) -> MenuManifest:
        deduped_options: dict[str, OptionNormalizedQuote] = {}
        dropped: dict[str, str] = {}

        for quote in sorted(option_quotes, key=lambda q: q.instrument_id):
            incumbent = deduped_options.get(quote.instrument_id)
            if incumbent is None or self._option_sort_key(quote) < self._option_sort_key(incumbent):
                if incumbent is not None:
                    dropped[f"{quote.instrument_id}#duplicate"] = "duplicate_lower_quality_quote_dropped"
                deduped_options[quote.instrument_id] = quote
            else:
                dropped[f"{quote.instrument_id}#duplicate"] = "duplicate_lower_quality_quote_dropped"

        instruments: list[MenuInstrument] = []
        snapshot_ts = ""

        for quote in sorted(deduped_options.values(), key=lambda q: q.instrument_id):
            snapshot_ts = quote.snapshot_ts
            if not quote.long_eligible and not quote.short_eligible:
                dropped[quote.instrument_id] = "ineligible_after_normalization"
                continue
            instruments.append(
                MenuInstrument(
                    instrument_id=quote.instrument_id,
                    asset_class="option",
                    long_eligible=quote.long_eligible,
                    short_eligible=quote.short_eligible,
                    entry_cost=quote.ask * 100.0,
                    exit_cost_reserve=max(quote.width * 50.0, 0.0),
                    impact_bucket=quote.wing_bucket,
                    expiry_bucket=quote.expiry_bucket,
                    strike_bucket=quote.wing_bucket,
                    current_mid=quote.mid * 100.0,
                    multiplier=100.0,
                    open_interest=float(quote.open_interest),
                    average_daily_volume=float(quote.volume),
                    days_to_expiry=self._days_to_expiry(quote.snapshot_ts, quote.expiry),
                    current_forward=float(quote.strike),
                    metadata={
                        "contract_root": quote.contract_root or quote.underlying,
                        "option_type": quote.option_type,
                        "expiry": quote.expiry,
                        "strike": str(quote.strike),
                    },
                )
            )

        for future in sorted(future_quotes, key=lambda q: (q.expiry, q.symbol)):
            snapshot_ts = snapshot_ts or future.snapshot_ts
            instruments.append(
                MenuInstrument(
                    instrument_id=future.instrument_id,
                    asset_class="future",
                    long_eligible=True,
                    short_eligible=True,
                    entry_cost=max((future.ask - future.bid) * 0.5, 0.0),
                    exit_cost_reserve=max((future.ask - future.bid) * 0.5, 0.0),
                    impact_bucket="future",
                    expiry_bucket=future.expiry,
                    strike_bucket="future",
                    current_mid=float(future.mid * 50.0),
                    multiplier=50.0,
                    open_interest=float(future.volume or 0.0),
                    average_daily_volume=float(future.volume or 0.0),
                    days_to_expiry=self._days_to_expiry(future.snapshot_ts, f"{future.expiry}-28" if len(future.expiry) == 7 else future.expiry),
                    current_forward=float(future.mid),
                    metadata={"symbol": future.symbol},
                )
            )

        instruments_tuple = tuple(sorted(instruments, key=lambda i: i.instrument_id))
        manifest_seed = {
            "market": self.market,
            "snapshot_ts": snapshot_ts,
            "chart_version": self.chart_version,
            "instrument_ids": [instrument.instrument_id for instrument in instruments_tuple],
            "dropped": dropped,
        }
        manifest_id = stable_sha256(manifest_seed)
        return MenuManifest(
            manifest_id=manifest_id,
            market=self.market,
            snapshot_ts=snapshot_ts,
            chart_version=self.chart_version,
            instruments=instruments_tuple,
            dropped_instruments=dict(sorted(dropped.items())),
        )
