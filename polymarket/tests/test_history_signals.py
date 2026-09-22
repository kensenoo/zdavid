from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from polymarket_explorer.history import SnapshotStore
from polymarket_explorer.models import Market, OutcomePrice
from polymarket_explorer.signals import observe_price_changes


def market(price: float) -> Market:
    return Market("m1", "Example", None, True, False, 100, 50, (OutcomePrice("Yes", price),))


class HistoryAndSignalsTests(unittest.TestCase):
    def test_records_and_compares_snapshots(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SnapshotStore(Path(directory) / "snapshots.sqlite")
            first = datetime(2026, 1, 1, tzinfo=timezone.utc)
            second = datetime(2026, 1, 2, tzinfo=timezone.utc)
            store.record([market(0.40)], observed_at=first)
            changes = observe_price_changes([market(0.45)], store, before=second.isoformat(), minimum_absolute_change=0.01)
            self.assertEqual(len(changes), 1)
            self.assertAlmostEqual(changes[0].change, 0.05)

    def test_ignores_changes_below_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SnapshotStore(Path(directory) / "snapshots.sqlite")
            store.record([market(0.40)], observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
            self.assertEqual(observe_price_changes([market(0.405)], store, before="2026-01-02T00:00:00+00:00", minimum_absolute_change=0.01), [])

    def test_returns_chronological_price_history(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SnapshotStore(Path(directory) / "snapshots.sqlite")
            store.record([market(0.50)], observed_at=datetime(2026, 1, 2, tzinfo=timezone.utc))
            store.record([market(0.40)], observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
            self.assertEqual(store.price_history("m1", "Yes"), [("2026-01-01T00:00:00+00:00", 0.4), ("2026-01-02T00:00:00+00:00", 0.5)])
