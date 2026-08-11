from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Sequence

from .models import Market

SortField = Literal["volume", "liquidity"]


@dataclass(frozen=True, slots=True)
class ScanCriteria:
    """Explicit, read-only market-discovery filters."""

    min_volume: float = 0.0
    min_liquidity: float = 0.0
    sort_by: SortField = "volume"

    def __post_init__(self) -> None:
        if self.min_volume < 0 or self.min_liquidity < 0:
            raise ValueError("minimum volume and liquidity must be non-negative")


def scan(markets: Sequence[Market], criteria: ScanCriteria) -> list[Market]:
    """Filter active, open markets and rank them by a declared metric.

    This function deliberately reports observable market properties only; it does
    not generate a trading signal or recommendation.
    """
    eligible = [
        market
        for market in markets
        if market.active
        and not market.closed
        and (market.volume or 0.0) >= criteria.min_volume
        and (market.liquidity or 0.0) >= criteria.min_liquidity
    ]
    key = (lambda market: market.volume or 0.0) if criteria.sort_by == "volume" else (lambda market: market.liquidity or 0.0)
    return sorted(eligible, key=key, reverse=True)
