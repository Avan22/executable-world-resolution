from __future__ import annotations

from math import log, sqrt

from ewr.config import load_yaml
from ewr.contracts.artifacts import PairwiseMatrixArtifact
from ewr.contracts.market_data import OptionNormalizedQuote
from ewr.contracts.world import ChartPoint
from ewr.registry.hash_utils import stable_sha256
from ewr.services.surface_world import DeterministicSurfaceWorldEngine, _black_forward_price, _ssvi_total_variance
from ewr.services.tensor_partition import DeterministicTensorPartitionEngine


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


def _synthetic_quotes() -> tuple[OptionNormalizedQuote, ...]:
    snapshot_ts = "2026-04-22T16:00:00Z"
    forward = 5000.0
    expiries = {
        "2026-05-06": (14, 0.030, -0.20, 1.1),
        "2026-05-22": (30, 0.040, -0.30, 1.2),
        "2026-06-21": (60, 0.055, -0.22, 1.15),
    }
    strikes = [4250.0, 4500.0, 4750.0, 5000.0, 5250.0, 5500.0, 5750.0]

    quotes = []
    for expiry, (days, theta, rho, phi) in expiries.items():
        maturity = days / 365.0
        for strike in strikes:
            log_m = log(strike / forward)
            total_variance = float(_ssvi_total_variance(theta, rho, phi, __import__("numpy").asarray([log_m]))[0])
            vol = sqrt(total_variance / maturity)
            for option_type in ("C", "P"):
                is_call = option_type == "C"
                mid = _black_forward_price(forward, strike, vol, maturity, is_call)
                width = max(0.05 * mid, 0.10)
                bid = max(mid - width / 2.0, 0.01)
                ask = mid + width / 2.0
                quotes.append(
                    OptionNormalizedQuote(
                        instrument_id=f"SPX:{expiry}:{option_type}:{strike:.4f}",
                        snapshot_ts=snapshot_ts,
                        underlying="SPX",
                        option_type=option_type,
                        expiry=expiry,
                        strike=strike,
                        bid=bid,
                        ask=ask,
                        mid=(bid + ask) / 2.0,
                        width=ask - bid,
                        width_pct_mid=(ask - bid) / ((bid + ask) / 2.0),
                        volume=500,
                        open_interest=5000,
                        stale=False,
                        short_eligible=True,
                        long_eligible=True,
                        wing_bucket=_wing_bucket(strike, forward),
                        expiry_bucket=_expiry_bucket(days),
                        delta_proxy=None,
                        quality_flags=(),
                    )
                )
    return tuple(quotes)


def _history() -> tuple[ChartPoint, ...]:
    history = []
    for idx in range(24):
        z = (idx - 12) / 12.0
        history.append(
            ChartPoint(
                x=0.015 * z,
                a=0.040 + 0.006 * z,
                s=0.030 + 0.010 * z,
                tau=0.012 + 0.004 * z,
            )
        )
    return tuple(history)


def test_surface_fit_world_atlas_and_completion_are_deterministic() -> None:
    chart_config = load_yaml("configs/chart.yaml")
    engine = DeterministicSurfaceWorldEngine(chart_config=chart_config, historical_chart_points=_history())

    fit = engine.fit_surface(_synthetic_quotes())
    assert fit.fit_status == "SUCCESS"
    assert fit.arbitrage_checks["theta_monotone"] is True
    assert fit.parameter_blob["theta_30"] > 0.0
    assert fit.parameter_blob["center_s"] > 0.0

    nodes = engine.build_world_nodes(fit)
    local_nodes = [node for node in nodes if node.layer == "local"]
    historical_nodes = [node for node in nodes if node.layer == "historical"]
    assert len(local_nodes) == 33
    assert len(historical_nodes) == len(_history())

    completed = engine.complete_surface(local_nodes[1])
    assert completed.fit_status == "SUCCESS"
    assert completed.arbitrage_checks["positive_total_variance"] is True
    assert completed.arbitrage_checks["theta_monotone"] is True
    assert "w_30_+0.00" in completed.surface_payload


def test_tensor_engine_builds_identified_tensor_and_partition() -> None:
    jacobian = {
        "opt_1": {"x": 1.0, "a": 0.2, "s": 0.1, "tau": 0.0},
        "opt_2": {"x": 0.8, "a": 0.4, "s": 0.0, "tau": 0.1},
        "opt_3": {"x": 0.2, "a": 1.2, "s": 0.4, "tau": 0.2},
        "opt_4": {"x": 0.1, "a": 0.3, "s": 1.0, "tau": 0.5},
        "opt_5": {"x": 0.0, "a": 0.2, "s": 0.4, "tau": 1.1},
    }
    costs = {instrument: 1.0 + idx * 0.1 for idx, instrument in enumerate(jacobian, start=1)}
    engine = DeterministicTensorPartitionEngine(
        chart_point={"x": 0.0, "a": 0.04, "s": 0.03, "tau": 0.01},
        jacobian_by_instrument=jacobian,
        cost_by_instrument=costs,
        budgets=(250000.0, 500000.0),
    )

    tensor = engine.build_tensor()
    assert tensor.identified is True
    assert tensor.probe_disagreement <= 0.15
    assert tensor.eigenvalues[0] >= tensor.eigenvalues[-1]

    pairwise = PairwiseMatrixArtifact(
        artifact_id=stable_sha256({"kind": "pairwise"}),
        world_ids=("w1", "w2", "w3"),
        values=((0.0, 100000.0, 600000.0), (100000.0, 0.0, 700000.0), (600000.0, 700000.0, 0.0)),
        feasibility_mask=((True, True, True), (True, True, True), (True, True, True)),
    )
    partition = engine.build_partition(pairwise)
    assert partition.topology_summary["budget_count"] == 2.0
    assert "250000" in partition.components_by_budget


def test_tensor_disagreement_can_force_unidentified() -> None:
    jacobian = {
        "opt_1": {"x": 1.0, "a": 0.0, "s": 0.0, "tau": 0.0},
        "opt_2": {"x": 0.0, "a": 1.0, "s": 0.0, "tau": 0.0},
        "opt_3": {"x": 0.0, "a": 0.0, "s": 1.0, "tau": 0.0},
        "opt_4": {"x": 0.0, "a": 0.0, "s": 0.0, "tau": 1.0},
    }
    costs = {instrument: 1.0 for instrument in jacobian}
    probe_costs = {idx: 1000.0 for idx in range(24)}
    engine = DeterministicTensorPartitionEngine(
        chart_point={"x": 0.0, "a": 0.04, "s": 0.03, "tau": 0.01},
        jacobian_by_instrument=jacobian,
        cost_by_instrument=costs,
        budgets=(250000.0,),
        probe_costs=probe_costs,
        disagreement_threshold=0.05,
    )
    tensor = engine.build_tensor()
    assert tensor.identified is False
