from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from bot.market_rules import SpotMarketRules
from bot.paper import PaperBroker


def rules(symbol: str = "BTCUSDT") -> SpotMarketRules:
    return SpotMarketRules(
        exchange="okx",
        symbol=symbol,
        enabled=True,
        tick_size=Decimal("0.01"),
        quantity_step=Decimal("0.000001"),
        min_quantity=Decimal("0.00001"),
    )


def broker(tmp_path) -> PaperBroker:
    return PaperBroker(
        state_path=tmp_path / "state.json",
        ledger_path=tmp_path / "ledger.jsonl",
        initial_cash=Decimal("10000"),
        fee_bps=Decimal("10"),
        slippage_bps=Decimal("5"),
    )


def test_risk_sized_buy_stays_inside_loss_and_exposure_caps(tmp_path):
    paper = broker(tmp_path)
    fill = paper.buy(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("50000"),
        stop_price=Decimal("49000"),
        rules=rules(),
        alert_id="entry-1",
        timestamp=datetime(2026, 7, 30, tzinfo=timezone.utc),
    )

    position = paper.positions["BTCUSDT"]
    equity_before = Decimal("10000")
    estimated_loss = (
        (position.entry_price - position.stop_price) * position.quantity
        + position.entry_fee
        + position.stop_price * position.quantity * Decimal("0.001")
    )
    assert estimated_loss <= equity_before * Decimal("0.01")
    assert position.entry_price * position.quantity <= equity_before * Decimal("0.20")
    assert fill.side == "buy"
    assert (tmp_path / "ledger.jsonl").read_text().count("\n") == 1


def test_altcoin_exposure_is_capped_at_five_percent(tmp_path):
    paper = broker(tmp_path)
    paper.buy(
        exchange="okx",
        symbol="BNBUSDT",
        market_price=Decimal("1000"),
        stop_price=Decimal("980"),
        rules=rules("BNBUSDT"),
        alert_id="bnb-entry",
    )
    position = paper.positions["BNBUSDT"]
    assert position.entry_price * position.quantity <= Decimal("500")


def test_portfolio_exposure_is_capped_at_thirty_percent(tmp_path):
    paper = broker(tmp_path)
    paper.buy(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("100"),
        stop_price=Decimal("98"),
        rules=rules("BTCUSDT"),
        alert_id="btc-entry",
    )
    paper.buy(
        exchange="okx",
        symbol="ETHUSDT",
        market_price=Decimal("100"),
        stop_price=Decimal("98"),
        rules=rules("ETHUSDT"),
        alert_id="eth-entry",
    )
    exposure = sum(
        paper.last_prices[symbol] * position.quantity
        for symbol, position in paper.positions.items()
    )
    assert exposure <= Decimal(paper.snapshot()["equity"]) * Decimal("0.30")


def test_sell_includes_both_sides_of_fees_in_realized_pnl(tmp_path):
    paper = broker(tmp_path)
    opened = paper.buy(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("50000"),
        stop_price=Decimal("49000"),
        rules=rules(),
        alert_id="entry-1",
    )
    closed = paper.sell(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("51000"),
        rules=rules(),
        alert_id="exit-1",
    )

    gross_move = (closed.fill_price - opened.fill_price) * closed.quantity
    assert closed.realized_pnl == gross_move - opened.fee - closed.fee
    assert paper.consecutive_losses == 0


def test_duplicate_alert_is_rejected(tmp_path):
    paper = broker(tmp_path)
    paper.buy(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("50000"),
        stop_price=Decimal("49000"),
        rules=rules(),
        alert_id="same-id",
    )
    with pytest.raises(ValueError, match="duplicate alert"):
        paper.sell(
            exchange="okx",
            symbol="BTCUSDT",
            market_price=Decimal("51000"),
            rules=rules(),
            alert_id="same-id",
        )


def test_losing_symbol_cools_down_for_one_slow_window(tmp_path):
    paper = broker(tmp_path)
    start = datetime(2026, 7, 1, tzinfo=timezone.utc)
    paper.buy(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("100"),
        stop_price=Decimal("98"),
        rules=rules(),
        alert_id="entry-1",
        timestamp=start,
    )
    paper.sell(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("99"),
        rules=rules(),
        alert_id="exit-1",
        timestamp=start + timedelta(minutes=5),
    )

    with pytest.raises(PermissionError, match="cooling down"):
        paper.buy(
            exchange="okx",
            symbol="BTCUSDT",
            market_price=Decimal("100"),
            stop_price=Decimal("98"),
            rules=rules(),
            alert_id="entry-blocked",
            timestamp=start + timedelta(minutes=100),
        )

    fill = paper.buy(
        exchange="okx",
        symbol="BTCUSDT",
        market_price=Decimal("100"),
        stop_price=Decimal("98"),
        rules=rules(),
        alert_id="entry-after-cooldown",
        timestamp=start + timedelta(minutes=106),
    )
    assert fill.side == "buy"


def test_five_consecutive_losses_halt_new_entries_for_seven_days(tmp_path):
    paper = PaperBroker(
        state_path=tmp_path / "state.json",
        ledger_path=tmp_path / "ledger.jsonl",
        initial_cash=Decimal("10000"),
        loss_cooldown_minutes=0,
    )
    start = datetime(2026, 7, 1, tzinfo=timezone.utc)
    for index in range(5):
        paper.buy(
            exchange="okx",
            symbol="BTCUSDT",
            market_price=Decimal("100"),
            stop_price=Decimal("98"),
            rules=rules(),
            alert_id=f"entry-{index}",
            timestamp=start + timedelta(hours=index * 2),
        )
        paper.sell(
            exchange="okx",
            symbol="BTCUSDT",
            market_price=Decimal("99"),
            rules=rules(),
            alert_id=f"exit-{index}",
            timestamp=start + timedelta(hours=index * 2 + 1),
        )

    assert paper.consecutive_losses == 5
    assert paper.halted_until is not None
    with pytest.raises(PermissionError, match="halted"):
        paper.buy(
            exchange="okx",
            symbol="BTCUSDT",
            market_price=Decimal("100"),
            stop_price=Decimal("98"),
            rules=rules(),
            alert_id="entry-blocked",
            timestamp=start + timedelta(days=1),
        )
