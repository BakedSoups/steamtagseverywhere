"""Refresh Switch prices and write a validated public catalog for the hosted app."""
import argparse
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import game_shelf
from . import CATALOG, DATABASE, prices
from .build import setup


def refresh(db, games):
    setup(db, games)
    slugs = {prices.switch_slug(g["eshopId"]) for g in games} - {None}
    known = db.execute("SELECT count(*) FROM switch_ids WHERE nsuid IS NOT NULL").fetchone()[0]
    started = int(time.time())
    with requests.Session() as session:
        retries = Retry(total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))
        session.mount("https://", HTTPAdapter(max_retries=retries))
        prices.refresh_switch(db, prices.StoreClient(session), slugs)
    fresh = db.execute("""SELECT count(*) FROM live_prices
                          WHERE store='switch' AND current_cents IS NOT NULL AND checked_at >= ?""",
                       (started,)).fetchone()[0]
    if not fresh or fresh < 0.9 * known:
        raise ValueError(f"Incomplete update: only {fresh} new US prices for {known} known listings")
    print(f"{fresh:,} current Switch prices")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    games = json.loads(CATALOG.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(DATABASE, timeout=30)) as db:
        refresh(db, games)
    data = game_shelf.catalog(DATABASE)
    args.output.write_bytes(data)


if __name__ == "__main__":
    main()
