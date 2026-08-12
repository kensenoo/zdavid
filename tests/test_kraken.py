from bot.kraken import KrakenPublicClient


def test_kraken_ticker(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "error": [],
                "result": {"XBTUSDT": {"c": ["123.45", "0.001"]}},
            }

    monkeypatch.setattr(
        "bot.kraken.requests.get",
        lambda _url, params, timeout: Response(),
    )
    assert KrakenPublicClient().ticker("BTCUSDT") == {
        "symbol": "XBTUSDT",
        "price": "123.45",
    }
