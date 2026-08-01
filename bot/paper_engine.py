from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Callable

from bot.binance import BinancePublicClient
from bot.market_rules import SpotMarketRules, as_decimal, fetch_spot_market_rules
from bot.okx import OkxPublicClient
from bot.paper import PaperBroker, PaperFill
from bot.tradingview import TradingViewSignal


RulesLoader = Callable[[str, str], SpotMarketRules]
PriceLoader = Callable[[str, str], Decimal]


def fetch_public_price(exchange: str, symbol: str) -> Decimal:
    venue = exchange.lower()
    if venue == "binance":
        payload = BinancePublicClient().ticker(symbol)
    elif venue == "okx":
        payload = OkxPublicClient().ticker(symbol)
    else:
        raise ValueError("paper execution exchange must be okx or binance")
    return as_decimal(payload["price"], field="public ticker price")


@dataclass(frozen=True)
class PaperEngineConfig:
    exchange: str
    state_path: Path
    ledger_path: Path
    initial_cash: Decimal
    fee_bps: Decimal
    slippage_bps: Decimal
    max_total_exposure_pct: Decimal

    @classmethod
    def from_env(cls) -> "PaperEngineConfig":
        if os.getenv("PAPER_MODE", "true").lower() != "true":
            raise RuntimeError("paper execution requires PAPER_MODE=true")
        if os.getenv("LIVE_TRADING", "false").lower() != "false":
            raise RuntimeError("paper execution requires LIVE_TRADING=false")
        exchange = os.getenv("PAPER_EXECUTION_EXCHANGE", "okx").lower()
        if exchange not in {"okx", "binance"}:
            raise ValueError("PAPER_EXECUTION_EXCHANGE must be okx or binance")
        return cls(
            exchange=exchange,
            state_path=Path(
                os.getenv("PAPER_STATE_PATH", ".paper/account-state.json")
            ),
            ledger_path=Path(
                os.getenv("PAPER_LEDGER_PATH", ".paper/trade-ledger.jsonl")
            ),
            initial_cash=as_decimal(
                os.getenv("PAPER_INITIAL_CASH_USDT", "10000"),
                field="PAPER_INITIAL_CASH_USDT",
            ),
            fee_bps=as_decimal(
                os.getenv("TAKER_FEE_BPS", "10"), field="TAKER_FEE_BPS"
            ),
            slippage_bps=as_decimal(
                os.getenv("PAPER_SLIPPAGE_BPS", "5"),
                field="PAPER_SLIPPAGE_BPS",
            ),
            max_total_exposure_pct=as_decimal(
                os.getenv("PAPER_MAX_TOTAL_EXPOSURE_PCT", "0.30"),
                field="PAPER_MAX_TOTAL_EXPOSURE_PCT",
            ),
        )


class PaperTradingEngine:
    """Translate user-owned signals into risk-gated simulated spot fills."""

    def __init__(
        self,
        *,
        exchange: str,
        broker: PaperBroker,
        rules_loader: RulesLoader = fetch_spot_market_rules,
        price_loader: PriceLoader = fetch_public_price,
    ) -> None:
        self.exchange = exchange
        self.broker = broker
        self.rules_loader = rules_loader
        self.price_loader = price_loader

    def process_signal(self, signal: TradingViewSignal) -> PaperFill:
        if not signal.alert_id:
            raise ValueError("paper execution requires a unique signal id")
        symbol = signal.symbol.upper().replace("-", "")
        price = (
            as_decimal(signal.price, field="signal price")
            if signal.price is not None
            else self.price_loader(self.exchange, symbol)
        )
        rules = self.rules_loader(self.exchange, symbol)

        if signal.action == "buy":
            if signal.stop_price is None:
                raise ValueError("paper buy signal requires stop_price")
            return self.broker.buy(
                exchange=self.exchange,
                symbol=symbol,
                market_price=price,
                stop_price=as_decimal(signal.stop_price, field="stop_price"),
                rules=rules,
                alert_id=signal.alert_id,
            )

        position = self.broker.positions.get(symbol)
        reason = (
            "stop_loss"
            if position is not None and price <= position.stop_price
            else "signal_exit"
        )
        return self.broker.sell(
            exchange=self.exchange,
            symbol=symbol,
            market_price=price,
            rules=rules,
            alert_id=signal.alert_id,
            reason=reason,
        )

    def check_stops(self) -> list[PaperFill]:
        """Check every open paper position once against a fresh public price."""
        fills: list[PaperFill] = []
        for symbol, position in list(self.broker.positions.items()):
            price = self.price_loader(self.exchange, symbol)
            self.broker.last_prices[symbol] = price
            if price > position.stop_price:
                continue
            rules = self.rules_loader(self.exchange, symbol)
            fills.append(self.broker.sell(
                exchange=self.exchange,
                symbol=symbol,
                market_price=price,
                rules=rules,
                alert_id=f"stop-{symbol}-{uuid.uuid4().hex}",
                reason="stop_loss",
            ))
        return fills


def build_paper_engine_from_env() -> PaperTradingEngine:
    config = PaperEngineConfig.from_env()
    broker = PaperBroker(
        state_path=config.state_path,
        ledger_path=config.ledger_path,
        initial_cash=config.initial_cash,
        fee_bps=config.fee_bps,
        slippage_bps=config.slippage_bps,
        max_total_exposure_pct=config.max_total_exposure_pct,
    )
    return PaperTradingEngine(
        exchange=config.exchange,
        broker=broker,
    )
