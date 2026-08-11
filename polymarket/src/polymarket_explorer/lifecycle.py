from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class StrategyState(str, Enum):
    RESEARCH = "research"
    PAPER = "paper"
    RETIRED = "retired"


@dataclass(frozen=True, slots=True)
class StrategyRecord:
    name: str
    state: StrategyState
    evidence_reference: str


class StrategyLifecycle:
    """Explicit promotion policy: only research and paper states exist here."""

    def __init__(self) -> None:
        self._records: dict[str, StrategyRecord] = {}

    def register(self, name: str, evidence_reference: str) -> StrategyRecord:
        if not name.strip() or not evidence_reference.strip():
            raise ValueError("name and evidence reference are required")
        if name in self._records:
            raise ValueError("strategy already registered")
        record = StrategyRecord(name, StrategyState.RESEARCH, evidence_reference)
        self._records[name] = record
        return record

    def promote_to_paper(self, name: str, evidence_reference: str) -> StrategyRecord:
        existing = self._records[name]
        if existing.state is not StrategyState.RESEARCH or not evidence_reference.strip():
            raise ValueError("only research strategies with evidence can enter paper mode")
        record = StrategyRecord(name, StrategyState.PAPER, evidence_reference)
        self._records[name] = record
        return record

    def retire(self, name: str, evidence_reference: str) -> StrategyRecord:
        if not evidence_reference.strip():
            raise ValueError("retirement evidence is required")
        record = StrategyRecord(name, StrategyState.RETIRED, evidence_reference)
        self._records[name] = record
        return record
