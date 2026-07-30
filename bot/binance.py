from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass
from typing import Iterator
from urllib.parse import urlencode

import requests
import websocket


class BinancePublicClient:
    """Public Binance Spot market data with no credentials or trading path."""

    base_url = "https://data-api.binance.vision"

    def ticker(self, symbol: str) -> dict[str, str]:
        normalized = symbol.upper()
        response = requests.get(
            f"{self.base_url}/api/v3/ticker/price",
            params={"symbol": normalized},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if "price" not in payload:
            raise RuntimeError(f"Binance market data error: {payload}")
        return {"symbol": payload["symbol"], "price": payload["price"]}

    def exchange_info(self, symbol: str) -> dict:
        """Return current public spot filters for one symbol."""
        normalized = symbol.upper()
        response = requests.get(
            f"{self.base_url}/api/v3/exchangeInfo",
            params={"symbol": normalized},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get("symbols"):
            raise RuntimeError(f"Binance exchange-info error: {payload}")
        return payload


@dataclass(frozen=True)
class BinanceCredentials:
    """Read-only credentials loaded from the local environment."""

    api_key: str
    api_secret: str

    @classmethod
    def from_env(cls) -> "BinanceCredentials":
        api_key = os.getenv("BINANCE_API_KEY", "")
        api_secret = os.getenv("BINANCE_API_SECRET", "")
        if not api_key or not api_secret:
            raise RuntimeError(
                "BINANCE_API_KEY and BINANCE_API_SECRET must be set in .env"
            )
        return cls(api_key=api_key, api_secret=api_secret)


class BinanceReadOnlyClient:
    """Signed Binance Spot account reads.

    This class intentionally has no order, transfer, withdrawal, or cancellation
    methods.
    """

    base_url = "https://api.binance.com"

    def __init__(self, credentials: BinanceCredentials) -> None:
        self.credentials = credentials

    def _signature(self, query_string: str) -> str:
        return hmac.new(
            self.credentials.api_secret.encode(),
            query_string.encode(),
            hashlib.sha256,
        ).hexdigest()

    def account_info(self) -> dict:
        params = {
            "omitZeroBalances": "true",
            "recvWindow": "5000",
            "timestamp": str(int(time.time() * 1000)),
        }
        query_string = urlencode(sorted(params.items()))
        signed_query = f"{query_string}&signature={self._signature(query_string)}"
        response = requests.get(
            f"{self.base_url}/api/v3/account?{signed_query}",
            headers={"X-MBX-APIKEY": self.credentials.api_key},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if "balances" not in payload:
            raise RuntimeError(f"Binance account error: {payload}")
        return payload


class BinanceTickerWebSocket:
    """Public ticker streams through Binance's market-data-only endpoint."""

    base_url = "wss://data-stream.binance.vision"

    def stream(self, symbols: list[str]) -> Iterator[dict]:
        streams = "/".join(f"{symbol.lower()}@ticker" for symbol in symbols)
        connection = websocket.create_connection(
            f"{self.base_url}/stream?streams={streams}",
            timeout=30,
        )
        try:
            while True:
                yield json.loads(connection.recv())
        finally:
            connection.close()
