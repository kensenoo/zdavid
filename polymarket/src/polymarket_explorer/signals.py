from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .history import SnapshotStore
from .models import Market


@dataclass(frozen=True, slots=True)
class PriceChange:
    market_id: str
    question: str
    outcome: str
    previous: float
    current: float

    @property
    def change(self) -> float:
        return self.current - self.previous


def observe_price_changes(markets: Iterable[Market], store: SnapshotStore, *, before: str, minimum_absolute_change: float = 0.0) -> list[PriceChange]:
    """Return observable outcome-price changes; never a trade recommendation."""
    if minimum_absolute_change < 0:
        raise ValueError("minimum_absolute_change must be non-negative")
    changes: list[PriceChange] = []
    for market in markets:
        for outcome in market.outcomes:
            if outcome.price is None:
                continue
            previous = store.previous_price(market.id, outcome.name, before=before)
            if previous is None or abs(outcome.price - previous) < minimum_absolute_change:
                continue
            changes.append(PriceChange(market.id, market.question, outcome.name, previous, outcome.price))
    return sorted(changes, key=lambda change: abs(change.change), reverse=True)
