import unittest

from polymarket_explorer.models import Market
from polymarket_explorer.scanner import ScanCriteria, scan


def market(name: str, *, volume: float | None, liquidity: float | None, active: bool = True, closed: bool = False) -> Market:
    return Market(name, name, None, active, closed, volume, liquidity, ())


class ScannerTests(unittest.TestCase):
    def test_filters_ineligible_and_ranks_by_volume(self) -> None:
        results = scan(
            [market("small", volume=100, liquidity=50), market("large", volume=500, liquidity=40), market("closed", volume=900, liquidity=700, closed=True)],
            ScanCriteria(min_volume=200),
        )
        self.assertEqual([item.id for item in results], ["large"])

    def test_ranks_by_liquidity(self) -> None:
        results = scan([market("a", volume=800, liquidity=50), market("b", volume=100, liquidity=400)], ScanCriteria(sort_by="liquidity"))
        self.assertEqual([item.id for item in results], ["b", "a"])

    def test_rejects_negative_threshold(self) -> None:
        with self.assertRaises(ValueError):
            ScanCriteria(min_liquidity=-1)
