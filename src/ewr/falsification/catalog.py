from __future__ import annotations

from dataclasses import dataclass

from ewr.contracts.common import Severity


@dataclass(frozen=True)
class FalsificationRule:
    rule_id: str
    severity: Severity
    description: str


RULES: tuple[FalsificationRule, ...] = (
    FalsificationRule(
        rule_id="benchmark_equivalence",
        severity=Severity.HARD_KILL,
        description="Benchmark stack reproduces EWR labels or contamination ordering.",
    ),
    FalsificationRule(
        rule_id="no_flat_rank_divergence",
        severity=Severity.HARD_KILL,
        description="Flat classical span dates do not exhibit material EWR movement.",
    ),
    FalsificationRule(
        rule_id="chart_instability",
        severity=Severity.HARD_KILL,
        description="Approved chart perturbations flip too many thesis labels or alter topology.",
    ),
    FalsificationRule(
        rule_id="quote_instability",
        severity=Severity.HARD_KILL,
        description="One-tick quote perturbations destabilize key separation costs materially.",
    ),
    FalsificationRule(
        rule_id="contamination_cap_failure",
        severity=Severity.HARD_KILL,
        description="Contamination-constrained portfolios fail to reduce realized nuisance exposure.",
    ),
    FalsificationRule(
        rule_id="duplication_invariance_failure",
        severity=Severity.HARD_KILL,
        description="Duplicating collinear contracts changes results materially.",
    ),
    FalsificationRule(
        rule_id="failure_state_suppression",
        severity=Severity.HARD_KILL,
        description="System emits friendly results when failure states should be first-class outputs.",
    ),
)

