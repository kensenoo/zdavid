from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any


def _as_list(value: Any) -> list[str]:
    """Normalize Gamma API list fields, which may arrive as JSON strings."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return [value]
    return [str(item) for item in value] if isinstance(value, list) else []


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True, slots=True)
class OutcomePrice:
    name: str
    price: float | None


@dataclass(frozen=True, slots=True)
class Market:
    id: str
    question: str
    slug: str | None
    active: bool
    closed: bool
    volume: float | None
    liquidity: float | None
    outcomes: tuple[OutcomePrice, ...]

    @classmethod
    def from_api(cls, payload: dict[str, Any]) -> "Market":
        names = _as_list(payload.get("outcomes"))
        prices = _as_list(payload.get("outcomePrices"))
        outcomes = tuple(
            OutcomePrice(name=name, price=_as_float(prices[index]) if index < len(prices) else None)
            for index, name in enumerate(names)
        )
        return cls(
            id=str(payload.get("id", "")),
            question=str(payload.get("question") or payload.get("title") or "Untitled market"),
            slug=payload.get("slug"),
            active=bool(payload.get("active", False)),
            closed=bool(payload.get("closed", False)),
            volume=_as_float(payload.get("volume") or payload.get("volumeNum")),
            liquidity=_as_float(payload.get("liquidity") or payload.get("liquidityNum")),
            outcomes=outcomes,
        )
