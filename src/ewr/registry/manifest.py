from __future__ import annotations

from dataclasses import dataclass

from ewr.registry.hash_utils import stable_sha256


@dataclass(frozen=True)
class RunIdentity:
    timestamp: str
    market: str
    horizon_trading_days: int
    quote_snapshot_hash: str
    menu_manifest_hash: str
    chart_version: str
    payoff_engine_version: str
    constraint_hash: str
    solver_config_version: str
    code_commit: str

    def fingerprint(self) -> str:
        return stable_sha256(self)

