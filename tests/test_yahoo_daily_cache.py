from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ewr.services.free_data_audit import FreeDataAuditService
from ewr.services.free_source_ingestion import DeterministicFreeSPXBridgeService
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.yahoo_daily_cache import YahooDailyCacheOrchestrator, is_us_equity_trading_day


class _FakeChain:
    def __init__(self, calls: list[dict[str, object]], puts: list[dict[str, object]]) -> None:
        self.calls = pd.DataFrame(calls)
        self.puts = pd.DataFrame(puts)


class _ClockDrivenTicker:
    def __init__(self, market_ts: int, price: float, scale: float) -> None:
        self.fast_info = {"lastPrice": price, "regularMarketTime": market_ts, "symbol": "^SPX"}
        self.options = ("2026-05-15", "2026-06-19", "2026-07-17")
        self.scale = scale

    def option_chain(self, expiry: str) -> _FakeChain:
        strikes = (5000.0, 5100.0, 5200.0)
        calls = []
        puts = []
        for strike in strikes:
            for target, option_type in ((calls, "C"), (puts, "P")):
                bid = (25.0 + abs(strike - 5000.0) / 50.0) * self.scale
                ask = bid + 1.10
                target.append(
                    {
                        "contractSymbol": f"SPXW{expiry[2:4]}{expiry[5:7]}{expiry[8:10]}{option_type}{int(strike * 1000):08d}",
                        "lastTradeDate": datetime.fromtimestamp(self.fast_info["regularMarketTime"], tz=timezone.utc),
                        "strike": strike,
                        "lastPrice": (bid + ask) / 2.0,
                        "bid": bid,
                        "ask": ask,
                        "volume": 200.0,
                        "openInterest": 1500,
                        "impliedVolatility": 0.20,
                    }
                )
        return _FakeChain(calls, puts)


class _MutableClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def __call__(self) -> datetime:
        return self.current


def test_trading_day_calendar_skips_weekends_and_holidays() -> None:
    assert is_us_equity_trading_day(datetime(2026, 4, 24, tzinfo=timezone.utc).date()) is True
    assert is_us_equity_trading_day(datetime(2026, 4, 25, tzinfo=timezone.utc).date()) is False
    assert is_us_equity_trading_day(datetime(2026, 12, 25, tzinfo=timezone.utc).date()) is False


def test_daily_yahoo_cache_runner_logs_valid_snapshots_and_attempts_study(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    clock = _MutableClock(datetime(2026, 4, 20, 20, 35, tzinfo=timezone.utc))
    scale_holder = {"scale": 1.0}

    def ticker_factory(symbol: str) -> _ClockDrivenTicker:
        return _ClockDrivenTicker(
            market_ts=int(clock.current.timestamp()),
            price=5000.0 * scale_holder["scale"],
            scale=scale_holder["scale"],
        )

    bridge = DeterministicFreeSPXBridgeService(artifact_root, yahoo_ticker_factory=ticker_factory)
    audit = FreeDataAuditService(artifact_root)
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root)
    orchestrator = YahooDailyCacheOrchestrator(
        artifact_root=artifact_root,
        cache_id="yahoo-live-spx-daily",
        study_id_prefix="yahoo-live-spx-daily-study",
        min_menu_instruments=10,
        min_valid_snapshots_for_study=5,
        bridge_service=bridge,
        audit_service=audit,
        runner=runner,
        now_provider=clock,
    )

    last_result = None
    for idx, day in enumerate((20, 21, 22, 24, 27), start=1):
        clock.current = datetime(2026, 4, day, 20, 35, tzinfo=timezone.utc)
        scale_holder["scale"] = 1.0 + idx * 0.03
        last_result = orchestrator.run_once()

    assert last_result is not None
    assert last_result.run_artifact.valid_for_matched_pair_pool is True
    assert last_result.pool_artifact is not None
    assert len(last_result.pool_artifact.valid_snapshot_ids) == 5
    assert last_result.study_attempt_artifact is not None
    assert last_result.study_attempt_artifact.study_id.startswith("yahoo-live-spx-daily-study-")
    assert Path(last_result.event_artifact_path).exists()
    assert Path(last_result.log_path).exists()

    lines = [json.loads(line) for line in Path(last_result.log_path).read_text(encoding="utf-8").splitlines()]
    assert any(line["status"] == "captured_valid_snapshot" for line in lines)
    assert any(line["status"] == "study_attempt_completed" for line in lines)
