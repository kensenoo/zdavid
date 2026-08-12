from bot.main import parse_exchange_list


def test_exchange_priority_preserves_order_and_removes_duplicates():
    assert parse_exchange_list(" OKX,binance,okx,bitget ") == [
        "okx",
        "binance",
        "bitget",
    ]
