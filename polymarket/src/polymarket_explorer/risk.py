from __future__ import annotations

from dataclasses import dataclass

from .paper import PaperBroker


class RiskRejected(ValueError):
    """Raised when a proposed paper order exceeds an explicit hard limit."""


@dataclass(frozen=True, slots=True)
class RiskLimits:
    max_order_cost: float
    max_total_cost: float

    def __post_init__(self) -> None:
        if self.max_order_cost <= 0 or self.max_total_cost <= 0:
            raise ValueError("risk limits must be positive")
        if self.max_order_cost > self.max_total_cost:
            raise ValueError("max_order_cost cannot exceed max_total_cost")


class RiskGate:
    """Hard limits for the local paper ledger; no bypass path is exposed."""

    def __init__(self, limits: RiskLimits) -> None:
        self.limits = limits

    def approve_paper_buy(self, broker: PaperBroker, *, shares: float, price: float) -> None:
        proposed_cost = shares * price
        if proposed_cost > self.limits.max_order_cost:
            raise RiskRejected(f"paper order cost {proposed_cost:.2f} exceeds per-order limit {self.limits.max_order_cost:.2f}")
        deployed = sum(cost for _, _, _, cost in broker.positions())
        if deployed + proposed_cost > self.limits.max_total_cost:
            raise RiskRejected(f"paper exposure {deployed + proposed_cost:.2f} exceeds total limit {self.limits.max_total_cost:.2f}")
