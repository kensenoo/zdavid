from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


class BacktestError(ValueError):
    """Raised when an experiment lacks sufficient valid local observations."""


@dataclass(frozen=True, slots=True)
class BacktestReport:
    market_id: str
    outcome: str
    entry_at: str
    exit_at: str
    entry_price: float
    exit_price: float
    stake: float
    shares: float
    mark_to_market_value: float
    profit_loss: float
    return_pct: float


def buy_and_hold(history: Sequence[tuple[str, float]], *, market_id: str, outcome: str, stake: float) -> BacktestReport:
    """Replay a single paper position from first to last stored observation.

    This reports mark-to-market movement only. It excludes fees, spread, slippage,
    fills, settlement, and any claim of deployable performance.
    """
    if stake <= 0:
        raise BacktestError("stake must be positive")
    if len(history) < 2:
        raise BacktestError("at least two local price observations are required")
    entry_at, entry_price = history[0]
    exit_at, exit_price = history[-1]
    if not 0 < entry_price < 1 or not 0 <= exit_price <= 1:
        raise BacktestError("prices must be valid probabilities")
    shares = stake / entry_price
    value = shares * exit_price
    profit_loss = value - stake
    return BacktestReport(
        market_id=market_id,
        outcome=outcome,
        entry_at=entry_at,
        exit_at=exit_at,
        entry_price=entry_price,
        exit_price=exit_price,
        stake=stake,
        shares=shares,
        mark_to_market_value=value,
        profit_loss=profit_loss,
        return_pct=profit_loss / stake,
    )
