import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import game_shelf
from database import build


class DatabaseBuildTests(unittest.TestCase):
    def test_offline_build_and_repeat_preserve_local_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "games.sqlite3"
            catalog = root / "games.json"
            tags = root / "store_tags.json"
            catalog.write_text(json.dumps([
                {"steamId": "10", "eshopId": "one-switch", "gameLabel": "One"},
                {"steamId": "11", "eshopId": "two-switch", "gameLabel": "Two"},
            ]))
            tags.write_text(json.dumps({"10": {"Action": 4}, "11": ["Strategy", "Puzzle"]}))
            with patch.object(build, "CATALOG", catalog), patch.object(build, "TAGS", tags):
                build.build(db_path)
                with closing(sqlite3.connect(db_path)) as db, db:
                    db.execute("UPDATE steam_tags SET votes=10 WHERE steam_id='10'")
                    db.execute("""
                        INSERT INTO us_prices (store, store_id, base_cents, current_cents, checked_at)
                        VALUES ('switch', 'one-switch', 999, 499, unixepoch())
                    """)
                build.build(db_path)
            with closing(sqlite3.connect(db_path)) as db:
                self.assertEqual(db.execute("SELECT votes FROM steam_tags").fetchall(), [(10,)])
            games = {g["id"]: g for g in json.loads(game_shelf.catalog(db_path))}
            self.assertEqual(games["10"]["tags"], ["Action"])
            self.assertEqual(games["11"]["tags"], ["Strategy", "Puzzle"])
            self.assertEqual(games["10"]["switch"][0][1][:2], [999, 499])
