from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from ewr.reports.free_source_structural_report import FreeSourceStructuralReportBuilder
from ewr.services.free_source_ingestion import DeterministicFreeSPXBridgeService
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner


def _history() -> tuple[dict[str, float], ...]:
    rows = []
    for idx in range(60):
        z = (idx - 30) / 30.0
        rows.append({"x": 0.020 * z, "a": 0.040 + 0.007 * z, "s": 0.030 + 0.010 * z, "tau": 0.012 + 0.003 * z})
    return tuple(rows)


def _write_history_csv(path: Path) -> None:
    headers = ("x", "a", "s", "tau")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(_history())


def _write_lean_universe(path: Path, *, snapshot_date: str, scale: float) -> None:
    expiries = ("2026-05-22", "2026-06-19", "2026-07-17")
    strikes = (5000.0, 5100.0, 5200.0)
    rows = [
        {
            "#expiry": "",
            "strike": "",
            "right": "",
            "open": "5000.0",
            "high": "5002.0",
            "low": "4998.0",
            "close": f"{5000.0 * scale:.2f}",
            "volume": "0",
            "open_interest": "",
            "implied_volatility": "",
            "delta": "",
            "gamma": "",
            "vega": "",
            "theta": "",
            "rho": "",
        }
    ]
    for expiry in expiries:
        for strike in strikes:
            for right in ("C", "P"):
                rows.append(
                    {
                        "#expiry": expiry.replace("-", ""),
                        "strike": f"{strike:.0f}",
                        "right": right,
                        "open": "10.0",
                        "high": "12.0",
                        "low": "9.0",
                        "close": "11.0",
                        "volume": "500",
                        "open_interest": "2500",
                        "implied_volatility": "0.20",
                        "delta": "0.5",
                        "gamma": "0.01",
                        "vega": "1.0",
                        "theta": "-1.0",
                        "rho": "0.1",
                    }
                )
    headers = tuple(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _write_lean_quote_archive(path: Path, *, snapshot_date: str, scale: float, root: str = "spx") -> None:
    expiries = ("20260522", "20260619", "20260717")
    strikes = (5000.0, 5100.0, 5200.0)
    date_token = snapshot_date.replace("-", "")
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for expiry in expiries:
            for strike in strikes:
                strike_token = f"{int(strike * 10000):08d}"
                for right in ("call", "put"):
                    intrinsic = max(0.0, 5000.0 - strike) if right == "put" else max(0.0, strike - 5000.0)
                    bid = (30.0 + intrinsic / 25.0) * scale
                    ask = bid + 1.5
                    member = f"{date_token}_{root}_minute_quote_european_{right}_{strike_token}_{expiry}.csv"
                    lines = [
                        f"34200000,{int((bid - 0.5) * 10000)},0,0,{int(bid * 10000)},10,{int((ask - 0.5) * 10000)},0,0,{int(ask * 10000)},10",
                        f"57540000,{int((bid + 0.1) * 10000)},0,0,{int((bid + 0.2) * 10000)},10,{int((ask + 0.1) * 10000)},0,0,{int((ask + 0.2) * 10000)},10",
                    ]
                    archive.writestr(member, "\n".join(lines) + "\n")


def _write_index_daily(path: Path) -> None:
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("spx.csv", "20260501 00:00,5000,5002,4998,5000,1000\n20260508 00:00,5050,5052,5048,5050,1000\n")


def _write_generic_csv(path: Path, *, snapshot_date: str, scale: float) -> None:
    expiries = ("2026-05-22", "2026-06-19", "2026-07-17")
    strikes = (5000.0, 5100.0, 5200.0)
    rows = []
    for expiry in expiries:
        for strike in strikes:
            for option_type in ("C", "P"):
                bid = (28.0 + abs(strike - 5000.0) / 40.0) * scale
                ask = bid + 1.25
                rows.append(
                    {
                        "Quote Date": snapshot_date,
                        "Contract Symbol": f"SPXW{expiry[2:4]}{expiry[5:7]}{expiry[8:10]}{option_type}{int(strike * 1000):08d}",
                        "Expiration": expiry,
                        "Strike": f"{strike:.2f}",
                        "Option Type": option_type,
                        "Bid": f"{bid:.4f}",
                        "Ask": f"{ask:.4f}",
                        "Last Price": f"{(bid + ask) / 2.0:.4f}",
                        "Volume": "400",
                        "Open Interest": "3000",
                        "Regular Market Price": f"{5000.0 * scale:.2f}",
                    }
                )
    headers = tuple(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


class _FakeChain:
    def __init__(self, calls: list[dict[str, object]], puts: list[dict[str, object]]) -> None:
        self.calls = pd.DataFrame(calls)
        self.puts = pd.DataFrame(puts)


class _FakeTicker:
    def __init__(self, *, market_ts: int, price: float, scale: float) -> None:
        self.fast_info = {"lastPrice": price, "regularMarketTime": market_ts, "symbol": "^SPX"}
        self.options = ("2026-05-22", "2026-06-19", "2026-07-17")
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


def test_free_bridge_builds_lean_and_generic_packages_and_report(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    history_path = tmp_path / "history.csv"
    _write_history_csv(history_path)
    history = DeterministicFreeSPXBridgeService.load_chart_history(history_path)

    quote_a = tmp_path / "20260501_quote_european.zip"
    quote_b = tmp_path / "20260508_quote_european.zip"
    universe_a = tmp_path / "20260501.csv"
    universe_b = tmp_path / "20260508.csv"
    index_daily = tmp_path / "spx.zip"
    _write_lean_quote_archive(quote_a, snapshot_date="2026-05-01", scale=1.0)
    _write_lean_quote_archive(quote_b, snapshot_date="2026-05-08", scale=1.2)
    _write_lean_universe(universe_a, snapshot_date="2026-05-01", scale=1.0)
    _write_lean_universe(universe_b, snapshot_date="2026-05-08", scale=1.01)
    _write_index_daily(index_daily)

    service = DeterministicFreeSPXBridgeService(artifact_root)
    manifest, package = service.build_lean_study_package(
        study_id="free-lean-study",
        quote_archive_paths=(quote_a, quote_b),
        universe_paths=(universe_a, universe_b),
        index_daily_path=index_daily,
        selector="15:59",
        historical_chart_points=history,
    )
    assert manifest.study_id == "free-lean-study"
    assert len(manifest.snapshot_ids) == 2
    assert Path(package.manifest_path).exists()

    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=artifact_root)
    flagship, _, _ = runner.materialize_from_input_manifest(package.manifest_path)
    assert flagship.snapshot_ids == manifest.snapshot_ids

    generic_a = tmp_path / "generic_20260515.csv"
    generic_b = tmp_path / "generic_20260522.csv"
    _write_generic_csv(generic_a, snapshot_date="2026-05-15", scale=1.0)
    _write_generic_csv(generic_b, snapshot_date="2026-05-22", scale=1.1)
    generic_manifest, _ = service.build_generic_csv_study_package(
        study_id="free-generic-study",
        source_paths=(generic_a, generic_b),
        source_label="market_chameleon",
        selector="16:00",
        historical_chart_points=history,
    )
    assert generic_manifest.snapshot_ids == ("2026-05-15", "2026-05-22")

    report = FreeSourceStructuralReportBuilder(artifact_root).build(study_id="free-lean-study")
    assert Path(report.pdf_path).exists()
    markdown = Path(report.markdown_path).read_text(encoding="utf-8")
    assert "EWR Free-Source Structural Report" in markdown
    assert "Capability Matrix" in markdown


def test_free_bridge_caches_yahoo_and_builds_package(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    history_path = tmp_path / "history.csv"
    _write_history_csv(history_path)
    history = DeterministicFreeSPXBridgeService.load_chart_history(history_path)

    def factory(symbol: str) -> _FakeTicker:
        if symbol.endswith("A"):
            return _FakeTicker(market_ts=1776916800, price=5000.0, scale=1.0)
        if symbol.endswith("B"):
            return _FakeTicker(market_ts=1777521600, price=5050.0, scale=1.1)
        return _FakeTicker(market_ts=1778126400, price=5100.0, scale=1.2)

    service = DeterministicFreeSPXBridgeService(artifact_root, yahoo_ticker_factory=factory)
    first = service.cache_yahoo_current_snapshot(
        cache_id="yahoo-free",
        symbol="^SPXA",
        historical_chart_points=history,
    )
    second = service.cache_yahoo_current_snapshot(
        cache_id="yahoo-free",
        symbol="^SPXB",
        historical_chart_points=history,
    )
    third = service.cache_yahoo_current_snapshot(
        cache_id="yahoo-free",
        symbol="^SPXC",
        historical_chart_points=history,
    )
    assert first.snapshot_id != second.snapshot_id
    assert len({first.snapshot_id, second.snapshot_id, third.snapshot_id}) == 3
    assert Path(first.raw_payload_path).exists()
    assert Path(second.canonical_csv_path).exists()

    manifest, package = service.build_yahoo_cached_study_package(
        study_id="yahoo-cached-study",
        cache_id="yahoo-free",
    )
    assert manifest.snapshot_ids == tuple(sorted((first.snapshot_id, second.snapshot_id, third.snapshot_id)))
    assert Path(package.manifest_path).exists()

    selected_manifest, _ = service.build_yahoo_cached_study_package(
        study_id="yahoo-cached-selected",
        cache_id="yahoo-free",
        snapshot_ids=(first.snapshot_id, third.snapshot_id),
    )
    assert selected_manifest.snapshot_ids == tuple(sorted((first.snapshot_id, third.snapshot_id)))
    source_payload = json.loads((artifact_root / "public_ingestion" / "yahoo-cached-study" / "source_artifacts.json").read_text(encoding="utf-8"))
    assert source_payload[0]["source_type"] == "yahoo_finance_live_chain"


def test_free_bridge_merges_same_day_archives_and_preserves_roots(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    history_path = tmp_path / "history.csv"
    _write_history_csv(history_path)
    history = DeterministicFreeSPXBridgeService.load_chart_history(history_path)

    spx_archive = tmp_path / "20260501_spx_quote_european.zip"
    spxw_archive = tmp_path / "20260501_spxw_quote_european.zip"
    next_day_archive = tmp_path / "20260508_spx_quote_european.zip"
    universe = tmp_path / "20260501.csv"
    universe_next = tmp_path / "20260508.csv"
    index_daily = tmp_path / "spx.zip"
    _write_lean_quote_archive(spx_archive, snapshot_date="2026-05-01", scale=1.0, root="spx")
    _write_lean_quote_archive(spxw_archive, snapshot_date="2026-05-01", scale=1.1, root="spxw")
    _write_lean_quote_archive(next_day_archive, snapshot_date="2026-05-08", scale=1.0, root="spx")
    _write_lean_universe(universe, snapshot_date="2026-05-01", scale=1.0)
    _write_lean_universe(universe_next, snapshot_date="2026-05-08", scale=1.0)
    _write_index_daily(index_daily)

    service = DeterministicFreeSPXBridgeService(artifact_root)
    manifest, package = service.build_lean_study_package(
        study_id="merged-same-day",
        quote_archive_paths=(spx_archive, spxw_archive, next_day_archive),
        universe_paths=(universe, universe_next),
        index_daily_path=index_daily,
        selector="15:59",
        historical_chart_points=history,
    )
    assert manifest.snapshot_ids == ("2026-05-01", "2026-05-08")
    snapshot_payload = json.loads(
        (artifact_root / "public_ingestion" / "merged-same-day" / "snapshots" / "2026-05-01" / "snapshot_input.json").read_text(
            encoding="utf-8"
        )
    )
    roots = {item["contract_root"] for item in snapshot_payload["option_raw_quotes"]}
    assert roots == {"SPX", "SPXW"}
    assert len(snapshot_payload["option_raw_quotes"]) == 36
    assert Path(package.manifest_path).exists()


def test_yahoo_cache_uses_snapshot_timestamp_for_live_quote_staleness(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    history_path = tmp_path / "history.csv"
    _write_history_csv(history_path)
    history = DeterministicFreeSPXBridgeService.load_chart_history(history_path)

    service = DeterministicFreeSPXBridgeService(
        artifact_root,
        yahoo_ticker_factory=lambda _symbol: _FakeTicker(market_ts=1776916800, price=5000.0, scale=1.0),
    )
    artifact = service.cache_yahoo_current_snapshot(
        cache_id="yahoo-staleness",
        symbol="^SPX",
        historical_chart_points=history,
    )
    snapshot_payload = json.loads(Path(artifact.snapshot_input_path).read_text(encoding="utf-8"))
    assert {row["quote_ts"] for row in snapshot_payload["option_raw_quotes"]} == {artifact.snapshot_ts}

    runner = DeterministicHistoricalSPXStudyRunner(artifact_root)
    snapshot = runner._load_snapshot_input(snapshot_payload)
    normalized = runner._normalize_raw_snapshot(snapshot)
    assert sum(1 for quote in normalized if quote.long_eligible) > 0
