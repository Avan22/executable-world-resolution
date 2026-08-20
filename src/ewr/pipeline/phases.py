from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PhaseDefinition:
    phase_id: str
    name: str
    objective: str
    go_no_go: str


PHASES: tuple[PhaseDefinition, ...] = (
    PhaseDefinition(
        phase_id="phase_0",
        name="deterministic_harness",
        objective="Bit-identical replay of menu, surface fit, and payoff cube.",
        go_no_go="bit_identical_replay",
    ),
    PhaseDefinition(
        phase_id="phase_1",
        name="local_tensor",
        objective="Stable local tensor with low analytic-versus-probe disagreement.",
        go_no_go="tensor_stability",
    ),
    PhaseDefinition(
        phase_id="phase_2",
        name="pairwise_partition",
        objective="Stable pairwise LP engine and executable partition.",
        go_no_go="duplication_and_quote_stability",
    ),
    PhaseDefinition(
        phase_id="phase_3",
        name="contamination_gating",
        objective="Feasible-set contamination control changes real portfolio decisions.",
        go_no_go="feasible_set_contamination_control",
    ),
    PhaseDefinition(
        phase_id="phase_4",
        name="flagship_empirical_proof",
        objective="Flat-rank divergence with realized contamination validation.",
        go_no_go="benchmark_substitution_defeat",
    ),
    PhaseDefinition(
        phase_id="phase_5",
        name="menu_expansion_value",
        objective="Rank the marginal value of executable menu blocks on the same dated snapshot.",
        go_no_go="expansion_refines_resolution",
    ),
    PhaseDefinition(
        phase_id="phase_6",
        name="public_spx_ingestion",
        objective="Deterministic ingestion and replay of official public SPX snapshot files at study scale.",
        go_no_go="public_file_replay_and_lineage",
    ),
    PhaseDefinition(
        phase_id="phase_7",
        name="free_source_bridge",
        objective="Deterministic bridge for zero-cost local archives, cached live chains, and manual SPX chain exports with explicit provenance limits.",
        go_no_go="honest_free_source_lineage_without_false_equivalence",
    ),
)
