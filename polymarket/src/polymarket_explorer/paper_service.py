from __future__ import annotations

from .paper import PaperBroker, PaperOrder
from .risk import RiskGate


class PaperTradingService:
    """Only supported paper-order path: a risk approval always precedes storage."""

    def __init__(self, broker: PaperBroker, risk_gate: RiskGate) -> None:
        self.broker = broker
        self.risk_gate = risk_gate

    def buy(self, market_id: str, outcome: str, *, shares: float, price: float) -> PaperOrder:
        self.risk_gate.approve_paper_buy(self.broker, shares=shares, price=price)
        return self.broker.buy(market_id, outcome, shares=shares, price=price)
