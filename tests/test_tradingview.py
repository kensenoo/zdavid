import pytest

from bot.tradingview import parse_signal


def test_parses_valid_signal():
    signal = parse_signal(
        {
            "secret": "shared",
            "action": "BUY",
            "symbol": "btcusdt",
            "price": 64000,
            "stop_price": 63000,
        },
        "shared",
    )
    assert signal.action == "buy"
    assert signal.symbol == "BTCUSDT"
    assert signal.price == "64000"
    assert signal.stop_price == "63000"


def test_rejects_invalid_secret():
    with pytest.raises(PermissionError):
        parse_signal({"secret": "wrong", "action": "buy", "symbol": "BTCUSDT"}, "shared")


def test_rejects_unsupported_action():
    with pytest.raises(ValueError):
        parse_signal({"secret": "shared", "action": "hold", "symbol": "BTCUSDT"}, "shared")
