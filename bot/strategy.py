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
    signal_strength: Decimal
    required_strength: Decimal
    action: str
    reason: str
    bar_close_time_ms: int


@dataclass(frozen=True)
class MarketQualityDecision:
    allowed: bool
    spread_bps: Decimal
    reason: str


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
    round_trip_cost: Decimal = Decimal("0.003"),
    minimum_edge_buffer: Decimal = Decimal("0.001"),
    confirmation_bars: int = 3,
) -> TrendDecision:
    rows = list(candles)
    if fast_window < 2 or slow_window <= fast_window:
        raise ValueError("moving-average windows are invalid")
    if confirmation_bars < 1:
        raise ValueError("confirmation_bars must be positive")
    required_rows = slow_window + confirmation_bars - 1
    if len(rows) < required_rows:
        raise ValueError(f"at least {required_rows} closed candles are required")
    if min(entry_buffer, round_trip_cost, minimum_edge_buffer) < 0:
        raise ValueError("strategy buffers cannot be negative")

    closes = [as_decimal(row["close"], field="candle close") for row in rows]
    if any(price <= 0 for price in closes):
        raise ValueError("candle prices must be positive")
    fast_sma = sum(closes[-fast_window:]) / Decimal(fast_window)
    slow_sma = sum(closes[-slow_window:]) / Decimal(slow_window)
    signal_strength = fast_sma / slow_sma - Decimal("1")
    required_strength = max(entry_buffer, round_trip_cost + minimum_edge_buffer)
    if in_position:
        action = "sell" if fast_sma <= slow_sma else "hold"
        reason = "trend_reversal" if action == "sell" else "position_trend_intact"
    else:
        confirmed_strengths: list[Decimal] = []
        confirmed_slow_smas: list[Decimal] = []
        for offset in range(confirmation_bars - 1, -1, -1):
            end = len(closes) - offset
            fast = sum(closes[end - fast_window : end]) / Decimal(fast_window)
            slow = sum(closes[end - slow_window : end]) / Decimal(slow_window)
            confirmed_strengths.append(fast / slow - Decimal("1"))
            confirmed_slow_smas.append(slow)
        edge_confirmed = all(
            strength >= required_strength for strength in confirmed_strengths
        )
        slow_trend_rising = all(
            current > previous
            for previous, current in zip(
                confirmed_slow_smas, confirmed_slow_smas[1:]
            )
        )
        action = "buy" if edge_confirmed and slow_trend_rising else "observe"
        reason = (
            "confirmed_trend_after_costs"
            if action == "buy"
            else "insufficient_edge"
            if signal_strength < required_strength
            else "trend_not_confirmed"
        )
    return TrendDecision(
        price=closes[-1],
        fast_sma=fast_sma,
        slow_sma=slow_sma,
        signal_strength=signal_strength,
        required_strength=required_strength,
        action=action,
        reason=reason,
        bar_close_time_ms=int(rows[-1]["close_time_ms"]),
    )


def entry_market_quality(
    *, bid: Decimal, ask: Decimal, max_spread_bps: Decimal
) -> MarketQualityDecision:
    """Reject entries whose live spread exceeds the modeled slippage budget."""
    if bid <= 0 or ask <= 0 or ask < bid:
        raise ValueError("bid and ask must be positive and ordered")
    if max_spread_bps < 0:
        raise ValueError("max_spread_bps cannot be negative")
    midpoint = (bid + ask) / Decimal("2")
    spread_bps = (ask - bid) / midpoint * Decimal("10000")
    allowed = spread_bps <= max_spread_bps
    return MarketQualityDecision(
        allowed=allowed,
        spread_bps=spread_bps,
        reason="spread_within_budget" if allowed else "spread_exceeds_budget",
    )
