from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from .models import Market
from .scanner import ScanCriteria, scan
from .strategies import ResearchCandidate
from .strategy_registry import StrategyRegistry


class MarketSource(Protocol):
    def list_markets(self, *, limit: int, active: bool = True, closed: bool = False) -> list[Market]: ...


@dataclass(frozen=True, slots=True)
class ResearchRun:
    run_at: str
    fetched_market_count: int
    eligible_market_count: int
    candidates: tuple[ResearchCandidate, ...]


class ResearchFramework:
    """Orchestrates a read-only research pass; it has no execution dependency."""

    def __init__(self, source: MarketSource, registry: StrategyRegistry) -> None:
        self.source = source
        self.registry = registry

    def run(self, *, limit: int, criteria: ScanCriteria) -> ResearchRun:
        fetched = self.source.list_markets(limit=limit, active=True, closed=False)
        eligible = scan(fetched, criteria)
        candidates = self.registry.evaluate_all(eligible)
        return ResearchRun(
            run_at=datetime.now(timezone.utc).isoformat(),
            fetched_market_count=len(fetched),
            eligible_market_count=len(eligible),
            candidates=tuple(candidates),
        )
