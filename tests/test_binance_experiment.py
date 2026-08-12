from datetime import datetime, timedelta, timezone
from decimal import Decimal

from bot.binance_experiment import (
    BinancePaperExperiment,
    ExperimentConfig,
    ExperimentPaths,
    build_report,
)
from bot.market_rules import SpotMarketRules
from bot.paper import PaperBroker
from bot.paper_engine import PaperTradingEngine


class FakeClient:
    def klines(self, symbol, interval, limit):
        return [
            {
                "close": str(100 + index),
                "close_time_ms": index,
            }
            for index in range(1, 31)
        ]

    def ticker(self, symbol):
        return {"symbol": symbol, "price": "131"}

    def book_ticker(self, symbol):
        return {
            "symbol": symbol,
            "bid_price": "130.99",
            "ask_price": "131.01",
        }


def test_short_experiment_completes_and_builds_report(tmp_path):
    paths = ExperimentPaths.under(tmp_path / "run")
    paper = PaperBroker(
        state_path=paths.account,
        ledger_path=paths.ledger,
        initial_cash=Decimal("10000"),
    )
    rules = SpotMarketRules(
        exchange="binance",
        symbol="BTCUSDT",
        enabled=True,
        tick_size=Decimal("0.01"),
        quantity_step=Decimal("0.000001"),
        min_quantity=Decimal("0.000001"),
        min_notional=Decimal("5"),
    )
    engine = PaperTradingEngine(
        exchange="binance",
        broker=paper,
        rules_loader=lambda _exchange, _symbol: rules,
        price_loader=lambda _exchange, _symbol: Decimal("131"),
    )
    now = [datetime(2026, 7, 30, tzinfo=timezone.utc)]

    def sleeper(seconds):
        now[0] += timedelta(seconds=seconds)

    experiment = BinancePaperExperiment(
        ExperimentConfig(
            duration_seconds=2,
            poll_seconds=1,
            symbols=("BTCUSDT",),
            interval="5m",
            paths=paths,
        ),
        client=FakeClient(),
        engine=engine,
        clock=lambda: now[0],
        sleeper=sleeper,
    )
    state = experiment.run()
    report = build_report(paths)

    assert state["status"] == "completed"
    assert state["successful_requests"] == 3
    assert "Binance 纸面试运行报告" in report
    assert "不是 24 小时结果" in report
    assert "请求成功率：100.000000%" in report
    assert "利润因子：" in report
    assert "估算最大回撤：" in report
    assert "未平仓：0" in report
