from __future__ import annotations

from math import log, sqrt
from pathlib import Path

from ewr.contracts.market_data import FutureQuote, OptionRawQuote
from ewr.contracts.study import HistoricalSnapshotInput, HistoricalStudyManifest
from ewr.contracts.world import ChartPoint
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner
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


def _raw_snapshot_input(
    snapshot_id: str,
    snapshot_ts: str,
    theta_scale: float,
    rho_shift: float,
    wing_width_scale: float,
    wing_short_scale: float,
) -> HistoricalSnapshotInput:
    forward = 5000.0
    expiries = {
        "2026-05-06": (14, 0.030 * theta_scale, -0.20 + rho_shift, 1.05),
        "2026-05-22": (30, 0.040 * theta_scale, -0.28 + rho_shift, 1.15),
        "2026-06-21": (60, 0.055 * theta_scale, -0.22 + rho_shift, 1.10),
    }
    strikes = [4750.0, 5000.0, 5250.0]

    quotes = []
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
                quotes.append(
                    OptionRawQuote(
                        snapshot_ts=snapshot_ts,
                        source="fixture",
                        underlying="SPX",
                        option_type=option_type,
                        expiry=expiry,
                        strike=strike,
                        bid=bid,
                        ask=ask,
                        last=None,
                        volume=volume,
                        open_interest=oi,
                        quote_ts=snapshot_ts,
                        exchange="CBOE",
                    )
                )
    future = FutureQuote(
        instrument_id="ES:2026-06",
        snapshot_ts=snapshot_ts,
        symbol="ES",
        expiry="2026-06",
        bid=5000.0,
        ask=5000.25,
        mid=5000.125,
        volume=100000,
    )
    return HistoricalSnapshotInput(
        snapshot_id=snapshot_id,
        snapshot_ts=snapshot_ts,
        market="SPX",
        option_raw_quotes=tuple(quotes),
        future_quotes=(future,),
        historical_chart_points=_history(),
    )


def _write_input_manifest(root: Path, manifest: HistoricalStudyManifest, snapshots: tuple[HistoricalSnapshotInput, ...]) -> Path:
    store = JSONArtifactStore(root)
    store.write_json("study_manifest.json", manifest)
    for snapshot in snapshots:
        store.write_json(Path("snapshots") / snapshot.snapshot_id / "snapshot_input.json", snapshot)
    return root / "study_manifest.json"


def test_historical_runner_materializes_persisted_flagship_and_phase5(tmp_path: Path) -> None:
    input_root = tmp_path / "historical_pass_inputs"
    artifact_root = tmp_path / "historical_pass_outputs"
    input_root.mkdir(parents=True, exist_ok=True)
    artifact_root.mkdir(parents=True, exist_ok=True)

    baseline = _raw_snapshot_input(
        snapshot_id="2026-04-22",
        snapshot_ts="2026-04-22T16:00:00Z",
        theta_scale=1.00,
        rho_shift=0.00,
        wing_width_scale=1.0,
        wing_short_scale=1.0,
    )
    stressed = _raw_snapshot_input(
        snapshot_id="2026-04-29",
        snapshot_ts="2026-04-29T16:00:00Z",
        theta_scale=1.25,
        rho_shift=-0.12,
        wing_width_scale=4.5,
        wing_short_scale=0.08,
    )
    manifest = HistoricalStudyManifest(
        study_id="spx-historical-pass",
        market="SPX",
        horizon_trading_days=5,
        primary_budget=0.25,
        snapshot_ids=(baseline.snapshot_id, stressed.snapshot_id),
        code_commit="local-test",
    )
    manifest_path = _write_input_manifest(input_root, manifest, (baseline, stressed))

    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=artifact_root)
    flagship, export, menu_expansions = runner.materialize_from_input_manifest(manifest_path)
    replay_flagship, replay_export, replay_expansions = runner.run_study_from_persisted_artifacts(manifest)

    assert flagship.artifact_id == replay_flagship.artifact_id
    assert export.artifact_id == replay_export.artifact_id
    assert [artifact.artifact_id for artifact in menu_expansions] == [artifact.artifact_id for artifact in replay_expansions]
    assert flagship.pass_flag is True
    assert len(flagship.matched_pairs) >= 1
    assert len(menu_expansions) == 2
    assert all(expansion.ordered_block_ids for expansion in menu_expansions)
    assert all(expansion.steps[0].expansion_score >= 0.0 for expansion in menu_expansions)
    assert Path(export.summary_markdown_path).exists()
    assert Path(export.failure_appendix_markdown_path).exists()
    assert all(Path(path).exists() for path in export.snapshot_memo_paths.values())
    assert (artifact_root / "studies" / manifest.study_id / "snapshots" / baseline.snapshot_id / "snapshot_bundle.json").exists()
    assert (artifact_root / "studies" / manifest.study_id / "snapshots" / stressed.snapshot_id / "menu_expansion.json").exists()


def test_historical_runner_writes_failure_appendix_on_kill(tmp_path: Path) -> None:
    input_root = tmp_path / "historical_fail_inputs"
    artifact_root = tmp_path / "historical_fail_outputs"
    input_root.mkdir(parents=True, exist_ok=True)
    artifact_root.mkdir(parents=True, exist_ok=True)

    first = _raw_snapshot_input(
        snapshot_id="2026-05-01",
        snapshot_ts="2026-05-01T16:00:00Z",
        theta_scale=1.00,
        rho_shift=0.00,
        wing_width_scale=1.0,
        wing_short_scale=1.0,
    )
    second = _raw_snapshot_input(
        snapshot_id="2026-05-08",
        snapshot_ts="2026-05-01T16:00:00Z",
        theta_scale=1.00,
        rho_shift=0.00,
        wing_width_scale=1.0,
        wing_short_scale=1.0,
    )
    manifest = HistoricalStudyManifest(
        study_id="spx-historical-fail",
        market="SPX",
        horizon_trading_days=5,
        primary_budget=0.25,
        snapshot_ids=(first.snapshot_id, second.snapshot_id),
        code_commit="local-test",
    )
    manifest_path = _write_input_manifest(input_root, manifest, (first, second))

    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=artifact_root)
    flagship, export, _ = runner.materialize_from_input_manifest(manifest_path)
    appendix = Path(export.failure_appendix_markdown_path).read_text(encoding="utf-8")

    assert flagship.pass_flag is False
    assert "benchmark_equivalence" in appendix
    assert "no_flat_rank_divergence" in appendix
