from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from math import log, sqrt
from pathlib import Path

import pytest

from ewr import cli
from ewr.contracts.market_data import OptionRawQuote
from ewr.contracts.study import HistoricalSnapshotInput, HistoricalStudyManifest
from ewr.contracts.world import ChartPoint
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
from ewr.services.public_ingestion import DeterministicPublicSPXIngestionService
from ewr.services.surface_world import _black_forward_price, _ssvi_total_variance


def _history() -> tuple[ChartPoint, ...]:
    points = []
    for idx in range(80):
        z = (idx - 40) / 40.0
        points.append(
            ChartPoint(
                x=0.018 * z,
                a=0.040 + 0.008 * z,
                s=0.030 + 0.012 * z,
                tau=0.012 + 0.004 * z,
            )
        )
    return tuple(points)


def _eod_rows(
    *,
    quote_date: str,
    theta_scale: float,
    rho_shift: float,
    wing_width_scale: float,
    wing_short_scale: float,
    include_underlying_fields: bool,
) -> list[dict[str, str]]:
    forward = 5000.0
    expiries = {
        "2026-05-06": (14, 0.030 * theta_scale, -0.20 + rho_shift, 1.05),
        "2026-05-22": (30, 0.040 * theta_scale, -0.28 + rho_shift, 1.15),
        "2026-06-21": (60, 0.055 * theta_scale, -0.22 + rho_shift, 1.10),
    }
    strikes = [4750.0, 5000.0, 5250.0]

    rows: list[dict[str, str]] = []
    for expiry, (days, theta, rho, phi) in expiries.items():
        maturity = days / 365.0
        for strike in strikes:
            log_m = log(strike / forward)
            total_variance = float(_ssvi_total_variance(theta, rho, phi, __import__("numpy").asarray([log_m]))[0])
            vol = sqrt(total_variance / maturity)
            is_wing = strike != 5000.0
            for option_type in ("C", "P"):
                price = _black_forward_price(forward, strike, vol, maturity, option_type == "C")
                base_width = max(0.02 * price, 0.02)
                width = base_width * (wing_width_scale if is_wing else 1.0)
                bid = max(price - width / 2.0, 0.01)
                ask = price + width / 2.0
                oi = 6000 if not is_wing else max(int(2000 * wing_short_scale), 10)
                volume = 1200 if not is_wing else max(int(200 * wing_short_scale), 10)
                row = {
                    "Underlying Symbol": "^SPX",
                    "Quote Date": quote_date,
                    "Root": "SPXW",
                    "Expiration": expiry,
                    "Strike": f"{strike:.2f}",
                    "Option Type": option_type,
                    "Close": f"{price:.6f}",
                    "Trade Volume": str(volume),
                    "Bid 1545": f"{bid:.6f}",
                    "Ask 1545": f"{ask:.6f}",
                    "Bid EOD": f"{bid:.6f}",
                    "Ask EOD": f"{ask:.6f}",
                    "Open Interest": str(oi),
                }
                if include_underlying_fields:
                    row["Underlying Bid 1545"] = "4999.75"
                    row["Underlying Ask 1545"] = "5000.25"
                    row["Active Underlying Price 1545"] = "5000.00"
                    row["Underlying Bid EOD"] = "4999.75"
                    row["Underlying Ask EOD"] = "5000.25"
                rows.append(row)
    return rows


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    headers: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                headers.append(key)
                seen.add(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _write_history_csv(path: Path) -> None:
    rows = [{"x": point.x, "a": point.a, "s": point.s, "tau": point.tau} for point in _history()]
    _write_csv(path, rows)


def _write_interval_zip(path: Path) -> None:
    headers = [
        "Underlying Symbol",
        "Quote Datetime",
        "Root",
        "Expiration",
        "Strike",
        "Option Type",
        "Bid",
        "Ask",
        "Trade Volume",
        "Open Interest",
        "Underlying Bid",
        "Underlying Ask",
        "Active Underlying Price",
    ]
    rows = [
        {
            "Underlying Symbol": "^SPX",
            "Quote Datetime": "2026-04-22 15:45:00",
            "Root": "SPXW",
            "Expiration": "2026-05-22",
            "Strike": "5000",
            "Option Type": "C",
            "Bid": "100.00",
            "Ask": "100.50",
            "Trade Volume": "1000",
            "Open Interest": "5000",
            "Underlying Bid": "4999.75",
            "Underlying Ask": "5000.25",
            "Active Underlying Price": "5000.00",
        },
        {
            "Underlying Symbol": "^SPX",
            "Quote Datetime": "2026-04-22 16:00:00",
            "Root": "SPXW",
            "Expiration": "2026-05-22",
            "Strike": "5000",
            "Option Type": "C",
            "Bid": "101.00",
            "Ask": "101.50",
            "Trade Volume": "1000",
            "Open Interest": "5000",
            "Underlying Bid": "5000.75",
            "Underlying Ask": "5001.25",
            "Active Underlying Price": "5001.00",
        },
        {
            "Underlying Symbol": "^SPX",
            "Quote Datetime": "2026-04-29 16:00:00",
            "Root": "SPXW",
            "Expiration": "2026-05-22",
            "Strike": "5000",
            "Option Type": "P",
            "Bid": "99.00",
            "Ask": "99.50",
            "Trade Volume": "900",
            "Open Interest": "4500",
            "Underlying Bid": "4997.75",
            "Underlying Ask": "4998.25",
            "Active Underlying Price": "4998.00",
        },
        {
            "Underlying Symbol": "SPY",
            "Quote Datetime": "2026-04-22 16:00:00",
            "Root": "SPY",
            "Expiration": "2026-05-22",
            "Strike": "500",
            "Option Type": "C",
            "Bid": "1.00",
            "Ask": "1.10",
            "Trade Volume": "1000",
            "Open Interest": "5000",
        },
    ]
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=headers)
    writer.writeheader()
    writer.writerows(rows)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("option_intervals.csv", csv_buffer.getvalue())


