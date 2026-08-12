from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from typing import Any

from bot.binance import BinancePublicClient
from bot.okx import OkxPublicClient


ZERO = Decimal("0")


def as_decimal(value: Any, *, field: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except Exception as error:
        raise ValueError(f"{field} is not a valid decimal") from error
    if not result.is_finite():
        raise ValueError(f"{field} must be finite")
    return result


def round_down(value: Decimal, increment: Decimal) -> Decimal:
    if increment <= ZERO:
        return value
    return (value / increment).to_integral_value(rounding=ROUND_DOWN) * increment


@dataclass(frozen=True)
class SpotMarketRules:
    exchange: str
    symbol: str
    enabled: bool
    tick_size: Decimal
    quantity_step: Decimal
    min_quantity: Decimal
    min_notional: Decimal = ZERO

    def round_quantity(self, quantity: Decimal) -> Decimal:
        return round_down(quantity, self.quantity_step)

    def validate_market_order(
        self, quantity: Decimal, reference_price: Decimal
    ) -> None:
        if not self.enabled:
            raise ValueError(f"{self.exchange} {self.symbol} is not open for spot trading")
        if quantity <= ZERO or reference_price <= ZERO:
            raise ValueError("quantity and reference price must be positive")
        if quantity < self.min_quantity:
            raise ValueError(
                f"quantity {quantity} is below minimum {self.min_quantity}"
            )
        if (
            self.quantity_step > ZERO
            and quantity != self.round_quantity(quantity)
        ):
            raise ValueError(
                f"quantity {quantity} does not match step {self.quantity_step}"
            )
        notional = quantity * reference_price
        if self.min_notional > ZERO and notional < self.min_notional:
            raise ValueError(
                f"notional {notional} is below minimum {self.min_notional}"
            )


def parse_binance_rules(payload: dict[str, Any], symbol: str) -> SpotMarketRules:
    normalized = symbol.upper()
    rows = payload.get("symbols", [])
    row = next((item for item in rows if item.get("symbol") == normalized), None)
    if row is None:
        raise ValueError(f"Binance did not return rules for {normalized}")

    filters = {
        item.get("filterType"): item
        for item in row.get("filters", [])
        if item.get("filterType")
    }
    price_filter = filters.get("PRICE_FILTER", {})
    lot_filter = filters.get("MARKET_LOT_SIZE") or filters.get("LOT_SIZE", {})
    if as_decimal(lot_filter.get("stepSize", "0"), field="stepSize") <= ZERO:
        lot_filter = filters.get("LOT_SIZE", {})

    notional_filter = filters.get("NOTIONAL") or filters.get("MIN_NOTIONAL", {})
    return SpotMarketRules(
        exchange="binance",
        symbol=normalized,
        enabled=row.get("status") == "TRADING",
        tick_size=as_decimal(price_filter.get("tickSize", "0"), field="tickSize"),
        quantity_step=as_decimal(
            lot_filter.get("stepSize", "0"), field="stepSize"
        ),
        min_quantity=as_decimal(lot_filter.get("minQty", "0"), field="minQty"),
        min_notional=as_decimal(
            notional_filter.get("minNotional", "0"), field="minNotional"
        ),
    )


def parse_okx_rules(payload: dict[str, Any], symbol: str) -> SpotMarketRules:
    normalized = symbol.upper().replace("-", "")
    rows = payload.get("data", [])
    if payload.get("code") != "0" or not rows:
        raise ValueError(f"OKX did not return rules for {normalized}")
    row = rows[0]
    return SpotMarketRules(
        exchange="okx",
        symbol=normalized,
        enabled=row.get("state") == "live" and row.get("instType") == "SPOT",
        tick_size=as_decimal(row.get("tickSz", "0"), field="tickSz"),
        quantity_step=as_decimal(row.get("lotSz", "0"), field="lotSz"),
        min_quantity=as_decimal(row.get("minSz", "0"), field="minSz"),
    )


def fetch_spot_market_rules(exchange: str, symbol: str) -> SpotMarketRules:
    venue = exchange.lower()
    if venue == "binance":
        client = BinancePublicClient()
        return parse_binance_rules(client.exchange_info(symbol), symbol)
    if venue == "okx":
        client = OkxPublicClient()
        return parse_okx_rules(client.instrument_info(symbol), symbol)
    raise ValueError("paper execution exchange must be okx or binance")
