from ewr.contracts.common import Severity
from ewr.falsification.catalog import RULES


def test_hard_kill_rules_are_registered() -> None:
    hard_kills = {rule.rule_id for rule in RULES if rule.severity == Severity.HARD_KILL}
    assert "benchmark_equivalence" in hard_kills
    assert "no_flat_rank_divergence" in hard_kills
    assert "failure_state_suppression" in hard_kills

