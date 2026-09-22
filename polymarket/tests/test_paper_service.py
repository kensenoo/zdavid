from pathlib import Path
import tempfile
import unittest

from polymarket_explorer.paper import PaperBroker
from polymarket_explorer.paper_service import PaperTradingService
from polymarket_explorer.risk import RiskGate, RiskLimits, RiskRejected


class PaperTradingServiceTests(unittest.TestCase):
    def test_records_order_only_after_risk_approval(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite", starting_cash=100)
            service = PaperTradingService(broker, RiskGate(RiskLimits(max_order_cost=20, max_total_cost=30)))
            order = service.buy("m1", "Yes", shares=10, price=0.5)
            self.assertEqual(order.cost, 5)
            self.assertEqual(broker.cash(), 95)

    def test_risk_rejection_does_not_write_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite", starting_cash=100)
            service = PaperTradingService(broker, RiskGate(RiskLimits(max_order_cost=4, max_total_cost=10)))
            with self.assertRaises(RiskRejected):
                service.buy("m1", "Yes", shares=10, price=0.5)
            self.assertEqual(broker.positions(), [])
