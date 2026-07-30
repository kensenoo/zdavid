from __future__ import annotations

import json
import os
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable


MAX_BODY_BYTES = 64 * 1024


@dataclass(frozen=True)
class TradingViewSignal:
    action: str
    symbol: str
    price: str | None
    timeframe: str | None
    alert_id: str | None
    stop_price: str | None = None


def parse_signal(payload: dict[str, Any], expected_secret: str) -> TradingViewSignal:
    """Validate one TradingView JSON webhook without retaining its shared secret."""
    if not expected_secret:
        raise ValueError("TRADINGVIEW_WEBHOOK_SECRET must be set")
    if payload.get("secret") != expected_secret:
        raise PermissionError("invalid webhook secret")

    action = str(payload.get("action", "")).lower()
    symbol = str(payload.get("symbol", "")).upper()
    if action not in {"buy", "sell", "close"}:
        raise ValueError("action must be buy, sell, or close")
    if not symbol or len(symbol) > 30 or not symbol.replace("-", "").isalnum():
        raise ValueError("symbol is invalid")

    return TradingViewSignal(
        action=action,
        symbol=symbol,
        price=str(payload["price"]) if payload.get("price") is not None else None,
        stop_price=(
            str(payload["stop_price"])
            if payload.get("stop_price") is not None
            else None
        ),
        timeframe=str(payload["timeframe"]) if payload.get("timeframe") else None,
        alert_id=str(payload["id"]) if payload.get("id") else None,
    )


def make_handler(
    webhook_secret: str, on_signal: Callable[[TradingViewSignal], None] | None = None
) -> type[BaseHTTPRequestHandler]:
    class TradingViewWebhookHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 - method name is defined by BaseHTTPRequestHandler
            if self.path != "/tradingview":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY_BYTES:
                    raise ValueError("invalid request size")
                raw = self.rfile.read(length)
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object")
                signal = parse_signal(payload, webhook_secret)
            except PermissionError:
                self.send_error(HTTPStatus.UNAUTHORIZED, "invalid webhook secret")
                return
            except (ValueError, json.JSONDecodeError):
                self.send_error(HTTPStatus.BAD_REQUEST, "invalid webhook payload")
                return

            # Deliberately dry-run only. Never add an order call here without an
            # explicit human confirmation flow and independently enforced limits.
            print({
                "tradingview_signal": "validated",
                "mode": "paper",
                "action": signal.action,
                "symbol": signal.symbol,
                "price": signal.price,
                "stop_price": signal.stop_price,
                "timeframe": signal.timeframe,
                "alert_id": signal.alert_id,
            }, flush=True)
            if on_signal is not None:
                try:
                    on_signal(signal)
                except Exception as error:
                    print(f"TradingView paper signal rejected: {error}", flush=True)
                    self.send_error(
                        HTTPStatus.UNPROCESSABLE_ENTITY,
                        "paper signal rejected",
                    )
                    return
            body = b'{"status":"accepted","mode":"paper"}'
            self.send_response(HTTPStatus.ACCEPTED)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            # Do not log request bodies, which may contain the shared secret.
            print("TradingView webhook:", format % args, flush=True)

    return TradingViewWebhookHandler


def run_webhook_server(on_signal: Callable[[TradingViewSignal], None] | None = None) -> None:
    secret = os.getenv("TRADINGVIEW_WEBHOOK_SECRET", "")
    host = os.getenv("TRADINGVIEW_WEBHOOK_HOST", "127.0.0.1")
    port = int(os.getenv("TRADINGVIEW_WEBHOOK_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), make_handler(secret, on_signal))
    print(f"TradingView webhook listening on http://{host}:{port}/tradingview (paper mode)")
    server.serve_forever()
