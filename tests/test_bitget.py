import base64
import hashlib
import hmac

import pytest

from bot.bitget import BitgetCredentials, BitgetPrivateClient, SpotOrder


def test_rest_signature_matches_hmac_sha256_base64():
    credentials = BitgetCredentials("key", "secret", "passphrase")
    client = BitgetPrivateClient(credentials)
    timestamp = "1700000000000"
    path = "/api/v3/account/info"
    expected = base64.b64encode(
        hmac.new(b"secret", f"{timestamp}GET{path}".encode(), hashlib.sha256).digest()
    ).decode()
    assert client._signature(timestamp, "GET", path) == expected


def test_private_client_has_no_trading_methods():
    client = BitgetPrivateClient(BitgetCredentials("key", "secret", "passphrase"))
    assert not hasattr(client, "withdraw")


def test_limit_order_payload_is_complete():
    payload = SpotOrder("btcusdt", "buy", "limit", "0.001", "60000", "test-1").payload()
    assert payload == {
        "category": "SPOT",
        "symbol": "BTCUSDT",
        "side": "buy",
        "orderType": "limit",
        "qty": "0.001",
        "price": "60000",
        "timeInForce": "gtc",
        "clientOid": "test-1",
    }


def test_live_order_requires_confirmation():
    client = BitgetPrivateClient(BitgetCredentials("key", "secret", "passphrase"))
    with pytest.raises(PermissionError):
        client.place_spot_order(SpotOrder("BTCUSDT", "buy", "market", "10"))
