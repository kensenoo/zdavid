from bot.okx import OkxPublicClient, to_okx_spot_symbol


def test_okx_symbol_conversion():
    assert to_okx_spot_symbol("btcusdt") == "BTC-USDT"


def test_okx_ticker(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"code": "0", "msg": "", "data": [{"last": "123.45"}]}

    monkeypatch.setattr(
        "bot.okx.requests.get",
        lambda _url, params, timeout: Response(),
    )
    assert OkxPublicClient().ticker("BTCUSDT") == {
        "symbol": "BTC-USDT",
        "price": "123.45",
    }
