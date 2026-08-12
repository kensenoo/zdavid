from decimal import Decimal

import pytest

from bot.market_rules import parse_binance_rules, parse_okx_rules


def test_parses_binance_spot_filters_and_rounds_market_quantity():
    payload = {
        "symbols": [{
            "symbol": "BTCUSDT",
            "status": "TRADING",
            "filters": [
                {
                    "filterType": "PRICE_FILTER",
                    "tickSize": "0.01",
                },
                {
                    "filterType": "LOT_SIZE",
                    "minQty": "0.00001",
                    "stepSize": "0.00001",
                },
                {
                    "filterType": "MIN_NOTIONAL",
                    "minNotional": "10",
                },
            ],
        }],
    }
    rules = parse_binance_rules(payload, "btcusdt")
    assert rules.enabled
    assert rules.round_quantity(Decimal("0.123456")) == Decimal("0.12345")
    rules.validate_market_order(Decimal("0.001"), Decimal("65000"))


def test_binance_rules_reject_too_small_notional():
    payload = {
        "symbols": [{
            "symbol": "BTCUSDT",
            "status": "TRADING",
            "filters": [
                {"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                {
                    "filterType": "LOT_SIZE",
                    "minQty": "0.00001",
                    "stepSize": "0.00001",
                },
                {
                    "filterType": "NOTIONAL",
                    "minNotional": "10",
                },
            ],
        }],
    }
    rules = parse_binance_rules(payload, "BTCUSDT")
    with pytest.raises(ValueError, match="below minimum"):
        rules.validate_market_order(Decimal("0.0001"), Decimal("50000"))


def test_parses_okx_public_instrument_rules():
    payload = {
        "code": "0",
        "data": [{
            "instType": "SPOT",
            "instId": "ETH-USDT",
            "state": "live",
            "tickSz": "0.01",
            "lotSz": "0.000001",
            "minSz": "0.00001",
        }],
    }
    rules = parse_okx_rules(payload, "ETHUSDT")
    assert rules.exchange == "okx"
    assert rules.enabled
    assert rules.quantity_step == Decimal("0.000001")
