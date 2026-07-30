from __future__ import annotations

import requests


def to_okx_spot_symbol(symbol: str) -> str:
    normalized = symbol.upper().replace("-", "")
    if not normalized.endswith("USDT") or len(normalized) <= 4:
        raise ValueError("OKX adapter currently supports USDT spot symbols")
    return f"{normalized[:-4]}-USDT"


class OkxPublicClient:
    """Public OKX spot ticker data. No credentials or order methods."""

    base_url = "https://www.okx.com"

    def ticker(self, symbol: str) -> dict[str, str]:
        instrument = to_okx_spot_symbol(symbol)
        response = requests.get(
            f"{self.base_url}/api/v5/market/ticker",
            params={"instId": instrument},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("data", [])
        if payload.get("code") != "0" or not rows or "last" not in rows[0]:
            raise RuntimeError(f"OKX market data error: {payload.get('msg', payload)}")
        return {"symbol": instrument, "price": rows[0]["last"]}

    def instrument_info(self, symbol: str) -> dict:
        """Return current public spot size and price increments."""
        instrument = to_okx_spot_symbol(symbol)
        response = requests.get(
            f"{self.base_url}/api/v5/public/instruments",
            params={"instType": "SPOT", "instId": instrument},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "0" or not payload.get("data"):
            raise RuntimeError(
                f"OKX instrument-info error: {payload.get('msg', payload)}"
            )
        return payload
