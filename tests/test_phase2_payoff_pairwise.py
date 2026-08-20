from __future__ import annotations

from dataclasses import replace
from math import log, sqrt

from ewr.config import load_yaml
from ewr.contracts.market_data import FutureQuote, OptionNormalizedQuote
from ewr.contracts.optimization import MenuManifest
from ewr.contracts.world import ChartPoint
from ewr.services.capital_constraints import StaticConstraintEngine
from ewr.services.menu_compiler import DeterministicMenuCompiler
from ewr.services.optimization import DeterministicLPOptimizationEngine
from ewr.services.payoff_cube import DeterministicPayoffCubeBuilder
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


def _synthetic_quotes(tick_shift: float = 0.0) -> tuple[OptionNormalizedQuote, ...]:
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
                bid = max(mid - width / 2.0 - tick_shift, 0.01)
                ask = mid + width / 2.0 + tick_shift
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
    for idx in range(48):
        z = (idx - 24) / 24.0
        history.append(
            ChartPoint(
                x=0.020 * z,
                a=0.040 + 0.007 * z,
                s=0.030 + 0.010 * z,
                tau=0.012 + 0.004 * z,
            )
        )
    return tuple(history)


def _phase2_stack(tick_shift: float = 0.0):
    chart_config = load_yaml("configs/chart.yaml")
    constraint_config = load_yaml("configs/constraints.yaml")
    quotes = _synthetic_quotes(tick_shift=tick_shift)
    future = FutureQuote(
        instrument_id="ES:2026-06",
        snapshot_ts="2026-04-22T16:00:00Z",
        symbol="ES",
        expiry="2026-06",
        bid=5000.0,
        ask=5000.25 + tick_shift,
        mid=5000.125 + tick_shift / 2.0,
        volume=100000,
    )

    surface_engine = DeterministicSurfaceWorldEngine(chart_config=chart_config, historical_chart_points=_history())
    fit = surface_engine.fit_surface(quotes)
    all_nodes = surface_engine.build_world_nodes(fit)
    local_nodes = [
        node
        for node in all_nodes
        if node.layer == "local"
        and (
            node.metadata.get("axis") == "center"
            or node.metadata.get("radius") == "0.2500"
        )
    ]
    completed = tuple(surface_engine.complete_surface(node) for node in local_nodes)

    menu = DeterministicMenuCompiler(market="SPX", chart_version=chart_config["chart_version"]).compile_menu(
        option_quotes=quotes,
        future_quotes=(future,),
    )
    constraints = StaticConstraintEngine(constraint_config).build_constraints(menu)
    payoff_builder = DeterministicPayoffCubeBuilder(horizon_trading_days=chart_config["horizon_trading_days"], fit=fit)
    payoff_cube = payoff_builder.build(menu, tuple(local_nodes), completed)
    jacobian_cube = payoff_builder.build_local_jacobian(payoff_cube, tuple(local_nodes))
    optimization = DeterministicLPOptimizationEngine(
        menu=menu,
        constraints=constraints,
        payoff_cube=payoff_cube,
        jacobian_cube=jacobian_cube,
        world_nodes=tuple(local_nodes),
        horizon_trading_days=chart_config["horizon_trading_days"],
    )
    return fit, tuple(local_nodes), menu, constraints, payoff_cube, jacobian_cube, optimization


