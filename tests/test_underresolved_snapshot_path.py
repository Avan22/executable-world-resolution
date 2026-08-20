from __future__ import annotations

from pathlib import Path

from ewr.contracts.market_data import OptionRawQuote
from ewr.contracts.study import HistoricalSnapshotInput, HistoricalStudyManifest
from ewr.registry.store import JSONArtifactStore
from ewr.services.historical_runner import DeterministicHistoricalSPXStudyRunner


def _underresolved_snapshot(snapshot_id: str, snapshot_ts: str, expiry: str) -> HistoricalSnapshotInput:
    quotes = []
    for strike in (5000.0, 5100.0):
        for option_type, bid, ask in (
            ("C", 20.0 if strike == 5000.0 else 5.0, 20.5 if strike == 5000.0 else 5.5),
            ("P", 19.5 if strike == 5000.0 else 105.0, 20.0 if strike == 5000.0 else 105.5),
        ):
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
                    last=(bid + ask) / 2.0,
                    volume=100,
                    open_interest=1000,
                    quote_ts=snapshot_ts,
                    exchange="CBOE",
                    active_underlying_price=5000.0,
                )
            )
    return HistoricalSnapshotInput(
        snapshot_id=snapshot_id,
        snapshot_ts=snapshot_ts,
        market="SPX",
        option_raw_quotes=tuple(quotes),
        future_quotes=(),
        historical_chart_points=(),
    )


def _write_input_manifest(root: Path, manifest: HistoricalStudyManifest, snapshots: tuple[HistoricalSnapshotInput, ...]) -> Path:
    store = JSONArtifactStore(root)
    store.write_json("study_manifest.json", manifest)
    for snapshot in snapshots:
        store.write_json(Path("snapshots") / snapshot.snapshot_id / "snapshot_input.json", snapshot)
    return root / "study_manifest.json"


def test_underresolved_snapshot_materializes_unidentified_context(tmp_path: Path) -> None:
    input_root = tmp_path / "underresolved_inputs"
    artifact_root = tmp_path / "underresolved_outputs"
    input_root.mkdir(parents=True, exist_ok=True)
    artifact_root.mkdir(parents=True, exist_ok=True)

    first = _underresolved_snapshot("2026-05-01", "2026-05-01T16:00:00Z", "2026-05-02")
    second = _underresolved_snapshot("2026-05-08", "2026-05-08T16:00:00Z", "2026-05-09")
    manifest = HistoricalStudyManifest(
        study_id="underresolved-study",
        market="SPX",
        horizon_trading_days=5,
        primary_budget=0.25,
        snapshot_ids=(first.snapshot_id, second.snapshot_id),
        code_commit="local-test",
    )
    manifest_path = _write_input_manifest(input_root, manifest, (first, second))

    runner = DeterministicHistoricalSPXStudyRunner(artifact_root=artifact_root)
    flagship, export, expansions = runner.materialize_from_input_manifest(manifest_path)

    assert flagship.pass_flag is False
    assert len(expansions) == 2
    assert all(expansion.outputs["underresolved_snapshot"] == 1.0 for expansion in expansions)

    context = runner.load_persisted_snapshot_context(manifest.study_id, first.snapshot_id)
    assert context.snapshot_bundle.tensor.identified is False
    assert context.surface_fit.fit_status == "UNDER_RESOLVED"
    assert all(record.decision.status.value == "UNIDENTIFIED" for record in context.snapshot_bundle.thesis_records.values())
    assert Path(export.failure_appendix_markdown_path).exists()
