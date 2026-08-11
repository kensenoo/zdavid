import unittest

from polymarket_explorer.models import Market


class MarketTests(unittest.TestCase):
    def test_parses_json_encoded_outcomes_and_prices(self) -> None:
        market = Market.from_api({"id": 7, "question": "Will it rain?", "active": True, "outcomes": '["Yes", "No"]', "outcomePrices": '["0.42", "0.58"]', "volume": "1234.5"})
        self.assertEqual(market.id, "7")
        self.assertEqual([(item.name, item.price) for item in market.outcomes], [("Yes", 0.42), ("No", 0.58)])
        self.assertEqual(market.volume, 1234.5)

    def test_handles_missing_outcome_prices(self) -> None:
        market = Market.from_api({"id": "a", "outcomes": ["Yes"]})
        self.assertIsNone(market.outcomes[0].price)
