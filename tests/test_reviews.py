import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

import game_shelf
from database import build, prices, reviews


class ReviewTests(unittest.TestCase):
    def test_overall_reviews_and_zero_votes(self):
        client = Mock()
        client.get.return_value.json.return_value = {"response": {"store_items": [
            {"id": 1, "reviews": {
                "summary_filtered": {"review_count": 80, "percent_positive": 75,
                                     "review_score_label": "Mostly Positive"},
                "summary_language_specific": {"review_count": 30, "percent_positive": 90},
            }},
            {"id": 2, "reviews": {"summary_filtered": {"review_score_label": "No user reviews"}}},
            {"id": 3},
        ]}}
        result = reviews.fetch_reviews(client, ("1", "2", "3"))
        self.assertEqual(result["1"], {"count": 80, "positive": 75, "label": "Mostly Positive"})
        self.assertEqual(result["2"]["count"], 0)
        self.assertNotIn("3", result)

    def test_steamspy_checks_id_and_votes(self):
        client = Mock()
        data = {"appid": 42, "positive": 8, "negative": 2}
        client.get.return_value.json.return_value = data
        self.assertIsNone(reviews.fetch_spy_reviews(client, "43"))
        result = reviews.fetch_spy_reviews(client, "42")
        self.assertEqual((result["positive"], result["count"], result["source"]), (80, 10, "steamspy"))
        data.update(positive=0, negative=0)
        self.assertIsNone(reviews.fetch_spy_reviews(client, "42"))

    def test_library_uses_switch_prices_and_identifies_shared_reviews(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "games.sqlite3"
            with closing(sqlite3.connect(path)) as db:
                build.setup(db, [
                    {"gameLabel": "Test", "steamId": app, "eshopId": slug}
                    for app, slug in [("413150", "test-switch"), ("10", "test-switch"),
                                      ("11", "other-switch")]
                ])
                with db:
                    prices.save_price(db, "steam", "413150", (999, 199, None), 1)
                    prices.save_price(db, "switch", "test-switch", (1499, 1499, None), 1)
            data = game_shelf.catalog(path)
        games = {g["id"]: g for g in json.loads(data)}
        self.assertNotIn("steam", games["413150"])
        self.assertEqual(games["413150"]["switch"][0][1][0], 1499)
        self.assertEqual(games["10"]["reviews"]["appId"], "413150")
        self.assertIsNone(games["11"]["reviews"])
        html = game_shelf.page(data)
        self.assertIn(b"<title>Steam Tags Everywhere</title>", html)
        self.assertNotIn(b"Lowest Steam price", html)
