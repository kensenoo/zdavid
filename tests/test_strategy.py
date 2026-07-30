from decimal import Decimal

import pytest

from bot.strategy import closed_candles, moving_average_decision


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
        candles(range(1, 21)),
        in_position=False,
    )
    downward = moving_average_decision(
        candles(range(20, 0, -1)),
        in_position=True,
    )
    assert upward.action == "buy"
    assert upward.price == Decimal("20")
    assert downward.action == "sell"