def test_phase2_builds_real_payoff_cube_jacobian_and_pairwise_matrix() -> None:
    fit, local_nodes, menu, constraints, payoff_cube, jacobian_cube, optimization = _phase2_stack()

    assert fit.fit_status == "SUCCESS"
    assert payoff_cube.center_world_id in payoff_cube.world_ids
    assert len(payoff_cube.instrument_ids) == len(menu.instruments)
    assert len(payoff_cube.world_ids) == len(local_nodes)
    assert len(jacobian_cube.records) == len(menu.instruments)
    assert any(abs(record.derivatives.get("x", 0.0)) > 0.0 for record in jacobian_cube.records)
    assert any(abs(record.derivatives.get("a", 0.0)) > 0.0 for record in jacobian_cube.records)

    pairwise = optimization.build_pairwise_matrix_artifact(threshold_unit=1000.0)
    assert len(pairwise.world_ids) == len(local_nodes)
    assert pairwise.values[0][1] is not None
    assert pairwise.feasibility_mask[0][1] is True

    jacobian_map = {record.instrument_id: record.derivatives for record in jacobian_cube.records}
    cost_map = {instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve for instrument in menu.instruments}
    tensor_engine = DeterministicTensorPartitionEngine(
        chart_point={
            "x": fit.parameter_blob["center_x"],
            "a": fit.parameter_blob["center_a"],
            "s": fit.parameter_blob["center_s"],
            "tau": fit.parameter_blob["center_tau"],
        },
        jacobian_by_instrument=jacobian_map,
        cost_by_instrument=cost_map,
        budgets=constraints.budget_ladder[:2],
    )
    tensor = tensor_engine.build_tensor()
    partition = tensor_engine.build_partition(pairwise)
    assert tensor.identified is True
    assert "250000" in partition.components_by_budget


def test_phase2_duplicate_economic_exposure_does_not_change_pairwise_cost() -> None:
    _, local_nodes, menu, constraints, payoff_cube, jacobian_cube, optimization = _phase2_stack()
    base_pairwise = optimization.build_pairwise_matrix_artifact(threshold_unit=1000.0)
    base_cost = base_pairwise.values[0][1]

    duplicated_instrument = replace(menu.instruments[0], instrument_id=f"{menu.instruments[0].instrument_id}:dup")
    duplicated_menu = MenuManifest(
        manifest_id=f"{menu.manifest_id}:dup",
        market=menu.market,
        snapshot_ts=menu.snapshot_ts,
        chart_version=menu.chart_version,
        instruments=tuple(list(menu.instruments) + [duplicated_instrument]),
        dropped_instruments=menu.dropped_instruments,
    )

    duplicate_row_index = payoff_cube.instrument_ids.index(menu.instruments[0].instrument_id)
    duplicated_payoff_cube = replace(
        payoff_cube,
        instrument_ids=tuple(list(payoff_cube.instrument_ids) + [duplicated_instrument.instrument_id]),
        values=tuple(
            tuple(list(row) + [row[duplicate_row_index]])
            for row in payoff_cube.values
        ),
    )
    original_record = next(record for record in jacobian_cube.records if record.instrument_id == menu.instruments[0].instrument_id)
    duplicated_jacobian_cube = replace(
        jacobian_cube,
        records=tuple(list(jacobian_cube.records) + [replace(original_record, instrument_id=duplicated_instrument.instrument_id)]),
    )

    duplicate_engine = DeterministicLPOptimizationEngine(
        menu=duplicated_menu,
        constraints=constraints,
        payoff_cube=duplicated_payoff_cube,
        jacobian_cube=duplicated_jacobian_cube,
        world_nodes=tuple(local_nodes),
        horizon_trading_days=5,
    )
    duplicate_pairwise = duplicate_engine.build_pairwise_matrix_artifact(threshold_unit=1000.0)
    duplicate_cost = duplicate_pairwise.values[0][1]
    assert base_cost is not None and duplicate_cost is not None
    assert abs(base_cost - duplicate_cost) <= 1.0e-6


def test_phase2_one_tick_perturbation_stability_is_bounded() -> None:
    _, _, _, _, _, _, engine_base = _phase2_stack(tick_shift=0.0)
    _, _, _, _, _, _, engine_perturbed = _phase2_stack(tick_shift=0.01)

    base = engine_base.build_pairwise_matrix_artifact(threshold_unit=1000.0).values[0][1]
    perturbed = engine_perturbed.build_pairwise_matrix_artifact(threshold_unit=1000.0).values[0][1]
    assert base is not None and perturbed is not None
    mean = (base + perturbed) / 2.0
    std = abs(base - perturbed) / 2.0
    cv = std / max(abs(mean), 1.0)
    assert cv <= 0.20
