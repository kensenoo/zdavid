from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence

from .models import Market


@dataclass(frozen=True, slots=True)
class ResearchCandidate:
    """A documented research discrepancy, not an order instruction."""

    strategy: str
    market_id: str
    question: str
    outcome: str
    observed_probability: float
    reference_probability: float
    gap: float
    rationale: str


class Strategy(Protocol):
    name: str

    def evaluate(self, markets: Sequence[Market]) -> list[ResearchCandidate]: ...


@dataclass(frozen=True, slots=True)
class ProbabilityGapStrategy:
    """Compare explicit external research probabilities to observed market prices.

    Callers must supply and retain the provenance of every reference probability.
    The strategy intentionally has no execution, sizing, or order methods.
    """

    reference_probabilities: dict[tuple[str, str], float]
    minimum_absolute_gap: float = 0.05
    name: str = "probability-gap"

    def __post_init__(self) -> None:
        if not 0 <= self.minimum_absolute_gap <= 1:
            raise ValueError("minimum_absolute_gap must be between 0 and 1")
        if any(not 0 <= probability <= 1 for probability in self.reference_probabilities.values()):
            raise ValueError("reference probabilities must be between 0 and 1")

    def evaluate(self, markets: Sequence[Market]) -> list[ResearchCandidate]:
        candidates: list[ResearchCandidate] = []
        for market in markets:
            for outcome in market.outcomes:
                key = (market.id, outcome.name)
                reference = self.reference_probabilities.get(key)
                if reference is None or outcome.price is None:
                    continue
                gap = reference - outcome.price
                if abs(gap) < self.minimum_absolute_gap:
                    continue
                candidates.append(
                    ResearchCandidate(
                        strategy=self.name,
                        market_id=market.id,
                        question=market.question,
                        outcome=outcome.name,
                        observed_probability=outcome.price,
                        reference_probability=reference,
                        gap=gap,
                        rationale="Reference probability differs from the observed market probability; validate calibration, source provenance, liquidity, and costs before any simulation.",
                    )
                )
        return sorted(candidates, key=lambda candidate: abs(candidate.gap), reverse=True)
