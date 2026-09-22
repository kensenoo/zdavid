from __future__ import annotations

from dataclasses import dataclass


class AlphaValidationError(ValueError):
    """Raised when a fair-probability research assertion lacks valid evidence."""


@dataclass(frozen=True, slots=True)
class ProbabilityEstimate:
    market_id: str
    outcome: str
    fair_probability: float
    source: str
    confidence: float
    calibrated: bool = False

    def __post_init__(self) -> None:
        if not self.market_id or not self.outcome or not self.source.strip():
            raise AlphaValidationError("market_id, outcome, and source are required")
        if not 0 <= self.fair_probability <= 1 or not 0 <= self.confidence <= 1:
            raise AlphaValidationError("probability and confidence must be between 0 and 1")


@dataclass(frozen=True, slots=True)
class AlphaCandidate:
    estimate: ProbabilityEstimate
    market_probability: float
    edge: float

    @classmethod
    def from_estimate(cls, estimate: ProbabilityEstimate, market_probability: float) -> "AlphaCandidate":
        if not 0 <= market_probability <= 1:
            raise AlphaValidationError("market probability must be between 0 and 1")
        return cls(estimate, market_probability, estimate.fair_probability - market_probability)

    @property
    def is_research_eligible(self) -> bool:
        return self.estimate.calibrated
