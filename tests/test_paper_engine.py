from decimal import Decimal

import pytest

from bot.market_rules import SpotMarketRules
from bot.paper import PaperBroker
from bot.paper_engine import PaperTradingEngine
from bot.tradingview import TradingViewSignal


def test_engine_requires_stop_for_buy_signal(tmp_path):
    market_rules = SpotMarketRules(
        exchange="okx",
        symbol="BTCUSDT",
        enabled=True,
        tick_size=Decimal("0.01"),
        quantity_step=Decimal("0.000001"),
        min_quantity=Decimal("0.00001"),
    )
    paper = PaperBroker(
        state_path=tmp_path / "state.json",
        ledger_path=tmp_path / "ledger.jsonl",
        initial_cash=Decimal("10000"),
    )
    engine = PaperTradingEngine(
        exchange="okx",
        broker=paper,
        rules_loader=lambda _exchange, _symbol: market_rules,
        price_loader=lambda _exchange, _symbol: Decimal("50000"),
    )

    with pytest.raises(ValueError, match="stop_price"):
        engine.process_signal(
            TradingViewSignal("buy", "BTCUSDT", None, "1h", "entry-1")
        )


def test_engine_executes_paper_buy_with_unique_id(tmp_path):
    market_rules = SpotMarketRules(
        exchange="okx",
        symbol="ETHUSDT",
        enabled=True,
        tick_size=Decimal("0.01"),
        quantity_step=Decimal("0.000001"),
        min_quantity=Decimal("0.00001"),
    )
    paper = PaperBroker(
        state_path=tmp_path / "state.json",
        ledger_path=tmp_path / "ledger.jsonl",
        initial_cash=Decimal("10000"),
    )
    engine = PaperTradingEngine(
        exchange="okx",
        broker=paper,
        rules_loader=lambda _exchange, _symbol: market_rules,
        price_loader=lambda _exchange, _symbol: Decimal("3000"),
    )
    fill = engine.process_signal(
        TradingViewSignal(
            "buy",
            "ETHUSDT",
            None,
            "1h",
            "eth-entry-1",
            stop_price="2940",
        )
    )
    assert fill.side == "buy"
    assert fill.exchange == "okx"
    assert "ETHUSDT" in paper.positions


def test_engine_check_stops_closes_triggered_position(tmp_path):
    market_rules = SpotMarketRules(
        exchange="okx",
        symbol="BTCUSDT",
        enabled=True,
        tick_size=Decimal("0.01"),
        quantity_step=Decimal("0.000001"),
        min_quantity=Decimal("0.00001"),
    )
    price = Decimal("50000")
    paper = PaperBroker(
        state_path=tmp_path / "state.json",
        ledger_path=tmp_path / "ledger.jsonl",
        initial_cash=Decimal("10000"),
    )
    engine = PaperTradingEngine(
        exchange="okx",
        broker=paper,
        rules_loader=lambda _exchange, _symbol: market_rules,
        price_loader=lambda _exchange, _symbol: price,
    )
    engine.process_signal(
        TradingViewSignal(
            "buy",
            "BTCUSDT",
            "50000",
            "1h",
            "entry-1",
            stop_price="49000",
        )
    )
    price = Decimal("48900")
    fills = engine.check_stops()
    assert len(fills) == 1
    assert fills[0].reason == "stop_loss"
    assert "BTCUSDT" not in paper.positions
