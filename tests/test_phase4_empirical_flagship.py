from __future__ import annotations

from dataclasses import replace

from ewr.services.empirical import (
    DeterministicBenchmarkEngine,
    DeterministicFlagshipStudyEngine,
    StabilityEvidence,
)
from ewr.services.optimization import DeterministicLPOptimizationEngine
from ewr.services.tensor_partition import DeterministicTensorPartitionEngine
from ewr.services.thesis import CanonicalThesisService, ThesisContext, canonical_thesis_library
from tests.test_phase2_payoff_pairwise import _phase2_stack
from tests.test_phase3_thesis_gating import _phase3_stack


def _primary_budget() -> float:
    menu, optimization, service, _ = _phase3_stack()
    thesis = next(thesis for thesis in canonical_thesis_library() if thesis.thesis_id == "vol_repricing_no_spot_crash")
    request = service.build_request(thesis, menu_manifest_id=menu.manifest_id, threshold_unit=1.0)
    result = optimization.solve_thesis(request)
    assert result.feasible is True
    assert result.objective_value is not None
    return float(result.objective_value) * 1.10


def _build_snapshot(
    snapshot_id: str,
    snapshot_ts: str,
    primary_budget: float,
    x_from_a: float = 0.0,
    chart_shift: dict[str, float] | None = None,
):
    fit, local_nodes, menu, constraints, payoff_cube, jacobian_cube, _ = _phase2_stack()

    if abs(x_from_a) > 0.0:
        modified_records = []
        for record in jacobian_cube.records:
            derivatives = dict(record.derivatives)
            derivatives["x"] = float(derivatives.get("x", 0.0)) + x_from_a * float(derivatives.get("a", 0.0))
            modified_records.append(replace(record, derivatives=derivatives))
        jacobian_cube = replace(jacobian_cube, records=tuple(modified_records))

    optimization = DeterministicLPOptimizationEngine(
        menu=menu,
        constraints=constraints,
        payoff_cube=payoff_cube,
        jacobian_cube=jacobian_cube,
        world_nodes=tuple(local_nodes),
        horizon_trading_days=5,
    )
    pairwise = optimization.build_pairwise_matrix_artifact(threshold_unit=1000.0)

    chart_point = {
        "x": fit.parameter_blob["center_x"],
        "a": fit.parameter_blob["center_a"],
        "s": fit.parameter_blob["center_s"],
        "tau": fit.parameter_blob["center_tau"],
    }
    for key, value in (chart_shift or {}).items():
        chart_point[key] = float(chart_point.get(key, 0.0)) + float(value)

    jacobian_map = {record.instrument_id: record.derivatives for record in jacobian_cube.records}
    cost_map = {instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve for instrument in menu.instruments}
    tensor_engine = DeterministicTensorPartitionEngine(
        chart_point=chart_point,
        jacobian_by_instrument=jacobian_map,
        cost_by_instrument=cost_map,
        budgets=constraints.budget_ladder[:2],
    )
    tensor = tensor_engine.build_tensor()
    partition = tensor_engine.build_partition(pairwise)

    thesis_service = CanonicalThesisService(ThesisContext(world_nodes=tuple(local_nodes), tensor=tensor, constraints=constraints))
    snapshot, benchmarks = DeterministicBenchmarkEngine(
        thesis_service=thesis_service,
        optimization_engine=optimization,
        primary_budget=primary_budget,
    ).evaluate_snapshot(
        snapshot_id=snapshot_id,
        snapshot_ts=snapshot_ts,
        market="SPX",
        payoff_cube=payoff_cube,
        jacobian_cube=jacobian_cube,
        tensor=tensor,
        pairwise=pairwise,
        partition=partition,
    )
    stability = StabilityEvidence(
        snapshot_id=snapshot_id,
        chart_label_agreement=0.98,
        chart_partition_edit_distance=0.02,
        quote_pairwise_cv=0.05,
        duplication_cost_rel_error=0.0,
    )
    return snapshot, benchmarks, stability


def test_phase4_flagship_study_defeats_flat_rank_benchmarks() -> None:
    primary_budget = _primary_budget()
    base_snapshot, base_benchmarks, base_stability = _build_snapshot(
        snapshot_id="snap_base",
        snapshot_ts="2026-04-22T16:00:00Z",
        primary_budget=primary_budget,
        x_from_a=0.0,
        chart_shift={"a": 0.0000, "x": 0.0000},
    )
    stressed_snapshot, stressed_benchmarks, stressed_stability = _build_snapshot(
        snapshot_id="snap_stressed",
        snapshot_ts="2026-04-29T16:00:00Z",
        primary_budget=primary_budget,
        x_from_a=6.0,
        chart_shift={"a": 0.0250, "x": 0.0100},
    )

    study = DeterministicFlagshipStudyEngine().run(
        snapshots=(base_snapshot, stressed_snapshot),
        benchmark_artifacts=base_benchmarks + stressed_benchmarks,
        stability_by_snapshot={
            base_stability.snapshot_id: base_stability,
            stressed_stability.snapshot_id: stressed_stability,
        },
    )

    assert study.pass_flag is True
    assert len(study.matched_pairs) == 1
    pair = study.matched_pairs[0]
    assert pair.menu_jaccard == 1.0
    assert pair.global_span_rank_left == pair.global_span_rank_right
    assert pair.jacobian_rank_left == pair.jacobian_rank_right
    assert pair.greek_rank_left == pair.greek_rank_right
    assert float(pair.outputs["label_flip_count"]) >= 1.0
    assert pair.ewr_divergence_score > pair.benchmark_divergence_score + 0.25
    assert float(study.summary_metrics["mean_contamination_improvement"]) > 0.05
    assert not any(failure.triggered for failure in study.failure_artifacts)


def test_phase4_emits_hard_kill_failure_artifacts_when_flagship_conditions_fail() -> None:
    primary_budget = _primary_budget()
    first_snapshot, first_benchmarks, first_stability = _build_snapshot(
        snapshot_id="snap_fail_left",
        snapshot_ts="2026-04-22T16:00:00Z",
        primary_budget=primary_budget,
    )
    second_snapshot, second_benchmarks, _ = _build_snapshot(
        snapshot_id="snap_fail_right",
        snapshot_ts="2026-04-29T16:00:00Z",
        primary_budget=primary_budget,
    )

    study = DeterministicFlagshipStudyEngine().run(
        snapshots=(first_snapshot, second_snapshot),
        benchmark_artifacts=first_benchmarks + second_benchmarks,
        stability_by_snapshot={first_stability.snapshot_id: first_stability},
    )

    triggered = {artifact.rule_id for artifact in study.failure_artifacts if artifact.triggered}
    assert study.pass_flag is False
    assert "benchmark_equivalence" in triggered
    assert "no_flat_rank_divergence" in triggered
    assert "chart_instability" in triggered
    assert "quote_instability" in triggered
    assert "duplication_invariance_failure" in triggered
