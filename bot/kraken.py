from __future__ import annotations

import requests


class KrakenPublicClient:
    """Public Kraken spot ticker data. No credentials or order methods."""

    base_url = "https://api.kraken.com"

    def ticker(self, symbol: str) -> dict[str, str]:
        normalized = symbol.upper().replace("-", "").replace("/", "")
        response = requests.get(
            f"{self.base_url}/0/public/Ticker",
            params={"pair": normalized},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("error"):
            raise RuntimeError(f"Kraken market data error: {payload['error']}")
        result = payload.get("result", {})
        if not result:
            raise RuntimeError("Kraken market data returned no ticker")
        pair_name, row = next(iter(result.items()))
        if not row.get("c"):
            raise RuntimeError("Kraken ticker has no last trade price")
        return {"symbol": pair_name, "price": row["c"][0]}
