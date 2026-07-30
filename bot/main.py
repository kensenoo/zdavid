from __future__ import annotations

import os
from dotenv import load_dotenv

from bot.bitget import (
    BitgetCredentials,
    BitgetPrivateClient,
    BitgetPrivateWebSocket,
    BitgetPublicClient,
    BitgetTickerWebSocket,
)
from bot.risk import RiskLimits
from bot.telegram import TelegramNotifier
from bot.tradingview import run_webhook_server


def main() -> None:
    load_dotenv()
    if os.getenv("PAPER_MODE", "true").lower() != "true":
        raise RuntimeError("Live trading is intentionally disabled in this prototype.")

    limits = RiskLimits(
        max_total_risk_pct=float(os.getenv("MAX_TOTAL_RISK_PCT", "0.10")),
        max_symbol_risk_pct=float(os.getenv("MAX_SYMBOL_RISK_PCT", "0.05")),
        taker_fee_bps=float(os.getenv("TAKER_FEE_BPS", "10")),
    )
    client = BitgetPublicClient()
    symbols = [symbol.strip() for symbol in os.getenv("SYMBOLS", "BTCUSDT,ETHUSDT").split(",")]
    for symbol in symbols:
        ticker = client.ticker(symbol)
        allowed, reason = limits.allow_grid(0.006, 0.05, 0.10)
        print({"symbol": symbol, "last": ticker["lastPr"], "paper_allowed": allowed, "reason": reason})

    if os.getenv("TEST_PRIVATE_API", "false").lower() == "true":
        info = BitgetPrivateClient(BitgetCredentials.from_env()).account_info()
        print({"private_api": "connected", "permission_type": info.get("permType"), "permissions": info.get("permissions")})

    if os.getenv("STREAM_TICKERS", "false").lower() == "true":
        for event in BitgetTickerWebSocket().stream(symbols):
            if event.get("action") in ("snapshot", "update"):
                print(event)

    if os.getenv("STREAM_ACCOUNT", "false").lower() == "true":
        for event in BitgetPrivateWebSocket(BitgetCredentials.from_env()).stream_account():
            print(event)

    if os.getenv("RUN_TRADINGVIEW_WEBHOOK", "false").lower() == "true":
        notifier = None
        if os.getenv("TELEGRAM_ENABLED", "false").lower() == "true":
            notifier = TelegramNotifier.from_env()
        run_webhook_server(notifier.notify_signal if notifier else None)


if __name__ == "__main__":
    main()
