from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable

from bot.market_rules import as_decimal


@dataclass(frozen=True)
class TrendDecision:
    price: Decimal
    fast_sma: Decimal
    slow_sma: Decimal
    action: str
    bar_close_time_ms: int


def closed_candles(
    candles: Iterable[dict[str, Any]], *, now_ms: int
) -> list[dict[str, Any]]:
    """Keep only complete, strictly chronological candles."""
    result = [
        candle
        for candle in candles
        if int(candle["close_time_ms"]) <= now_ms
    ]
    close_times = [int(candle["close_time_ms"]) for candle in result]
    if close_times != sorted(set(close_times)):
        raise ValueError("candles must be unique and chronological")
    return result


def moving_average_decision(
    candles: Iterable[dict[str, Any]],
    *,
    in_position: bool,
    fast_window: int = 5,
    slow_window: int = 20,
    entry_buffer: Decimal = Decimal("0.001"),
) -> TrendDecision:
    rows = list(candles)
    if fast_window < 2 or slow_window <= fast_window:
        raise ValueError("moving-average windows are invalid")
    if len(rows) < slow_window:
        raise ValueError(f"at least {slow_window} closed candles are required")

    closes = [as_decimal(row["close"], field="candle close") for row in rows]
    if any(price <= 0 for price in closes):
        raise ValueError("candle prices must be positive")
    fast_sma = sum(closes[-fast_window:]) / Decimal(fast_window)
    slow_sma = sum(closes[-slow_window:]) / Decimal(slow_window)
    if in_position:
        action = "sell" if fast_sma <= slow_sma else "hold"
    else:
        action = "buy" if fast_sma >= slow_sma * (Decimal("1") + entry_buffer) else "observe"
    return TrendDecision(
        price=closes[-1],
        fast_sma=fast_sma,
        slow_sma=slow_sma,
        action=action,
        bar_close_time_ms=int(rows[-1]["close_time_ms"]),
    )
