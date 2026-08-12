from decimal import Decimal

import pytest

from bot.strategy import closed_candles, entry_market_quality, moving_average_decision


def candles(prices):
    return [
        {
            "close": str(price),
            "close_time_ms": index,
        }
        for index, price in enumerate(prices, start=1)
    ]


def test_open_candle_is_excluded():
    rows = candles(range(1, 22))
    assert len(closed_candles(rows, now_ms=20)) == 20


def test_candles_must_be_unique_and_chronological():
    rows = [{"close": "1", "close_time_ms": 2}, {"close": "2", "close_time_ms": 1}]
    with pytest.raises(ValueError, match="chronological"):
        closed_candles(rows, now_ms=10)


def test_trend_strategy_enters_only_with_buffer_and_exits_on_reversal():
    upward = moving_average_decision(
        candles(range(1, 31)),
        in_position=False,
    )
    downward = moving_average_decision(
        candles(range(30, 0, -1)),
        in_position=True,
    )
    assert upward.action == "buy"
    assert upward.reason == "confirmed_trend_after_costs"
    assert upward.price == Decimal("30")
    assert downward.action == "sell"


def test_trend_strategy_rejects_edge_that_does_not_cover_costs():
    prices = [Decimal("100")] * 25 + [Decimal("100.1")] * 5
    decision = moving_average_decision(candles(prices), in_position=False)
    assert decision.action == "observe"
    assert decision.reason == "insufficient_edge"
    assert decision.required_strength == Decimal("0.004")


def test_trend_strategy_requires_three_confirmed_bars():
    prices = [Decimal("100")] * 28 + [Decimal("110")] * 2
    decision = moving_average_decision(candles(prices), in_position=False)
    assert decision.action == "observe"
    assert decision.reason == "trend_not_confirmed"


def test_market_quality_rejects_spread_above_slippage_budget():
    accepted = entry_market_quality(
        bid=Decimal("99.98"), ask=Decimal("100.02"), max_spread_bps=Decimal("5")
    )
    rejected = entry_market_quality(
        bid=Decimal("99.95"), ask=Decimal("100.05"), max_spread_bps=Decimal("5")
    )
    assert accepted.allowed is True
    assert rejected.allowed is False
    assert rejected.reason == "spread_exceeds_budget"
