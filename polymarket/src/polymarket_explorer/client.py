from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import Market


class GammaApiError(RuntimeError):
    """Raised when the public Gamma API cannot supply a usable response."""


class GammaClient:
    """Small read-only client for Polymarket's public Gamma market API."""

    base_url = "https://gamma-api.polymarket.com"

    def __init__(self, *, timeout_seconds: float = 10.0) -> None:
        self.timeout_seconds = timeout_seconds

    def list_markets(self, *, limit: int = 10, active: bool = True, closed: bool = False) -> list[Market]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        query = urlencode({"limit": limit, "active": str(active).lower(), "closed": str(closed).lower()})
        payload = self._get_json(f"/markets?{query}")
        if not isinstance(payload, list):
            raise GammaApiError("Gamma API returned an unexpected markets payload")
        return [Market.from_api(item) for item in payload if isinstance(item, dict)]

    def _get_json(self, path: str) -> Any:
        request = Request(
            f"{self.base_url}{path}",
            headers={"Accept": "application/json", "User-Agent": "polymarket-quant-os/0.1"},
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise GammaApiError(f"Unable to read public Gamma API: {exc}") from exc
