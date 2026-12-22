"""Create or update a local SQLite catalog from the bundled data without network access."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from . import CATALOG, DATABASE, TAGS


def init_db(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS games (
            steam_id TEXT NOT NULL,
            eshop_id TEXT NOT NULL,
            game_label TEXT NOT NULL,
            PRIMARY KEY (steam_id, eshop_id, game_label)
        );

        CREATE TABLE IF NOT EXISTS steam_tags (
            steam_id TEXT NOT NULL,
            tag TEXT NOT NULL COLLATE NOCASE,
            votes INTEGER NOT NULL,
            PRIMARY KEY (steam_id, tag)
        );

        CREATE INDEX IF NOT EXISTS by_tag ON steam_tags (tag, steam_id);

        -- Keep aliases in games, but show each pairing only once in search results.
        CREATE VIEW IF NOT EXISTS listings AS
        SELECT steam_id, eshop_id,
               coalesce(max(game_label) FILTER (WHERE game_label NOT GLOB 'Q[0-9]*'),
                        max(game_label)) AS game_label
        FROM games GROUP BY steam_id, eshop_id;
        CREATE TABLE IF NOT EXISTS switch_ids (
            slug TEXT PRIMARY KEY,
            nsuid TEXT,
            checked_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS us_prices (
            store TEXT NOT NULL CHECK (store IN ('steam','switch')),
            store_id TEXT NOT NULL,
            base_cents INTEGER CHECK (base_cents >= 0),
            current_cents INTEGER CHECK (current_cents BETWEEN 0 AND base_cents),
            sale_ends INTEGER,
            checked_at INTEGER NOT NULL,
            PRIMARY KEY (store, store_id)
        );
        CREATE VIEW IF NOT EXISTS live_prices AS
        SELECT store, store_id, base_cents, checked_at, sale_ends,
            CASE
                WHEN checked_at <= unixepoch() - 86400 THEN NULL
                WHEN sale_ends <= unixepoch() THEN base_cents
                ELSE current_cents
            END AS current_cents
        FROM us_prices;
    """)


def setup(db, games):
    init_db(db)
    with db:
        db.executemany(
            "INSERT OR IGNORE INTO games (steam_id, eshop_id, game_label) VALUES (?, ?, ?)",
            [(g["steamId"], g["eshopId"], g["gameLabel"]) for g in games],
        )


def import_tags(path):
    bundled = json.loads(TAGS.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=15)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            apps = {app for app, in db.execute("""
                SELECT steam_id FROM games EXCEPT SELECT steam_id FROM steam_tags
            """)}
            db.execute("""
                CREATE TABLE IF NOT EXISTS steam_store_tags (
                    steam_id TEXT NOT NULL,
                    tag TEXT COLLATE NOCASE NOT NULL,
                    position INTEGER NOT NULL,
                    PRIMARY KEY (steam_id, tag)
                )
            """)
            for app in apps:
                tags = bundled.get(app)
                if not tags:
                    continue
                if isinstance(tags, dict):  # SteamSpy reports actual votes.
                    db.executemany(
                        "INSERT OR IGNORE INTO steam_tags (steam_id, tag, votes) VALUES (?, ?, ?)",
                        ((app, tag, votes) for tag, votes in tags.items())
                    )
                else:
                    db.executemany(
                        "INSERT OR IGNORE INTO steam_store_tags (steam_id, tag, position) VALUES (?, ?, ?)",
                        ((app, tag, pos) for pos, tag in enumerate(tags))
                    )
            db.execute("CREATE INDEX IF NOT EXISTS store_by_tag ON steam_store_tags(tag, steam_id)")
            print(f"Added {db.total_changes:,} Steam tag assignments")


def build(path):
    games = json.loads(CATALOG.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(path, timeout=15)) as db:
        setup(db, games)
    import_tags(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DATABASE, help="Output SQLite file")
    build(parser.parse_args().db)
