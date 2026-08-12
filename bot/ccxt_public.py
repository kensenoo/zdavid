from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import ccxt


PUBLIC_EXCHANGE_CLASSES = {
    "binance": ccxt.binance,
    "okx": ccxt.okx,
    "bitget": ccxt.bitget,
    "kraken": ccxt.kraken,
}
SUPPORTED_TIMEFRAMES = {"1m", "5m", "15m", "1h", "4h", "1d"}


class PublicMarketDataError(RuntimeError):
    """A public exchange request could not be completed safely."""


def normalize_spot_symbol(symbol: str) -> str:
    symbol = symbol.upper().replace("/", "").replace("-", "")
    for quote in ("USDT", "USDC", "USD", "BTC", "ETH", "EUR"):
        if symbol.endswith(quote) and len(symbol) > len(quote):
            return f"{symbol[:-len(quote)]}/{quote}"
    raise ValueError("symbol must be a supported spot pair, such as BTCUSDT")


class CcxtPublicDataClient:
    """Fetch public spot OHLCV only; this class accepts no account credentials."""

    def __init__(self, exchange_id: str) -> None:
        try:
            exchange_class = PUBLIC_EXCHANGE_CLASSES[exchange_id.lower()]
        except KeyError as error:
            supported = ", ".join(sorted(PUBLIC_EXCHANGE_CLASSES))
            raise ValueError(f"unsupported exchange: {exchange_id}; use one of {supported}") from error
        self.exchange_id = exchange_id.lower()
        self._exchange = exchange_class({"enableRateLimit": True})

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 200) -> list[dict[str, Any]]:
        if timeframe not in SUPPORTED_TIMEFRAMES:
            supported = ", ".join(sorted(SUPPORTED_TIMEFRAMES))
            raise ValueError(f"unsupported timeframe: {timeframe}; use one of {supported}")
        if not 2 <= limit <= 1_000:
            raise ValueError("limit must be between 2 and 1000")

        try:
            rows = self._exchange.fetch_ohlcv(
                normalize_spot_symbol(symbol), timeframe=timeframe, limit=limit
            )
        except ccxt.BaseError as error:
            raise PublicMarketDataError(
                f"{self.exchange_id} public OHLCV request failed; retry later or choose another venue"
            ) from error
        return [
            {
                "timestamp": datetime.fromtimestamp(row[0] / 1000, timezone.utc).isoformat(),
                "open": str(row[1]),
                "high": str(row[2]),
                "low": str(row[3]),
                "close": str(row[4]),
                "volume": str(row[5]),
            }
            for row in rows
        ]
