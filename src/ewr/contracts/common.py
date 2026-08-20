from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping


class ArtifactStatus(str, Enum):
    ACCEPT = "ACCEPT"
    REROUTE = "REROUTE"
    KILL = "KILL"
    UNIDENTIFIED = "UNIDENTIFIED"


class Severity(str, Enum):
    HARD_KILL = "HARD_KILL"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass(frozen=True)
class HashRef:
    algorithm: str
    digest: str


@dataclass(frozen=True)
class Diagnostics:
    primal_feasibility: float | None = None
    dual_feasibility: float | None = None
    relative_gap: float | None = None
    instability_score: float | None = None
    active_constraints: tuple[str, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class TaggedValue:
    value: float
    unit: str
    metadata: Mapping[str, str] = field(default_factory=dict)

