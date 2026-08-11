from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from polymarket_explorer.paper import PaperBroker, PaperTradingError


class PaperBrokerTests(unittest.TestCase):
    def test_buy_reduces_simulated_cash_and_creates_position(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite", starting_cash=100)
            order = broker.buy("m1", "Yes", shares=10, price=0.4, now=datetime(2026, 1, 1, tzinfo=timezone.utc))
            self.assertEqual(order.cost, 4)
            self.assertEqual(broker.cash(), 96)
            self.assertEqual(broker.positions(), [("m1", "Yes", 10.0, 4.0)])

    def test_rejects_order_beyond_simulated_cash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite", starting_cash=1)
            with self.assertRaises(PaperTradingError):
                broker.buy("m1", "Yes", shares=10, price=0.5)
