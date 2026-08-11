from __future__ import annotations

from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any


@dataclass(frozen=True, slots=True)
class AuditEvent:
    occurred_at: str
    event_type: str
    payload: dict[str, Any]


class AuditLog:
    """Append-only local audit trail for research, paper, and shadow decisions."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)

    def record(self, event_type: str, payload: dict[str, Any]) -> AuditEvent:
        if not event_type.strip():
            raise ValueError("event_type is required")
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        event = AuditEvent(datetime.now(timezone.utc).isoformat(), event_type, payload)
        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS audit_events (occurred_at TEXT NOT NULL, event_type TEXT NOT NULL, payload_json TEXT NOT NULL)")
            connection.execute("INSERT INTO audit_events VALUES (?, ?, ?)", (event.occurred_at, event.event_type, json.dumps(event.payload, sort_keys=True)))
            connection.commit()
        return event

    def events(self) -> list[AuditEvent]:
        if not self.database_path.exists():
            return []
        with closing(sqlite3.connect(self.database_path)) as connection:
            rows = connection.execute("SELECT occurred_at, event_type, payload_json FROM audit_events ORDER BY rowid").fetchall()
        return [AuditEvent(str(at), str(kind), json.loads(payload)) for at, kind, payload in rows]
