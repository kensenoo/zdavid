from __future__ import annotations

import os
from dotenv import load_dotenv

from bot.binance import (
    BinanceCredentials,
    BinancePublicClient,
    BinanceReadOnlyClient,
    BinanceTickerWebSocket,
)
from bot.bitget import (
    BitgetCredentials,
    BitgetPrivateClient,
    BitgetPrivateWebSocket,
    BitgetPublicClient,
    BitgetTickerWebSocket,
)
from bot.risk import RiskLimits
from bot.kraken import KrakenPublicClient
from bot.okx import OkxPublicClient
from bot.paper_engine import build_paper_engine_from_env
from bot.telegram import TelegramNotifier
from bot.tradingview import run_webhook_server


def parse_exchange_list(value: str) -> list[str]:
    """Normalize exchange names while preserving configured priority."""
    result: list[str] = []
    seen: set[str] = set()
    for item in value.split(","):
        exchange = item.strip().lower()
        if exchange and exchange not in seen:
            result.append(exchange)
            seen.add(exchange)
    return result


def main() -> None:
    load_dotenv()
    if os.getenv("PAPER_MODE", "true").lower() != "true":
        raise RuntimeError("Live trading is intentionally disabled in this prototype.")

    limits = RiskLimits(
        max_total_risk_pct=float(os.getenv("MAX_TOTAL_RISK_PCT", "0.10")),
        max_symbol_risk_pct=float(os.getenv("MAX_SYMBOL_RISK_PCT", "0.05")),
        taker_fee_bps=float(os.getenv("TAKER_FEE_BPS", "10")),
    )
    symbols = [symbol.strip() for symbol in os.getenv("SYMBOLS", "BTCUSDT,ETHUSDT").split(",")]
    exchanges = parse_exchange_list(
        os.getenv("EXCHANGES", "okx,binance,bitget,kraken")
    )
    primary_exchanges = set(
        parse_exchange_list(os.getenv("PRIMARY_EXCHANGES", "okx,binance"))
    )
    allowed, reason = limits.allow_grid(0.006, 0.05, 0.10)

    providers = {
        "bitget": (BitgetPublicClient(), "lastPr"),
        "binance": (BinancePublicClient(), "price"),
        "okx": (OkxPublicClient(), "price"),
        "kraken": (KrakenPublicClient(), "price"),
    }
    for exchange in exchanges:
        role = "primary" if exchange in primary_exchanges else "reference"
        if exchange not in providers:
            print({
                "exchange": exchange,
                "role": role,
                "status": "unsupported",
            })
            continue
        provider, price_field = providers[exchange]
        for symbol in symbols:
            try:
                ticker = provider.ticker(symbol)
                print({
                    "exchange": exchange,
                    "role": role,
                    "symbol": ticker.get("symbol", symbol),
                    "last": ticker[price_field],
                    "paper_allowed": allowed,
                    "reason": reason,
                })
            except Exception as error:
                print({
                    "exchange": exchange,
                    "role": role,
                    "symbol": symbol,
                    "status": "unavailable",
                    "error": str(error),
                })

    if os.getenv("TEST_PRIVATE_API", "false").lower() == "true":
        info = BitgetPrivateClient(BitgetCredentials.from_env()).account_info()
        print({"private_api": "connected", "permission_type": info.get("permType"), "permissions": info.get("permissions")})

    if os.getenv("BINANCE_TEST_PRIVATE_API", "false").lower() == "true":
        info = BinanceReadOnlyClient(BinanceCredentials.from_env()).account_info()
        print({
            "exchange": "binance",
            "private_api": "connected",
            "can_trade": info.get("canTrade"),
            "can_withdraw": info.get("canWithdraw"),
            "balances": info.get("balances", []),
        })

    if os.getenv("STREAM_TICKERS", "false").lower() == "true":
        for event in BitgetTickerWebSocket().stream(symbols):
            if event.get("action") in ("snapshot", "update"):
                print(event)

    if os.getenv("STREAM_ACCOUNT", "false").lower() == "true":
        for event in BitgetPrivateWebSocket(BitgetCredentials.from_env()).stream_account():
            print(event)

    if os.getenv("BINANCE_STREAM_TICKERS", "false").lower() == "true":
        for event in BinanceTickerWebSocket().stream(symbols):
            print(event)

    if os.getenv("RUN_TRADINGVIEW_WEBHOOK", "false").lower() == "true":
        notifier = None
        if os.getenv("TELEGRAM_ENABLED", "false").lower() == "true":
            notifier = TelegramNotifier.from_env()
        paper_engine = None
        if os.getenv("PAPER_EXECUTION_ENABLED", "false").lower() == "true":
            paper_engine = build_paper_engine_from_env()

        def handle_signal(signal):
            if paper_engine is not None:
                fill = paper_engine.process_signal(signal)
                print(fill.to_dict(), flush=True)
                if notifier is not None:
                    try:
                        notifier.notify_paper_fill(fill)
                    except Exception as error:
                        print(f"Telegram paper-fill notification failed: {error}", flush=True)
            elif notifier is not None:
                try:
                    notifier.notify_signal(signal)
                except Exception as error:
                    print(f"Telegram signal notification failed: {error}", flush=True)

        callback = handle_signal if paper_engine is not None or notifier is not None else None
        run_webhook_server(callback)


if __name__ == "__main__":
    main()