def _write_future_sidecar(path: Path) -> None:
    rows = [
        {
            "snapshot_ts": "2026-04-22T20:00:00Z",
            "symbol": "ES",
            "expiry": "2026-06",
            "bid": "5001.00",
            "ask": "5001.25",
            "mid": "5001.125",
            "volume": "100000",
        },
        {
            "snapshot_ts": "2026-04-29T20:00:00Z",
            "symbol": "ES",
            "expiry": "2026-06",
            "bid": "4998.00",
            "ask": "4998.25",
            "mid": "4998.125",
            "volume": "100000",
        },
    ]
    _write_csv(path, rows)


def test_public_eod_package_runs_flagship_options_only(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    source_a = tmp_path / "spx_2026_04_22.csv"
    source_b = tmp_path / "spx_2026_04_29.csv"
    _write_csv(
        source_a,
        _eod_rows(
            quote_date="2026-04-22",
            theta_scale=1.00,
            rho_shift=0.00,
            wing_width_scale=1.0,
            wing_short_scale=1.0,
            include_underlying_fields=False,
        ),
    )
    _write_csv(
        source_b,
        _eod_rows(
            quote_date="2026-04-29",
            theta_scale=1.25,
            rho_shift=-0.12,
            wing_width_scale=4.5,
            wing_short_scale=0.08,
            include_underlying_fields=False,
        ),
    )

    service = DeterministicPublicSPXIngestionService(artifact_root)
    manifest, package = service.build_eod_study_package(
        study_id="public-eod-pass",
        source_paths=(source_a, source_b),
        selector="1545",
        horizon_trading_days=5,
        primary_budget=0.25,
        code_commit="public-test",
        historical_chart_points=_history(),
    )
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(package.manifest_path)

    assert manifest.snapshot_ids == ("2026-04-22", "2026-04-29")
    assert package.outputs["source_count"] == 2.0
    assert flagship.pass_flag is True
    assert len(menu_expansions) == 2
    assert Path(export.summary_markdown_path).exists()

    store = JSONArtifactStore(artifact_root)
    source_artifacts = store.read_json("public_ingestion/public-eod-pass/source_artifacts.json")
    snapshot_input = store.read_json("public_ingestion/public-eod-pass/snapshots/2026-04-22/snapshot_input.json")
    assert len(source_artifacts) == 2
    assert all(artifact["source_type"] == "datashop_option_eod_summary" for artifact in source_artifacts)
    assert snapshot_input["future_quotes"] == []
    assert len(snapshot_input["source_artifact_ids"]) == 1
    validation_payload = store.read_json("public_ingestion/public-eod-pass/validation_artifact.json")
    assert validation_payload["pass_flag"] is True


def test_public_interval_zip_filters_selector_and_merges_future_sidecar(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    option_zip = tmp_path / "spx_intervals.zip"
    future_sidecar = tmp_path / "es_sidecar.csv"
    _write_interval_zip(option_zip)
    _write_future_sidecar(future_sidecar)

    service = DeterministicPublicSPXIngestionService(artifact_root)
    manifest, package = service.build_interval_study_package(
        study_id="public-intervals",
        source_paths=(option_zip,),
        selector="16:00",
        future_sidecar_paths=(future_sidecar,),
        historical_chart_points=_history(),
    )

    store = JSONArtifactStore(artifact_root)
    first_snapshot = store.read_json("public_ingestion/public-intervals/snapshots/2026-04-22/snapshot_input.json")
    second_snapshot = store.read_json("public_ingestion/public-intervals/snapshots/2026-04-29/snapshot_input.json")
    source_artifacts = store.read_json("public_ingestion/public-intervals/source_artifacts.json")

    assert manifest.snapshot_ids == ("2026-04-22", "2026-04-29")
    assert package.outputs["source_count"] == 2.0
    assert len(first_snapshot["option_raw_quotes"]) == 1
    assert len(first_snapshot["future_quotes"]) == 1
    assert len(first_snapshot["source_artifact_ids"]) == 2
    assert len(second_snapshot["future_quotes"]) == 1
    assert {artifact["source_type"] for artifact in source_artifacts} == {
        "datashop_option_intervals",
        "future_sidecar_csv",
    }


def test_public_service_discovers_sources_and_loads_chart_history(tmp_path: Path) -> None:
    data_dir = tmp_path / "source_dir"
    data_dir.mkdir()
    nested = data_dir / "nested"
    nested.mkdir()
    first = data_dir / "a.csv"
    second = nested / "b.zip"
    ignored = data_dir / "notes.md"
    _write_csv(first, _eod_rows(
        quote_date="2026-04-22",
        theta_scale=1.0,
        rho_shift=0.0,
        wing_width_scale=1.0,
        wing_short_scale=1.0,
        include_underlying_fields=True,
    ))
    _write_interval_zip(second)
    ignored.write_text("ignore me", encoding="utf-8")

    history_path = tmp_path / "chart_history.csv"
    _write_history_csv(history_path)

    discovered = DeterministicPublicSPXIngestionService.discover_source_paths((data_dir,))
    history = DeterministicPublicSPXIngestionService.load_chart_history(history_path)

    assert discovered == tuple(sorted([str(first.resolve()), str(second.resolve())]))
    assert len(history) == len(_history())


def test_cli_run_public_spx_eod_from_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    artifact_root = tmp_path / "artifacts"
    source_dir = tmp_path / "sources"
    source_dir.mkdir()
    history_path = tmp_path / "chart_history.csv"
    _write_history_csv(history_path)
    _write_csv(
        source_dir / "spx_2026_04_22.csv",
        _eod_rows(
            quote_date="2026-04-22",
            theta_scale=1.00,
            rho_shift=0.00,
            wing_width_scale=1.0,
            wing_short_scale=1.0,
            include_underlying_fields=True,
        ),
    )
    _write_csv(
        source_dir / "spx_2026_04_29.csv",
        _eod_rows(
            quote_date="2026-04-29",
            theta_scale=1.25,
            rho_shift=-0.12,
            wing_width_scale=4.5,
            wing_short_scale=0.08,
            include_underlying_fields=True,
        ),
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "ewr",
            "run-public-spx-eod",
            "--artifact-root",
            str(artifact_root),
            "--study-id",
            "cli-public-eod",
            "--source",
            str(source_dir),
            "--chart-history",
            str(history_path),
        ],
    )
    cli.main()
    payload = json.loads(capsys.readouterr().out)

    assert payload["pass_flag"] is True
    assert Path(payload["manifest_path"]).exists()
    assert Path(payload["summary_markdown_path"]).exists()
    assert Path(payload["failure_appendix_markdown_path"]).exists()


def test_historical_runner_rejects_unanchored_raw_snapshot(tmp_path: Path) -> None:
    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=tmp_path / "artifacts")
    manifest = HistoricalStudyManifest(
        study_id="reject-unanchored",
        market="SPX",
        horizon_trading_days=5,
        primary_budget=0.25,
        snapshot_ids=("2026-04-22",),
        code_commit="public-test",
    )
    snapshot = HistoricalSnapshotInput(
        snapshot_id="2026-04-22",
        snapshot_ts="2026-04-22T19:45:00Z",
        market="SPX",
        option_raw_quotes=(
            OptionRawQuote(
                snapshot_ts="2026-04-22T19:45:00Z",
                source="fixture",
                underlying="SPX",
                option_type="C",
                expiry="2026-05-22",
                strike=5000.0,
                bid=100.0,
                ask=101.0,
                last=None,
                volume=1000,
                open_interest=5000,
                quote_ts="2026-04-22T19:45:00Z",
                exchange="CBOE_DATASHOP",
            ),
        ),
        historical_chart_points=_history(),
    )

    with pytest.raises(ValueError, match="forward anchoring"):
        runner.materialize_snapshot(snapshot, manifest)
