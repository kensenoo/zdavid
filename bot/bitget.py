from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Iterator

import requests
import websocket


class BitgetPublicClient:
    """Public-only client. It contains no credential or order-placement path."""

    base_url = "https://api.bitget.com"

    def tickers(self) -> list[dict]:
        response = requests.get(
            f"{self.base_url}/api/v2/spot/market/tickers", timeout=10
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "00000":
            raise RuntimeError(f"Bitget error: {payload}")
        return payload["data"]

    def ticker(self, symbol: str) -> dict:
        found = next((row for row in self.tickers() if row["symbol"] == symbol), None)
        if found is None:
            raise ValueError(f"unsupported or unavailable symbol: {symbol}")
        return found


@dataclass(frozen=True)
class BitgetCredentials:
    """Credentials loaded locally; never log or commit these values."""

    api_key: str
    api_secret: str
    passphrase: str

    @classmethod
    def from_env(cls) -> "BitgetCredentials":
        values = {
            "api_key": os.getenv("BITGET_API_KEY", ""),
            "api_secret": os.getenv("BITGET_API_SECRET", ""),
            "passphrase": os.getenv("BITGET_API_PASSPHRASE", ""),
        }
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise RuntimeError(
                "Missing Bitget credentials in .env: " + ", ".join(missing)
            )
        return cls(**values)


@dataclass(frozen=True)
class SpotOrder:
    """A validated Bitget UTA spot order request.

    For market buys ``qty`` is denominated in the quote currency (for example,
    USDT). For limit orders and market sells it is denominated in the base coin.
    """

    symbol: str
    side: str
    order_type: str
    qty: str
    price: str | None = None
    client_oid: str | None = None

    def payload(self) -> dict[str, str]:
        symbol = self.symbol.upper()
        side = self.side.lower()
        order_type = self.order_type.lower()
        if not symbol.isalnum() or len(symbol) > 30:
            raise ValueError("invalid spot symbol")
        if side not in {"buy", "sell"}:
            raise ValueError("side must be buy or sell")
        if order_type not in {"limit", "market"}:
            raise ValueError("order_type must be limit or market")
        if not self.qty or float(self.qty) <= 0:
            raise ValueError("qty must be positive")
        if order_type == "limit" and (not self.price or float(self.price) <= 0):
            raise ValueError("a positive price is required for a limit order")

        result = {
            "category": "SPOT",
            "symbol": symbol,
            "side": side,
            "orderType": order_type,
            "qty": self.qty,
            "clientOid": self.client_oid or f"bot-{uuid.uuid4().hex[:24]}",
        }
        if order_type == "limit":
            result.update({"price": self.price or "", "timeInForce": "gtc"})
        return result


class BitgetPrivateClient:
    """Signed, read-only REST calls for a Bitget unified account.

    This class intentionally has no order, transfer, withdrawal, or cancellation
    method. It is safe to use for connectivity and permission checks only.
    """

    base_url = "https://api.bitget.com"

    def __init__(self, credentials: BitgetCredentials) -> None:
        self.credentials = credentials

    def _signature(self, timestamp: str, method: str, path: str, body: str = "") -> str:
        prehash = f"{timestamp}{method.upper()}{path}{body}"
        digest = hmac.new(
            self.credentials.api_secret.encode(), prehash.encode(), hashlib.sha256
        ).digest()
        return base64.b64encode(digest).decode()

    def _get(self, path: str) -> dict:
        timestamp = str(int(time.time() * 1000))
        headers = {
            "ACCESS-KEY": self.credentials.api_key,
            "ACCESS-SIGN": self._signature(timestamp, "GET", path),
            "ACCESS-TIMESTAMP": timestamp,
            "ACCESS-PASSPHRASE": self.credentials.passphrase,
            "Content-Type": "application/json",
            "locale": "en-US",
        }
        response = requests.get(f"{self.base_url}{path}", headers=headers, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "00000":
            raise RuntimeError(f"Bitget error: {payload.get('code')} {payload.get('msg')}")
        return payload["data"]

    def _post(self, path: str, payload: dict[str, str]) -> dict:
        body = json.dumps(payload, separators=(",", ":"))
        timestamp = str(int(time.time() * 1000))
        headers = {
            "ACCESS-KEY": self.credentials.api_key,
            "ACCESS-SIGN": self._signature(timestamp, "POST", path, body),
            "ACCESS-TIMESTAMP": timestamp,
            "ACCESS-PASSPHRASE": self.credentials.passphrase,
            "Content-Type": "application/json",
            "locale": "en-US",
        }
        response = requests.post(
            f"{self.base_url}{path}", headers=headers, data=body, timeout=10
        )
        response.raise_for_status()
        result = response.json()
        if result.get("code") != "00000":
            raise RuntimeError(f"Bitget error: {result.get('code')} {result.get('msg')}")
        return result["data"]

    def account_info(self) -> dict:
        """Return API-key metadata, including its configured permissions."""
        return self._get("/api/v3/account/info")

    def account_assets(self) -> dict:
        """Return non-zero unified-account assets."""
        return self._get("/api/v3/account/assets")

    def place_spot_order(self, order: SpotOrder, *, confirmed: bool = False) -> dict:
        """Submit one spot order only after an explicit action-time confirmation."""
        if not confirmed:
            raise PermissionError("live order requires explicit confirmation")
        return self._post("/api/v3/trade/place-order", order.payload())


class BitgetTickerWebSocket:
    """Public real-time ticker feed. No credentials are sent to this endpoint."""

    url = "wss://ws.bitget.com/v3/ws/public"

    def stream(self, symbols: list[str]) -> Iterator[dict]:
        subscription = {
            "op": "subscribe",
            "args": [
                {"instType": "spot", "topic": "ticker", "symbol": symbol}
                for symbol in symbols
            ],
        }
        connection = websocket.create_connection(self.url, timeout=30)
        try:
            connection.send(json.dumps(subscription))
            while True:
                message = connection.recv()
                if message == "ping":
                    connection.send("pong")
                    continue
                yield json.loads(message)
        finally:
            connection.close()


class BitgetPrivateWebSocket:
    """Private account updates; read-only subscription, never trading actions."""

    url = "wss://ws.bitget.com/v3/ws/private"

    def __init__(self, credentials: BitgetCredentials) -> None:
        self.credentials = credentials

    def _login_payload(self) -> dict:
        timestamp = str(int(time.time() * 1000))
        prehash = f"{timestamp}GET/user/verify"
        signature = base64.b64encode(
            hmac.new(
                self.credentials.api_secret.encode(), prehash.encode(), hashlib.sha256
            ).digest()
        ).decode()
        return {
            "op": "login",
            "args": [{
                "apiKey": self.credentials.api_key,
                "passphrase": self.credentials.passphrase,
                "timestamp": timestamp,
                "sign": signature,
            }],
        }

    def stream_account(self) -> Iterator[dict]:
        connection = websocket.create_connection(self.url, timeout=30)
        try:
            connection.send(json.dumps(self._login_payload()))
            login = json.loads(connection.recv())
            if login.get("event") != "login" or login.get("code") not in ("0", "00000"):
                raise RuntimeError(f"Bitget WebSocket login failed: {login.get('msg', login)}")
            connection.send(json.dumps({
                "op": "subscribe",
                "args": [{"instType": "UTA", "topic": "account"}],
            }))
            while True:
                message = connection.recv()
                if message == "ping":
                    connection.send("pong")
                    continue
                yield json.loads(message)
        finally:
            connection.close()
