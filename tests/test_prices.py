import sqlite3
import time
import unittest
from unittest.mock import Mock

from database import build, prices
from database.tags import find_games, save_game


def usd(value):
    return {"currency": "USD", "raw_value": value}


class PriceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.game = {"gameLabel": "Test", "steamId": "42", "eshopId": "test-switch"}
        build.setup(self.db, [self.game])
        self.now = int(time.time())

    def read(self, store):
        return self.db.execute(
            "SELECT base_cents, current_cents FROM live_prices WHERE store=?", (store,)
        ).fetchone()

    def test_steam_sale_then_full_price(self):
        client = Mock()
        offer = {"currency": "USD", "initial": 999, "final": 249}
        client.get.return_value.json.return_value = {
            "42": {"success": True, "data": {"price_overview": offer}}
        }
        save_game(self.db, dict(self.game, steamTags={"RPG": 2}))
        prices.refresh_steam(self.db, client, {"42"})
        self.assertEqual(self.read("steam"), (999, 249))
        offer["final"] = 999
        prices.refresh_steam(self.db, client, {"42"})
        self.assertEqual(self.read("steam"), (999, 999))
        self.assertEqual(len(list(find_games(self.db, ["rpg"]))), 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM us_prices").fetchone()[0], 1)

    def test_free_requires_confirmation(self):
        empty = {"success": True, "data": []}
        free = {"success": True, "data": {"is_free": True}}
        self.assertIsNone(prices.steam_quote(empty))
        self.assertIsNone(prices.steam_quote({"success": False}))
        self.assertEqual(prices.steam_quote(free), (0, 0, None))
        client = Mock()
        client.get.return_value.json.side_effect = [{"42": empty}, {"42": free}, {"42": empty}]
        prices.refresh_steam(self.db, client, {"42"})
        prices.refresh_steam(self.db, client, {"42"})
        self.assertEqual(self.read("steam"), (0, 0))
        self.assertEqual(client.get.call_count, 3)

    def test_nintendo_lookup_and_cached_refresh(self):
        app = "70010000000001"
        page = Mock(ok=True, text=f'link="https://ec.nintendo.com/title_purchase_confirm?title={app}&amp;v_country=US"')
        api = Mock()
        item = {"title_id": int(app), "sales_status": "onsale", "regular_price": usd("5.99")}
        api.json.return_value = {"country": "US", "prices": [item]}
        client = Mock()
        client.get.side_effect = [page, api, api]
        prices.refresh_switch(self.db, client, {"test-switch"})
        self.assertEqual(self.read("switch"), (599, 599))
        item["discount_price"] = usd("1.99")
        prices.refresh_switch(self.db, client, {"test-switch"})
        self.assertEqual(self.read("switch"), (599, 199))
        client.get.assert_called_with(prices.NINTENDO, country="US", lang="en", ids=app)

    def test_sale_dates_and_stale_data(self):
        item = {
            "regular_price": usd("29.99"), "sales_status": "onsale",
            "discount_price": dict(usd("0"), start_datetime="2026-01-01T00:00:00Z",
                                   end_datetime="2026-01-02T00:00:00Z"),
        }
        self.assertEqual(prices.switch_quote(item, 1767225599), (2999, 2999, None))
        self.assertEqual(prices.switch_quote(item, 1767225600), (2999, 0, 1767312000))
        self.assertEqual(prices.switch_quote(item, 1767312000), (2999, 2999, None))
        prices.save_price(self.db, "switch", "test-switch", (2999, 0, self.now - 1), self.now)
        self.assertEqual(self.read("switch"), (2999, 2999))
        prices.save_price(self.db, "steam", "42", (2999, 499, None), self.now - 86401)
        self.assertEqual(self.read("steam"), (2999, None))
        prices.save_price(self.db, "steam", "42", None, self.now)
        self.assertEqual(self.read("steam"), (2999, None))

    def test_reject_wrong_store_and_ambiguous_product(self):
        for slug in ("test-switch-2", "test-wii-u", "test-3ds"):
            self.assertIsNone(prices.switch_slug(slug))
        self.assertEqual(prices.switch_slug("test-switch/"), "test-switch")
        self.assertIsNone(prices.product_id('["nsuid":"70010000000001","nsuid":"70010000000002"]'))
        with self.assertRaises(ValueError):
            prices.cents({"currency": "CAD", "raw_value": "3.99"})


if __name__ == "__main__":
    unittest.main()
