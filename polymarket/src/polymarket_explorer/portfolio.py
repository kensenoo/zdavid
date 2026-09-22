from __future__ import annotations

from dataclasses import dataclass

from .paper import PaperBroker


class PortfolioRejected(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class PortfolioLimits:
    max_market_cost: float
    max_total_cost: float

    def __post_init__(self) -> None:
        if self.max_market_cost <= 0 or self.max_total_cost <= 0:
            raise ValueError("portfolio limits must be positive")
        if self.max_market_cost > self.max_total_cost:
            raise ValueError("per-market limit cannot exceed total limit")


class PortfolioManager:
    """Aggregate paper exposure guard; independent from strategy selection."""

    def __init__(self, limits: PortfolioLimits) -> None:
        self.limits = limits

    def approve(self, broker: PaperBroker, *, market_id: str, proposed_cost: float) -> None:
        if proposed_cost <= 0:
            raise PortfolioRejected("proposed cost must be positive")
        positions = broker.positions()
        market_cost = sum(cost for position_market, _, _, cost in positions if position_market == market_id)
        total_cost = sum(cost for _, _, _, cost in positions)
        if market_cost + proposed_cost > self.limits.max_market_cost:
            raise PortfolioRejected("market exposure exceeds portfolio limit")
        if total_cost + proposed_cost > self.limits.max_total_cost:
            raise PortfolioRejected("total exposure exceeds portfolio limit")
