from __future__ import annotations

from collections.abc import Iterable, Sequence

from .models import Market
from .strategies import ResearchCandidate, Strategy


class StrategyRegistry:
    """Named, explicit strategy collection for research-only evaluation."""

    def __init__(self, strategies: Iterable[Strategy] = ()) -> None:
        self._strategies: dict[str, Strategy] = {}
        for strategy in strategies:
            self.register(strategy)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._strategies)

    def register(self, strategy: Strategy) -> None:
        if not strategy.name.strip():
            raise ValueError("strategy name must not be blank")
        if strategy.name in self._strategies:
            raise ValueError(f"strategy already registered: {strategy.name}")
        self._strategies[strategy.name] = strategy

    def evaluate_all(self, markets: Sequence[Market]) -> list[ResearchCandidate]:
        """Evaluate every registered strategy without passing candidates to execution."""
        candidates = [candidate for strategy in self._strategies.values() for candidate in strategy.evaluate(markets)]
        return sorted(candidates, key=lambda candidate: (candidate.strategy, -abs(candidate.gap), candidate.market_id, candidate.outcome))
