import argparse
import json
import sqlite3
import time
from contextlib import closing

import requests

from . import CATALOG, DATABASE
from .build import init_db


def save_game(db, game):
    steam_id = game["steamId"]
    # Several listings can share a Steam app and its tag votes.
    with db:
        db.execute(
            "INSERT OR IGNORE INTO games (steam_id, eshop_id, game_label) VALUES (?, ?, ?)",
            (steam_id, game["eshopId"], game["gameLabel"]),
        )
        db.execute("DELETE FROM steam_tags WHERE steam_id = ?", (steam_id,))
        db.executemany(
            "INSERT INTO steam_tags (steam_id, tag, votes) VALUES (?, ?, ?)",
            [(steam_id, tag, votes) for tag, votes in game["steamTags"].items()],
        )


def find_games(db, tags):
    """Return listings that match every requested tag."""
    tags = sorted({tag.strip().lower() for tag in tags})
    placeholders = ", ".join("?" for _ in tags)
    return db.execute(
        f"""
        SELECT game_label, steam_id, eshop_id
        FROM listings
        WHERE steam_id IN (
            SELECT steam_id FROM steam_tags
            WHERE tag IN ({placeholders})
            GROUP BY steam_id
            HAVING COUNT(*) = ?
        )
        ORDER BY game_label COLLATE NOCASE
        """,
        (*tags, len(tags)),
    )


def fetch_tags(steam_id):
    response = requests.get(
        "https://steamspy.com/api.php",
        params={"request": "appdetails", "appid": steam_id},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    if str(data.get("appid")) != steam_id or "tags" not in data:
        raise ValueError(f"Unexpected SteamSpy response for app {steam_id}")
    # SteamSpy can return an empty list for an untagged game.
    return data["tags"] or {}


def update_games(db, games):
    tags_by_app = {}
    for game in games:
        steam_id = game["steamId"]
        if steam_id not in tags_by_app:
            if tags_by_app:
                time.sleep(1.1)
            tags_by_app[steam_id] = fetch_tags(steam_id)
        game["steamTags"] = tags_by_app[steam_id]
        save_game(db, game)
        print(game["gameLabel"], game["steamTags"])


def main():
    parser = argparse.ArgumentParser(description="Fetch Steam tags or search the local database.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tag", action="append", help="Filter locally. Repeat to require all tags.")
    mode.add_argument("--all", action="store_true", help="Fetch all games instead of the first 10.")
    args = parser.parse_args()

    with closing(sqlite3.connect(DATABASE)) as db:
        init_db(db)
        if args.tag:
            for label, steam_id, eshop_id in find_games(db, args.tag):
                print(label, steam_id, eshop_id, sep="\t")
            return

        with CATALOG.open(encoding="utf-8") as f:
            games = json.load(f)
        update_games(db, games if args.all else games[:10])


if __name__ == "__main__":
    main()
