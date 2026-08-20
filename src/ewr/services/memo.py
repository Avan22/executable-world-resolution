from __future__ import annotations

from collections import Counter

from ewr.contracts.artifacts import MemoArtifact
from ewr.contracts.thesis import ThesisDecision
from ewr.registry.hash_utils import stable_sha256


class InstitutionalMemoBuilder:
    def build(
        self,
        snapshot_ts: str,
        market: str,
        horizon_trading_days: int,
        thesis_decisions: tuple[ThesisDecision, ...],
        failure_artifacts: tuple[str, ...] = (),
    ) -> MemoArtifact:
        status_counts = Counter(decision.status.value for decision in thesis_decisions)
        headline = (
            f"{market} {horizon_trading_days}d EWR memo: "
            f"{status_counts.get('ACCEPT', 0)} accept, "
            f"{status_counts.get('REROUTE', 0)} reroute, "
            f"{status_counts.get('KILL', 0)} kill, "
            f"{status_counts.get('UNIDENTIFIED', 0)} unidentified"
        )

        key_findings = []
        accepted = [decision.thesis_id for decision in thesis_decisions if decision.status.value == "ACCEPT"]
        rerouted = [decision.thesis_id for decision in thesis_decisions if decision.status.value == "REROUTE"]
        killed = [decision.thesis_id for decision in thesis_decisions if decision.status.value == "KILL"]
        unidentified = [decision.thesis_id for decision in thesis_decisions if decision.status.value == "UNIDENTIFIED"]

        if accepted:
            key_findings.append("Executable theses: " + ", ".join(sorted(accepted)))
        if rerouted:
            key_findings.append("Budget-rerouted theses: " + ", ".join(sorted(rerouted)))
        if killed:
            key_findings.append("Killed theses: " + ", ".join(sorted(killed)))
        if unidentified:
            key_findings.append("Unidentified theses: " + ", ".join(sorted(unidentified)))
        if failure_artifacts:
            key_findings.append("Failure artifacts: " + ", ".join(sorted(failure_artifacts)))

        payload = {
            "snapshot_ts": snapshot_ts,
            "market": market,
            "horizon_trading_days": horizon_trading_days,
            "headline": headline,
            "thesis_decisions": [decision.__dict__ for decision in thesis_decisions],
            "failure_artifacts": failure_artifacts,
        }
        return MemoArtifact(
            artifact_id=stable_sha256(payload),
            snapshot_ts=snapshot_ts,
            market=market,
            horizon_trading_days=horizon_trading_days,
            headline=headline,
            thesis_decisions=thesis_decisions,
            key_findings=tuple(key_findings),
            failure_artifacts=failure_artifacts,
        )
