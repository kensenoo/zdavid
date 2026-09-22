from __future__ import annotations

from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Iterable

from .models import Market


class SnapshotStore:
    """Local, append-only storage for read-only market observations."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS market_snapshots (
                    observed_at TEXT NOT NULL,
                    market_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    outcome_name TEXT NOT NULL,
                    outcome_price REAL,
                    volume REAL,
                    liquidity REAL,
                    PRIMARY KEY (observed_at, market_id, outcome_name)
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_snapshot_lookup ON market_snapshots (market_id, outcome_name, observed_at DESC)")
            connection.commit()

    def record(self, markets: Iterable[Market], *, observed_at: datetime | None = None) -> str:
        self.initialize()
        timestamp = (observed_at or datetime.now(timezone.utc)).isoformat()
        rows = [
            (timestamp, market.id, market.question, outcome.name, outcome.price, market.volume, market.liquidity)
            for market in markets
            for outcome in market.outcomes
        ]
        with closing(self._connect()) as connection:
            connection.executemany(
                "INSERT OR REPLACE INTO market_snapshots VALUES (?, ?, ?, ?, ?, ?, ?)", rows
            )
            connection.commit()
        return timestamp

    def previous_price(self, market_id: str, outcome_name: str, *, before: str) -> float | None:
        self.initialize()
        with closing(self._connect()) as connection:
            row = connection.execute(
                """SELECT outcome_price FROM market_snapshots
                   WHERE market_id = ? AND outcome_name = ? AND observed_at < ?
                   ORDER BY observed_at DESC LIMIT 1""",
                (market_id, outcome_name, before),
            ).fetchone()
        return float(row[0]) if row and row[0] is not None else None

    def price_history(self, market_id: str, outcome_name: str) -> list[tuple[str, float]]:
        """Return chronological local observations for a single market outcome."""
        self.initialize()
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """SELECT observed_at, outcome_price FROM market_snapshots
                   WHERE market_id = ? AND outcome_name = ? AND outcome_price IS NOT NULL
                   ORDER BY observed_at ASC""",
                (market_id, outcome_name),
            ).fetchall()
        return [(str(observed_at), float(price)) for observed_at, price in rows]

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)
