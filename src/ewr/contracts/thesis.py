from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping

from ewr.contracts.common import ArtifactStatus


class CanonicalThesisId(str, Enum):
    DOWNSIDE_NO_VOL_SHIFT = "downside_no_vol_shift"
    VOL_REPRICING_NO_SPOT_CRASH = "vol_repricing_no_spot_crash"
    SKEW_STEEPENING_FLAT_ATM = "skew_steepening_flat_atm"
    TERM_STEEPENING_FLAT_SPOT_VOL = "term_steepening_flat_spot_vol"


@dataclass(frozen=True)
class ThesisDefinition:
    thesis_id: str
    label: str
    target_direction: Mapping[str, float]
    nuisance_basis_ids: tuple[str, ...]
    normalization_rule: str


@dataclass(frozen=True)
class ThesisDecision:
    thesis_id: str
    status: ArtifactStatus
    resolution_score: float | None
    contamination_score: float | None
    minimum_capital_to_isolation: float | None
    blocking_constraints: tuple[str, ...] = field(default_factory=tuple)
    rationale: tuple[str, ...] = field(default_factory=tuple)

