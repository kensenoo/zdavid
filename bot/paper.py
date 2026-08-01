from __future__ import annotations

import json
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from bot.market_rules import SpotMarketRules, as_decimal


ZERO = Decimal("0")
ONE = Decimal("1")
SUPPORTED_EXPOSURE_CAPS = {
    "BTCUSDT": Decimal("0.20"),
    "ETHUSDT": Decimal("0.15"),
    "BNBUSDT": Decimal("0.05"),
    "SOLUSDT": Decimal("0.05"),
    "XRPUSDT": Decimal("0.05"),
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("timestamp must include a timezone")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class PaperPosition:
    symbol: str
    quantity: Decimal
    entry_price: Decimal
    stop_price: Decimal
    entry_fee: Decimal
    opened_at: str

    def to_dict(self) -> dict[str, str]:
        return {
            "symbol": self.symbol,
            "quantity": str(self.quantity),
            "entry_price": str(self.entry_price),
            "stop_price": str(self.stop_price),
            "entry_fee": str(self.entry_fee),
            "opened_at": self.opened_at,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "PaperPosition":
        return cls(
            symbol=str(payload["symbol"]),
            quantity=as_decimal(payload["quantity"], field="quantity"),
            entry_price=as_decimal(payload["entry_price"], field="entry_price"),
            stop_price=as_decimal(payload["stop_price"], field="stop_price"),
            entry_fee=as_decimal(payload["entry_fee"], field="entry_fee"),
            opened_at=str(payload["opened_at"]),
        )


@dataclass(frozen=True)
class PaperFill:
    fill_id: str
    timestamp: str
    exchange: str
    symbol: str
    side: str
    quantity: Decimal
    market_price: Decimal
    fill_price: Decimal
    fee: Decimal
    cash_after: Decimal
    realized_pnl: Decimal
    reason: str
    alert_id: str

    def to_dict(self) -> dict[str, str]:
        return {
            "event": "paper_fill",
            "fill_id": self.fill_id,
            "timestamp": self.timestamp,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "side": self.side,
            "quantity": str(self.quantity),
            "market_price": str(self.market_price),
            "fill_price": str(self.fill_price),
            "fee": str(self.fee),
            "cash_after": str(self.cash_after),
            "realized_pnl": str(self.realized_pnl),
            "reason": self.reason,
            "alert_id": self.alert_id,
            "mode": "paper",
        }


class PaperBroker:
    """Persistent spot-only simulated broker with deterministic risk gates."""

    def __init__(
        self,
        *,
        state_path: str | Path,
        ledger_path: str | Path,
        initial_cash: Decimal,
        fee_bps: Decimal = Decimal("10"),
        slippage_bps: Decimal = Decimal("5"),
        max_loss_per_trade_pct: Decimal = Decimal("0.01"),
        max_total_exposure_pct: Decimal = Decimal("0.30"),
        max_monthly_drawdown_pct: Decimal = Decimal("0.10"),
        max_consecutive_losses: int = 5,
        loss_cooldown_minutes: int = 100,
    ) -> None:
        if initial_cash <= ZERO:
            raise ValueError("initial cash must be positive")
        if not ZERO < max_total_exposure_pct <= ONE:
            raise ValueError("max_total_exposure_pct must be between 0 and 1")
        if loss_cooldown_minutes < 0:
            raise ValueError("loss_cooldown_minutes cannot be negative")
        self.state_path = Path(state_path)
        self.ledger_path = Path(ledger_path)
        self.fee_rate = fee_bps / Decimal("10000")
        self.slippage_rate = slippage_bps / Decimal("10000")
        self.max_loss_per_trade_pct = max_loss_per_trade_pct
        self.max_total_exposure_pct = max_total_exposure_pct
        self.max_monthly_drawdown_pct = max_monthly_drawdown_pct
        self.max_consecutive_losses = max_consecutive_losses
        self.loss_cooldown = timedelta(minutes=loss_cooldown_minutes)
        self._lock = threading.RLock()

        self.cash = initial_cash
        self.positions: dict[str, PaperPosition] = {}
        self.last_prices: dict[str, Decimal] = {}
        self.consecutive_losses = 0
        self.halted_until: str | None = None
        self.symbol_cooldowns: dict[str, str] = {}
        now = utc_now()
        self.month_key = now.strftime("%Y-%m")
        self.month_start_equity = initial_cash
        self.processed_alert_ids: list[str] = []
        if self.state_path.exists():
            self._load_state()

    def _load_state(self) -> None:
        payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 1:
            raise ValueError("unsupported paper state schema")
        self.cash = as_decimal(payload["cash"], field="cash")
        self.positions = {
            symbol: PaperPosition.from_dict(position)
            for symbol, position in payload.get("positions", {}).items()
        }
        self.last_prices = {
            symbol: as_decimal(price, field=f"last price for {symbol}")
            for symbol, price in payload.get("last_prices", {}).items()
        }
        self.consecutive_losses = int(payload.get("consecutive_losses", 0))
        self.halted_until = payload.get("halted_until")
        self.symbol_cooldowns = {
            str(symbol): str(until)
            for symbol, until in payload.get("symbol_cooldowns", {}).items()
        }
        self.month_key = str(payload["month_key"])
        self.month_start_equity = as_decimal(
            payload["month_start_equity"], field="month_start_equity"
        )
        self.processed_alert_ids = [
            str(item) for item in payload.get("processed_alert_ids", [])
        ][-1000:]

    def _save_state(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "cash": str(self.cash),
            "positions": {
                symbol: position.to_dict()
                for symbol, position in sorted(self.positions.items())
            },
            "last_prices": {
                symbol: str(price)
                for symbol, price in sorted(self.last_prices.items())
            },
            "consecutive_losses": self.consecutive_losses,
            "halted_until": self.halted_until,
            "symbol_cooldowns": self.symbol_cooldowns,
            "month_key": self.month_key,
            "month_start_equity": str(self.month_start_equity),
            "processed_alert_ids": self.processed_alert_ids[-1000:],
        }
        temporary = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.state_path)

    def _append_fill(self, fill: PaperFill) -> None:
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger_path.open("a", encoding="utf-8") as ledger:
            ledger.write(json.dumps(fill.to_dict(), ensure_ascii=False) + "\n")

    def _mark_alert(self, alert_id: str) -> None:
        if not alert_id:
            raise ValueError("paper execution requires a non-empty alert id")
        if alert_id in self.processed_alert_ids:
            raise ValueError(f"duplicate alert id: {alert_id}")

    def _equity(self) -> Decimal:
        value = self.cash
        for symbol, position in self.positions.items():
            mark = self.last_prices.get(symbol, position.entry_price)
            value += position.quantity * mark
        return value

    def _gross_exposure(self) -> Decimal:
        return sum(
            position.quantity * self.last_prices.get(symbol, position.entry_price)
            for symbol, position in self.positions.items()
        )

    def _check_symbol_cooldown(self, symbol: str, timestamp: datetime) -> None:
        cooldown = self.symbol_cooldowns.get(symbol)
        if not cooldown:
            return
        cooldown_until = datetime.fromisoformat(cooldown)
        if timestamp < cooldown_until:
            raise PermissionError(
                f"new {symbol} paper positions are cooling down until {cooldown}"
            )
        del self.symbol_cooldowns[symbol]

    def _roll_month(self, timestamp: datetime) -> None:
        month_key = timestamp.strftime("%Y-%m")
        if month_key != self.month_key:
            self.month_key = month_key
            self.month_start_equity = self._equity()

    def _halt_if_needed(self, timestamp: datetime) -> None:
        self._roll_month(timestamp)
        if self.halted_until:
            halted_until = datetime.fromisoformat(self.halted_until)
            if timestamp < halted_until:
                raise PermissionError(
                    f"new paper positions are halted until {self.halted_until}"
                )
            self.halted_until = None

        equity = self._equity()
        drawdown = (
            (self.month_start_equity - equity) / self.month_start_equity
            if self.month_start_equity > ZERO
            else ZERO
        )
        if (
            drawdown >= self.max_monthly_drawdown_pct
            or self.consecutive_losses >= self.max_consecutive_losses
        ):
            self.halted_until = (timestamp + timedelta(days=7)).isoformat()
            self._save_state()
            raise PermissionError(
                f"paper trading risk halt is active until {self.halted_until}"
            )

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "mode": "paper",
                "cash": str(self.cash),
                "equity": str(self._equity()),
                "positions": {
                    symbol: position.to_dict()
                    for symbol, position in sorted(self.positions.items())
                },
                "consecutive_losses": self.consecutive_losses,
                "halted_until": self.halted_until,
                "symbol_cooldowns": dict(self.symbol_cooldowns),
                "max_total_exposure_pct": str(self.max_total_exposure_pct),
                "loss_cooldown_minutes": int(
                    self.loss_cooldown.total_seconds() // 60
                ),
                "month_start_equity": str(self.month_start_equity),
            }

    def buy(
        self,
        *,
        exchange: str,
        symbol: str,
        market_price: Decimal,
        stop_price: Decimal,
        rules: SpotMarketRules,
        alert_id: str,
        timestamp: datetime | None = None,
    ) -> PaperFill:
        with self._lock:
            timestamp = ensure_utc(timestamp or utc_now())
            normalized = symbol.upper().replace("-", "")
            if normalized not in SUPPORTED_EXPOSURE_CAPS:
                supported = ", ".join(sorted(SUPPORTED_EXPOSURE_CAPS))
                raise ValueError(f"paper trading is limited to Spot pairs: {supported}")
            if rules.exchange != exchange or rules.symbol != normalized:
                raise ValueError("market rules do not match the requested order")
            if normalized in self.positions:
                raise ValueError(f"an open paper position already exists for {normalized}")
            self._mark_alert(alert_id)

            price = as_decimal(market_price, field="market_price")
            stop = as_decimal(stop_price, field="stop_price")
            if price <= ZERO or stop <= ZERO or stop >= price:
                raise ValueError("buy stop price must be positive and below market price")
            self.last_prices[normalized] = price
            self._halt_if_needed(timestamp)
            self._check_symbol_cooldown(normalized, timestamp)

            fill_price = price * (ONE + self.slippage_rate)
            equity = self._equity()
            risk_budget = equity * self.max_loss_per_trade_pct
            remaining_portfolio_exposure = (
                equity * self.max_total_exposure_pct - self._gross_exposure()
            )
            if remaining_portfolio_exposure <= ZERO:
                raise PermissionError("portfolio paper exposure limit reached")
            exposure_budget = equity * SUPPORTED_EXPOSURE_CAPS[normalized]
            entry_cost_per_unit = (
                fill_price - price + fill_price * self.fee_rate
            )
            per_unit_risk = (
                fill_price
                - stop
                + fill_price * self.fee_rate
                + stop * self.fee_rate
            )
            if per_unit_risk <= ZERO:
                raise ValueError("stop distance does not cover fees and slippage")

            risk_quantity = risk_budget / per_unit_risk
            exposure_quantity = exposure_budget / fill_price
            portfolio_quantity = remaining_portfolio_exposure / (
                price + self.max_total_exposure_pct * entry_cost_per_unit
            )
            cash_quantity = self.cash / (fill_price * (ONE + self.fee_rate))
            quantity = rules.round_quantity(
                min(
                    risk_quantity,
                    exposure_quantity,
                    portfolio_quantity,
                    cash_quantity,
                )
            )
            rules.validate_market_order(quantity, fill_price)

            entry_fee = quantity * fill_price * self.fee_rate
            total_cost = quantity * fill_price + entry_fee
            estimated_loss = quantity * per_unit_risk
            if estimated_loss > risk_budget:
                raise ValueError("estimated loss exceeds the 1% equity risk gate")
            if total_cost > self.cash:
                raise ValueError("insufficient paper cash")

            self.cash -= total_cost
            self.positions[normalized] = PaperPosition(
                symbol=normalized,
                quantity=quantity,
                entry_price=fill_price,
                stop_price=stop,
                entry_fee=entry_fee,
                opened_at=timestamp.isoformat(),
            )
            self.processed_alert_ids.append(alert_id)
            fill = PaperFill(
                fill_id=f"paper-{uuid.uuid4().hex}",
                timestamp=timestamp.isoformat(),
                exchange=exchange,
                symbol=normalized,
                side="buy",
                quantity=quantity,
                market_price=price,
                fill_price=fill_price,
                fee=entry_fee,
                cash_after=self.cash,
                realized_pnl=ZERO,
                reason="risk_sized_entry",
                alert_id=alert_id,
            )
            self._append_fill(fill)
            self._save_state()
            return fill

    def sell(
        self,
        *,
        exchange: str,
        symbol: str,
        market_price: Decimal,
        rules: SpotMarketRules,
        alert_id: str,
        reason: str = "signal_exit",
        timestamp: datetime | None = None,
    ) -> PaperFill:
        with self._lock:
            timestamp = ensure_utc(timestamp or utc_now())
            normalized = symbol.upper().replace("-", "")
            self._mark_alert(alert_id)
            position = self.positions.get(normalized)
            if position is None:
                raise ValueError(f"no open paper position for {normalized}")
            if rules.exchange != exchange or rules.symbol != normalized:
                raise ValueError("market rules do not match the requested order")

            price = as_decimal(market_price, field="market_price")
            if price <= ZERO:
                raise ValueError("market price must be positive")
            self.last_prices[normalized] = price
            fill_price = price * (ONE - self.slippage_rate)
            rules.validate_market_order(position.quantity, fill_price)
            exit_fee = position.quantity * fill_price * self.fee_rate
            proceeds = position.quantity * fill_price - exit_fee
            realized_pnl = (
                proceeds
                - position.quantity * position.entry_price
                - position.entry_fee
            )
            self.cash += proceeds
            del self.positions[normalized]
            self.consecutive_losses = (
                self.consecutive_losses + 1 if realized_pnl < ZERO else 0
            )
            if realized_pnl < ZERO:
                self.symbol_cooldowns[normalized] = (
                    timestamp + self.loss_cooldown
                ).isoformat()
            self.processed_alert_ids.append(alert_id)
            self._roll_month(timestamp)

            equity = self._equity()
            drawdown = (
                (self.month_start_equity - equity) / self.month_start_equity
                if self.month_start_equity > ZERO
                else ZERO
            )
            if (
                drawdown >= self.max_monthly_drawdown_pct
                or self.consecutive_losses >= self.max_consecutive_losses
            ):
                self.halted_until = (timestamp + timedelta(days=7)).isoformat()

            fill = PaperFill(
                fill_id=f"paper-{uuid.uuid4().hex}",
                timestamp=timestamp.isoformat(),
                exchange=exchange,
                symbol=normalized,
                side="sell",
                quantity=position.quantity,
                market_price=price,
                fill_price=fill_price,
                fee=exit_fee,
                cash_after=self.cash,
                realized_pnl=realized_pnl,
                reason=reason,
                alert_id=alert_id,
            )
            self._append_fill(fill)
            self._save_state()
            return fill
