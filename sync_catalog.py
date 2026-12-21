"""Run beside main.py and prices.py to sync Wikidata into games.json and SQLite."""

import argparse
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import requests

import prices
from main import DATABASE, ROOT, init_db

CATALOG = ROOT / "games.json"
ENDPOINT = "https://query-next.wikidata.org/sparql"
QUERY = """PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT DISTINCT ?game ?gameLabel ?steamId ?eshopId WHERE {
  ?game wdt:P1733 ?steamId ; wdt:P8084 ?eshopId .
  OPTIONAL { ?game rdfs:label ?gameLabel . FILTER(LANG(?gameLabel) = "en") }
}
"""


def fetch():
    response = requests.get(
        ENDPOINT,
        params={"query": QUERY, "format": "json"},
        headers={
            "User-Agent": "SteamSwitchCatalog/1.0 (personal local game catalog)",
            "Accept": "application/sparql-results+json",
        },
        timeout=(10, 90),
    )
    response.raise_for_status()
    return response.json()["results"]["bindings"]


def key(game):
    return game["steamId"], game["eshopId"].rstrip("/")


def merge(games, bindings):
    """Preserve the original order, aliases and listings omitted by Wikidata."""
    incoming = defaultdict(set)
    for row in bindings:
        app = row["steamId"]["value"]
        slug = row["eshopId"]["value"].rstrip("/")
        if not re.fullmatch(r"[0-9]+", app) or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug):
            continue
        name = row.get("gameLabel", {}).get("value") or row["game"]["value"].rsplit("/", 1)[-1]
        incoming[app, slug].add(name)
    if not incoming:
        raise ValueError("No usable Wikidata rows, keeping the previous catalog")

    existing = defaultdict(list)
    for game in games:
        existing[key(game)].append(game)
    renamed = []
    added = []
    for (app, slug), names in sorted(incoming.items()):
        matches = existing[app, slug]
        if not matches:
            for label in sorted(names):
                added.append({"gameLabel": label, "steamId": app, "eshopId": slug})
        elif len(matches) == len(names) == 1:
            game = matches[0]
            name = next(iter(names))
            if name != game["gameLabel"] and not re.fullmatch(r"Q[0-9]+", name):
                renamed.append((name, app, game["eshopId"], game["gameLabel"]))
                game["gameLabel"] = name
    games.extend(added)
    return len(added), renamed


def sync(db, bindings, dry_run=False):
    games = json.loads(CATALOG.read_text(encoding="utf-8"))
    added, renamed = merge(games, bindings)
    print(f"Wikidata  {added} additions, {len(renamed)} title changes", flush=True)
    if dry_run:
        return games
    init_db(db)
    # Keep readers from seeing a partially written JSON file.
    tmp = None
    try:
        if added or renamed:
            with tempfile.NamedTemporaryFile("w", dir=CATALOG.parent, delete=False,
                                             encoding="utf-8") as stream:
                tmp = Path(stream.name)
                json.dump(games, stream, ensure_ascii=False, separators=(",", ":"))
            tmp.chmod(CATALOG.stat().st_mode & 0o777)
        with db:
            db.executemany("""
                UPDATE OR IGNORE games SET game_label=?
                WHERE steam_id=? AND eshop_id=? AND game_label=?
            """, renamed)
            db.executemany("""
                INSERT OR IGNORE INTO games (steam_id, eshop_id, game_label)
                VALUES (:steamId, :eshopId, :gameLabel)
            """, games)
            if tmp:
                os.replace(tmp, CATALOG)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    return games


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="Preview changes without writing")
    modes.add_argument("--watch", action="store_true",
                       help="Check Wikidata every six hours and US prices every 15 minutes")
    args = parser.parse_args()
    if args.dry_run:
        sync(None, fetch(), dry_run=True)
        return
    with closing(sqlite3.connect(DATABASE, timeout=30)) as db:
        if not args.watch:
            sync(db, fetch())
            return
        next_catalog = 0
        while True:
            if time.monotonic() >= next_catalog:
                try:
                    sync(db, fetch())
                except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                    print(f"Wikidata unavailable, retrying next cycle: {exc}", file=sys.stderr)
                else:
                    next_catalog = time.monotonic() + 6 * 3600
            games = json.loads(CATALOG.read_text(encoding="utf-8"))
            prices.setup(db, games)
            prices.refresh(db, games)
            time.sleep(15 * 60)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        pass
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Catalog sync failed: {exc}")
