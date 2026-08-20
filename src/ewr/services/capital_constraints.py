from __future__ import annotations

from typing import Protocol

from ewr.contracts.optimization import ConstraintSet, MenuManifest
from ewr.registry.hash_utils import stable_sha256


class CapitalConstraintEngine(Protocol):
    def build_constraints(self, menu: MenuManifest) -> ConstraintSet: ...


class StaticConstraintEngine:
    def __init__(self, raw_config: dict) -> None:
        self.raw_config = raw_config

    def build_constraints(self, menu: MenuManifest) -> ConstraintSet:
        payload = {
            "constraint_version": self.raw_config["constraint_version"],
            "budget_ladder": tuple(self.raw_config["budgets"]["ladder"]),
            "contamination_rho": float(self.raw_config["contamination"]["rho"]),
            "nuisance_pair_cap_unit": float(self.raw_config["contamination"]["nuisance_pair_cap_unit"]),
            "hard_limits": {
                "per_contract_oi_ratio": float(self.raw_config["caps"]["per_contract_oi_ratio"]),
                "per_expiry_gross_vega": float(self.raw_config["caps"]["per_expiry_gross_vega"]),
                "per_strike_gross_notional": float(self.raw_config["caps"]["per_strike_gross_notional"]),
                "nearest_expiry_gross_gamma": float(self.raw_config["caps"]["nearest_expiry_gross_gamma"]),
                "total_gross_premium": float(self.raw_config["caps"]["total_gross_premium"]),
                "total_gross_margin": float(self.raw_config["caps"]["total_gross_margin"]),
                "short_credit_haircut": float(self.raw_config["capital"]["short_credit_haircut"]),
                "financing_spread_bps": float(self.raw_config["capital"]["financing_spread_bps"]),
            },
        }
        _ = stable_sha256({"menu_manifest_id": menu.manifest_id, **payload})
        return ConstraintSet(
            constraint_version=payload["constraint_version"],
            budget_ladder=tuple(payload["budget_ladder"]),
            contamination_rho=payload["contamination_rho"],
            nuisance_pair_cap_unit=payload["nuisance_pair_cap_unit"],
            hard_limits=payload["hard_limits"],
        )
