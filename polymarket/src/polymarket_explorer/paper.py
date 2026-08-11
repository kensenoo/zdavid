from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3


class PaperTradingError(ValueError):
    """Raised when a simulated order cannot be accepted."""


@dataclass(frozen=True, slots=True)
class PaperOrder:
    id: int
    market_id: str
    outcome: str
    shares: float
    price: float
    cost: float
    created_at: str


class PaperBroker:
    """A local-only cash ledger for explicit paper-trading experiments."""

    def __init__(self, database_path: str | Path, *, starting_cash: float = 10_000.0) -> None:
        if starting_cash <= 0:
            raise PaperTradingError("starting cash must be positive")
        self.database_path = Path(database_path)
        self.starting_cash = starting_cash

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS paper_account (id INTEGER PRIMARY KEY CHECK (id = 1), cash REAL NOT NULL)")
            connection.execute("""CREATE TABLE IF NOT EXISTS paper_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, market_id TEXT NOT NULL, outcome TEXT NOT NULL,
                shares REAL NOT NULL CHECK (shares > 0), price REAL NOT NULL CHECK (price > 0 AND price < 1),
                cost REAL NOT NULL, created_at TEXT NOT NULL)""")
            connection.execute("INSERT OR IGNORE INTO paper_account (id, cash) VALUES (1, ?)", (self.starting_cash,))
            connection.commit()

    def cash(self) -> float:
        self.initialize()
        with closing(self._connect()) as connection:
            return float(connection.execute("SELECT cash FROM paper_account WHERE id = 1").fetchone()[0])

    def buy(self, market_id: str, outcome: str, *, shares: float, price: float, now: datetime | None = None) -> PaperOrder:
        if not market_id or not outcome:
            raise PaperTradingError("market_id and outcome are required")
        if shares <= 0:
            raise PaperTradingError("shares must be positive")
        if not 0 < price < 1:
            raise PaperTradingError("price must be between 0 and 1")
        self.initialize()
        cost = shares * price
        created_at = (now or datetime.now(timezone.utc)).isoformat()
        with closing(self._connect()) as connection:
            cash = float(connection.execute("SELECT cash FROM paper_account WHERE id = 1").fetchone()[0])
            if cost > cash:
                raise PaperTradingError(f"insufficient simulated cash: need {cost:.2f}, have {cash:.2f}")
            cursor = connection.execute("INSERT INTO paper_orders (market_id, outcome, shares, price, cost, created_at) VALUES (?, ?, ?, ?, ?, ?)", (market_id, outcome, shares, price, cost, created_at))
            connection.execute("UPDATE paper_account SET cash = cash - ? WHERE id = 1", (cost,))
            connection.commit()
            return PaperOrder(int(cursor.lastrowid), market_id, outcome, shares, price, cost, created_at)

    def positions(self) -> list[tuple[str, str, float, float]]:
        self.initialize()
        with closing(self._connect()) as connection:
            rows = connection.execute("SELECT market_id, outcome, SUM(shares), SUM(cost) FROM paper_orders GROUP BY market_id, outcome ORDER BY market_id, outcome").fetchall()
        return [(str(market_id), str(outcome), float(shares), float(cost)) for market_id, outcome, shares, cost in rows]

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)
