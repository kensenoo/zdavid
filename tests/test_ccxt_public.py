import pytest

from bot import ccxt_public


class FakeExchange:
    def __init__(self, config):
        self.config = config
        self.request = None

    def fetch_ohlcv(self, symbol, timeframe, limit):
        self.request = (symbol, timeframe, limit)
        return [[1_700_000_000_000, 10, 12, 9, 11, 123.4]]


def test_fetches_public_ohlcv_without_credentials(monkeypatch):
    monkeypatch.setitem(ccxt_public.PUBLIC_EXCHANGE_CLASSES, "okx", FakeExchange)
    client = ccxt_public.CcxtPublicDataClient("okx")

    candles = client.fetch_ohlcv("BTCUSDT", "1h", 2)

    assert client._exchange.config == {"enableRateLimit": True}
    assert client._exchange.request == ("BTC/USDT", "1h", 2)
    assert candles == [
        {
            "timestamp": "2023-11-14T22:13:20+00:00",
            "open": "10",
            "high": "12",
            "low": "9",
            "close": "11",
            "volume": "123.4",
        }
    ]


@pytest.mark.parametrize("symbol", ("BTC/USDT", "btc-usdt"))
def test_normalizes_spot_symbols(symbol):
    assert ccxt_public.normalize_spot_symbol(symbol) == "BTC/USDT"


def test_rejects_unsupported_exchange_and_inputs():
    with pytest.raises(ValueError, match="unsupported exchange"):
        ccxt_public.CcxtPublicDataClient("bybit")

    with pytest.raises(ValueError, match="supported spot pair"):
        ccxt_public.normalize_spot_symbol("BTCXYZ")

    client = object.__new__(ccxt_public.CcxtPublicDataClient)
    with pytest.raises(ValueError, match="unsupported timeframe"):
        client.fetch_ohlcv("BTCUSDT", "2h", 2)
    with pytest.raises(ValueError, match="between 2 and 1000"):
        client.fetch_ohlcv("BTCUSDT", "1h", 1)


def test_translates_exchange_network_errors(monkeypatch):
    class FailingExchange:
        def __init__(self, _config):
            pass

        def fetch_ohlcv(self, _symbol, timeframe, limit):
            raise ccxt_public.ccxt.RequestTimeout("timed out")

    monkeypatch.setitem(ccxt_public.PUBLIC_EXCHANGE_CLASSES, "okx", FailingExchange)
    with pytest.raises(ccxt_public.PublicMarketDataError, match="retry later"):
        ccxt_public.CcxtPublicDataClient("okx").fetch_ohlcv("BTCUSDT", "1h", 2)
