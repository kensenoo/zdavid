from __future__ import annotations

from dataclasses import dataclass

from .alpha import AlphaCandidate


@dataclass(frozen=True, slots=True)
class ShadowDecision:
    market_id: str
    outcome: str
    market_probability: float
    fair_probability: float
    edge: float
    reason: str


def observe(candidate: AlphaCandidate) -> ShadowDecision:
    """Capture a hypothetical decision for comparison; never submits an order."""
    return ShadowDecision(
        candidate.estimate.market_id,
        candidate.estimate.outcome,
        candidate.market_probability,
        candidate.estimate.fair_probability,
        candidate.edge,
        "shadow observation only; no order submitted",
    )
