from __future__ import annotations

from dataclasses import replace

from ewr.contracts.artifacts import TensorArtifact
from ewr.contracts.common import ArtifactStatus
from ewr.services.memo import InstitutionalMemoBuilder
from ewr.services.tensor_partition import DeterministicTensorPartitionEngine
from ewr.services.thesis import CanonicalThesisService, ThesisContext, canonical_thesis_library
from tests.test_phase2_payoff_pairwise import _phase2_stack


def _phase3_stack():
    fit, local_nodes, menu, constraints, payoff_cube, jacobian_cube, optimization = _phase2_stack()
    jacobian_map = {record.instrument_id: record.derivatives for record in jacobian_cube.records}
    cost_map = {instrument.instrument_id: instrument.entry_cost + instrument.exit_cost_reserve for instrument in menu.instruments}
    tensor = DeterministicTensorPartitionEngine(
        chart_point={
            "x": fit.parameter_blob["center_x"],
            "a": fit.parameter_blob["center_a"],
            "s": fit.parameter_blob["center_s"],
            "tau": fit.parameter_blob["center_tau"],
        },
        jacobian_by_instrument=jacobian_map,
        cost_by_instrument=cost_map,
        budgets=constraints.budget_ladder[:2],
    ).build_tensor()
    context = ThesisContext(world_nodes=local_nodes, tensor=tensor, constraints=constraints)
    service = CanonicalThesisService(context)
    return menu, optimization, service, tensor


def test_phase3_thesis_socp_accepts_identified_thesis() -> None:
    menu, optimization, service, _ = _phase3_stack()
    thesis = next(th for th in canonical_thesis_library() if th.thesis_id == "vol_repricing_no_spot_crash")
    request = service.build_request(thesis, menu_manifest_id=menu.manifest_id, threshold_unit=1.0)
    result = optimization.solve_thesis(request)
    contamination = service.portfolio_contamination_score(
        result.portfolio_weights,
        request.tangent_target,
        request.nuisance_basis,
        optimization.jacobian_by_instrument(),
    )
    decision = service.build_decision(thesis, result, primary_budget=10_000_000.0, contamination_score=contamination)

    assert result.feasible is True
    assert result.objective_value is not None
    assert contamination is not None
    assert contamination <= 0.35 + 1.0e-6
    assert decision.status == ArtifactStatus.ACCEPT


def test_phase3_contamination_cone_is_not_post_hoc() -> None:
    menu, optimization, service, _ = _phase3_stack()
    thesis = next(th for th in canonical_thesis_library() if th.thesis_id == "vol_repricing_no_spot_crash")
    cone_request = service.build_request(thesis, menu_manifest_id=menu.manifest_id, threshold_unit=1.0)
    no_cone_request = replace(cone_request, nuisance_basis=())

    with_cone = optimization.solve_thesis(cone_request)
    without_cone = optimization.solve_thesis(no_cone_request)

    cone_contamination = service.portfolio_contamination_score(
        with_cone.portfolio_weights,
        cone_request.tangent_target,
        cone_request.nuisance_basis,
        optimization.jacobian_by_instrument(),
    )
    no_cone_contamination = service.portfolio_contamination_score(
        without_cone.portfolio_weights,
        cone_request.tangent_target,
        cone_request.nuisance_basis,
        optimization.jacobian_by_instrument(),
    )

    assert with_cone.feasible is True
    assert without_cone.feasible is True
    assert with_cone.objective_value is not None and without_cone.objective_value is not None
    assert with_cone.objective_value + 1.0e-6 >= without_cone.objective_value
    assert cone_contamination is not None and no_cone_contamination is not None
    assert cone_contamination <= no_cone_contamination + 1.0e-6


def test_phase3_budget_routing_and_unidentified_logic() -> None:
    menu, optimization, service, tensor = _phase3_stack()
    thesis = next(th for th in canonical_thesis_library() if th.thesis_id == "downside_no_vol_shift")
    request = service.build_request(thesis, menu_manifest_id=menu.manifest_id, threshold_unit=1.0)
    result = optimization.solve_thesis(request)
    contamination = service.portfolio_contamination_score(
        result.portfolio_weights,
        request.tangent_target,
        request.nuisance_basis,
        optimization.jacobian_by_instrument(),
    )

    reroute_decision = service.build_decision(
        thesis,
        result,
        primary_budget=max((result.objective_value or 1.0) / 10.0, 1.0e-6),
        contamination_score=contamination,
    )
    assert reroute_decision.status in {ArtifactStatus.REROUTE, ArtifactStatus.KILL}

    unidentified_tensor = TensorArtifact(
        artifact_id=tensor.artifact_id,
        chart_point=tensor.chart_point,
        matrix=tensor.matrix,
        eigenvalues=tensor.eigenvalues,
        eigenvectors=tensor.eigenvectors,
        probe_disagreement=tensor.probe_disagreement,
        identified=False,
    )
    unidentified_service = CanonicalThesisService(
        ThesisContext(world_nodes=service.context.world_nodes, tensor=unidentified_tensor, constraints=service.context.constraints)
    )
    unidentified_decision = unidentified_service.build_decision(
        thesis,
        result,
        primary_budget=10_000_000.0,
        contamination_score=contamination,
    )
    assert unidentified_decision.status == ArtifactStatus.UNIDENTIFIED


def test_phase3_library_evaluation_and_memo_artifact() -> None:
    menu, optimization, service, _ = _phase3_stack()
    decisions = service.evaluate_library(
        optimization_engine=optimization,
        menu_manifest_id=menu.manifest_id,
        primary_budget=10_000_000.0,
        threshold_unit=1.0,
    )
    memo = InstitutionalMemoBuilder().build(
        snapshot_ts=menu.snapshot_ts,
        market=menu.market,
        horizon_trading_days=5,
        thesis_decisions=decisions,
        failure_artifacts=(),
    )
    assert len(decisions) == 4
    assert memo.market == "SPX"
    assert memo.headline.startswith("SPX 5d EWR memo:")
    assert len(memo.key_findings) >= 1


def test_phase3_manifest_and_threshold_guards_fail_closed() -> None:
    menu, optimization, service, _ = _phase3_stack()
    thesis = next(th for th in canonical_thesis_library() if th.thesis_id == "vol_repricing_no_spot_crash")
    request = service.build_request(thesis, menu_manifest_id=menu.manifest_id, threshold_unit=1.0)

    mismatch = replace(request, menu_manifest_id=f"{menu.manifest_id}:wrong")
    mismatch_result = optimization.solve_thesis(mismatch)
    assert mismatch_result.feasible is False
    assert "request_manifest_or_constraint_mismatch" in mismatch_result.diagnostics.notes

    non_positive = replace(request, threshold_unit=0.0)
    non_positive_result = optimization.solve_thesis(non_positive)
    assert non_positive_result.feasible is False
    assert "non_positive_threshold_unit" in non_positive_result.diagnostics.notes
