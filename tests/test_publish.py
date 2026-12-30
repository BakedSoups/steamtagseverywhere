import sqlite3
import time
import unittest
from unittest.mock import patch

from database import build, prices, publish


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.games = [
            dict(steamId=str(i), eshopId=f"test-{i}-switch", gameLabel=f"Game {i}")
            for i in range(10)
        ]
        build.setup(self.db, self.games)
        for game in self.games:
            slug = game["eshopId"]
            self.db.execute("INSERT INTO switch_ids VALUES (?, ?, 0)", (slug, game["steamId"]))
            prices.save_price(self.db, "switch", slug, (999, 999, None), int(time.time()) - 3600)

    def check_prices(self, count):
        def update(db, client, slugs):
            for slug in sorted(slugs)[:count]:
                prices.save_price(db, "switch", slug, (999, 499, None), int(time.time()))

        with patch.object(prices, "refresh_switch", side_effect=update):
            publish.refresh(self.db, self.games)

    def test_incomplete_refresh_cannot_count_previous_prices(self):
        with self.assertRaisesRegex(ValueError, "Incomplete update"):
            self.check_prices(8)

    def test_accepts_ninety_percent_fresh_prices(self):
        self.check_prices(9)
