import hashlib
import hmac

from bot.binance import (
    BinanceCredentials,
    BinancePublicClient,
    BinanceReadOnlyClient,
)


def test_signature_matches_hmac_sha256_hex():
    client = BinanceReadOnlyClient(BinanceCredentials("key", "secret"))
    query = "omitZeroBalances=true&recvWindow=5000&timestamp=1700000000000"
    expected = hmac.new(b"secret", query.encode(), hashlib.sha256).hexdigest()
    assert client._signature(query) == expected


def test_read_only_client_has_no_financial_actions():
    client = BinanceReadOnlyClient(BinanceCredentials("key", "secret"))
    for name in ("place_order", "cancel_order", "withdraw", "transfer"):
        assert not hasattr(client, name)


def test_public_ticker_normalizes_symbol(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"symbol": "BTCUSDT", "price": "123.45"}

    captured = {}

    def fake_get(url, params, timeout):
        captured.update({"url": url, "params": params, "timeout": timeout})
        return Response()

    monkeypatch.setattr("bot.binance.requests.get", fake_get)
    result = BinancePublicClient().ticker("btcusdt")
    assert result == {"symbol": "BTCUSDT", "price": "123.45"}
    assert captured["params"] == {"symbol": "BTCUSDT"}


def test_public_book_ticker_returns_best_bid_and_ask(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "symbol": "BTCUSDT",
                "bidPrice": "100.00",
                "askPrice": "100.01",
            }

    captured = {}

    def fake_get(url, params, timeout):
        captured.update({"url": url, "params": params, "timeout": timeout})
        return Response()

    monkeypatch.setattr("bot.binance.requests.get", fake_get)
    result = BinancePublicClient().book_ticker("btcusdt")
    assert result == {
        "symbol": "BTCUSDT",
        "bid_price": "100.00",
        "ask_price": "100.01",
    }
    assert captured["url"].endswith("/api/v3/ticker/bookTicker")


def test_public_klines_preserve_close_timestamp(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                [
                    1_700_000_000_000,
                    "100",
                    "110",
                    "90",
                    "105",
                    "12.5",
                    1_700_000_299_999,
                ]
            ]

    captured = {}

    def fake_get(url, params, timeout):
        captured.update({"url": url, "params": params, "timeout": timeout})
        return Response()

    monkeypatch.setattr("bot.binance.requests.get", fake_get)
    result = BinancePublicClient().klines("btcusdt", "5m", 30)
    assert result[0]["close"] == "105"
    assert result[0]["close_time_ms"] == 1_700_000_299_999
    assert captured["params"] == {
        "symbol": "BTCUSDT",
        "interval": "5m",
        "limit": 30,
    }
