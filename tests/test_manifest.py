from ewr.pipeline.phases import PHASES
from ewr.registry.manifest import RunIdentity


def test_run_identity_fingerprint_is_stable() -> None:
    identity = RunIdentity(
        timestamp="2026-04-22T16:00:00Z",
        market="SPX",
        horizon_trading_days=5,
        quote_snapshot_hash="a",
        menu_manifest_hash="b",
        chart_version="v1",
        payoff_engine_version="v1",
        constraint_hash="c",
        solver_config_version="s1",
        code_commit="deadbeef",
    )
    assert identity.fingerprint() == identity.fingerprint()


def test_phase_order_is_non_negotiable() -> None:
    assert [phase.phase_id for phase in PHASES] == [
        "phase_0",
        "phase_1",
        "phase_2",
        "phase_3",
        "phase_4",
        "phase_5",
        "phase_6",
        "phase_7",
    ]
