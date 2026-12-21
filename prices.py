"""US Steam and Nintendo Switch prices. Run prices.py --help for usage."""

import argparse
import html
import json
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime
from decimal import Decimal
from itertools import batched

import requests

from main import DATABASE, ROOT, find_games, init_db

STEAM = "https://store.steampowered.com/api/appdetails"
NINTENDO = "https://api.ec.nintendo.com/v1/price"
PRODUCT = "https://www.nintendo.com/us/store/products/"


def setup(db, games):
    init_db(db)
    db.executescript("""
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
    with db:
        db.executemany(
            "INSERT OR IGNORE INTO games (steam_id, eshop_id, game_label) VALUES (?, ?, ?)",
            [(g["steamId"], g["eshopId"], g["gameLabel"]) for g in games],
        )


def switch_slug(eshop_id):
    slug = eshop_id.rstrip("/")
    if not slug.endswith(("-wii-u", "-3ds", "-switch-2")):
        return slug


def save_price(db, store, key, quote, now):
    # A confirmed unavailable listing clears the offer but keeps its last base price.
    base, current, end = quote if quote is not None else (None, None, None)
    db.execute("""
        INSERT INTO us_prices (store, store_id, base_cents, current_cents, sale_ends, checked_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (store, store_id) DO UPDATE SET
            base_cents = coalesce(excluded.base_cents, us_prices.base_cents),
            current_cents = excluded.current_cents,
            sale_ends = excluded.sale_ends,
            checked_at = excluded.checked_at
    """, (store, key, base, current, end, now))


def steam_quote(result):
    data = result.get("data") or {}
    if not result["success"]:
        return None
    price = data.get("price_overview")
    if not price:
        return (0, 0, None) if data.get("is_free") is True else None
    if price["currency"] != "USD":
        raise ValueError("Expected US Steam prices")
    return price["initial"], price["final"], None


def cents(price):
    if price["currency"] != "USD":
        raise ValueError("Expected US eShop prices")
    return int(Decimal(str(price["raw_value"])) * 100)


def switch_quote(item, now):
    if not item.get("regular_price") or item["sales_status"] not in ("onsale", "preorder"):
        return None
    base = cents(item["regular_price"])
    sale = item.get("discount_price")
    if sale:
        start = sale.get("start_datetime")
        end = sale.get("end_datetime")
        start = int(datetime.fromisoformat(start).timestamp()) if start else None
        end = int(datetime.fromisoformat(end).timestamp()) if end else None
        if (start is None or start <= now) and (end is None or now < end):
            return base, cents(sale), end
    return base, base, None


def product_id(page):
    # Ignore other games recommended further down the product page.
    links = re.findall(r'title_purchase_confirm\?title=(700[157]\d{10})\b', html.unescape(page))
    if len(set(links)) == 1:
        return links[0]
    if not links:
        ids = set(re.findall(r'"nsuid"\s*:\s*"?(700[157]\d{10})\b', page))
        if len(ids) == 1:
            return ids.pop()


class StoreClient:
    def __init__(self, session):
        self.session = session
        self.next_request = 0

    def get(self, url, **params):
        time.sleep(max(0, self.next_request - time.monotonic()))
        self.next_request = time.monotonic() + (1.6 if url == STEAM else 1)
        response = self.session.get(url, params=params, timeout=30)
        if response.status_code != 404 or not url.startswith(PRODUCT):
            response.raise_for_status()
        return response


def refresh_steam(db, client, ids):
    missing = []
    for batch in batched(sorted(ids), 100):
        results = client.get(STEAM, appids=",".join(batch), filters="price_overview", cc="us").json()
        now = int(time.time())
        with db:
            for app in batch:
                result = results[app]
                quote = steam_quote(result)
                if result["success"] and quote is None:
                    missing.append(app)
                else:
                    save_price(db, "steam", app, quote, now)

    # Multi-app requests omit is_free. Confirm free games individually, at most daily.
    recent = {row[0] for row in db.execute("""
        SELECT store_id FROM us_prices WHERE store='steam'
        AND (current_cents IS NULL OR base_cents=0) AND checked_at > unixepoch()-86400
    """)}
    for app in missing:
        if app in recent:
            continue
        result = client.get(STEAM, appids=app, filters="basic,price_overview", cc="us").json()[app]
        with db:
            save_price(db, "steam", app, steam_quote(result), int(time.time()))


def refresh_switch(db, client, slugs):
    resolved = dict(db.execute("""
        SELECT slug, nsuid FROM switch_ids WHERE nsuid IS NOT NULL OR checked_at > unixepoch()-86400
    """))
    # Check cached IDs first so new slug lookups don't delay existing price updates.
    pending = slugs - resolved.keys()
    for group in (sorted(slugs - pending), sorted(pending)):
        for batch in batched(group, 50):
            for slug in batch:
                if slug in resolved:
                    continue
                page = client.get(f"{PRODUCT}{slug}/")
                nsuid = product_id(page.text) if page.ok else None
                resolved[slug] = nsuid
                with db:
                    db.execute("INSERT OR REPLACE INTO switch_ids VALUES (?, ?, ?)",
                               (slug, nsuid, int(time.time())))
            ids = sorted({resolved[s] for s in batch if resolved[s]})
            if not ids:
                continue
            data = client.get(NINTENDO, country="US", lang="en", ids=",".join(ids)).json()
            if data["country"] != "US":
                raise ValueError("Unexpected eShop region")
            now = int(time.time())
            prices = {str(item["title_id"]): switch_quote(item, now) for item in data["prices"]}
            with db:
                for slug in batch:
                    if resolved[slug] in prices:
                        save_price(db, "switch", slug, prices[resolved[slug]], now)


def refresh(db, games):
    steam_ids = {g["steamId"] for g in games}
    slugs = {switch_slug(g["eshopId"]) for g in games} - {None}
    ok = True
    with requests.Session() as session:
        client = StoreClient(session)
        for store, update, ids in (("steam", refresh_steam, steam_ids), ("switch", refresh_switch, slugs)):
            try:
                update(db, client, ids)
            except (requests.RequestException, ValueError, KeyError, TypeError, sqlite3.IntegrityError) as exc:
                print(f"{store} refresh interrupted: {exc}", file=sys.stderr)
                ok = False
            available = db.execute("""
                SELECT count(*) FROM live_prices WHERE store=? AND current_cents IS NOT NULL
            """, (store,)).fetchone()[0]
            print(f"{store}  {available}/{len(ids)} US prices available", flush=True)
    return ok


def display(db, tags, deals):
    rows = find_games(db, tags) if tags else db.execute(
        "SELECT game_label, steam_id, eshop_id FROM listings"
    )
    prices = {(store, key): (base, current) for store, key, base, current in db.execute(
        "SELECT store, store_id, base_cents, current_cents FROM live_prices"
    )}

    def money(value):
        return "-" if value is None else f"${value / 100:.2f}"

    # Keep Steam-only games, avoiding duplicate rows for their Wii U or 3DS editions.
    ids = dict(db.execute("SELECT slug, nsuid FROM switch_ids"))
    listings = {}
    for label, app, eshop in rows:
        slug = switch_slug(eshop)
        titles = listings.setdefault(app, {})
        if slug or not titles:
            titles.pop(None, None)
            # Old and new URLs for one product may both appear in games.json.
            titles[ids.get(slug) or slug] = (label, app, slug)
    print("Game\tSteam base\tSteam now\tSwitch base\tSwitch now")
    for label, app, slug in sorted(
        (row for titles in listings.values() for row in titles.values()),
        key=lambda row: row[0].casefold(),
    ):
        steam = prices.get(("steam", app), (None, None))
        switch = prices.get(("switch", slug), (None, None))
        if deals and not any(c is not None and c < b for b, c in (steam, switch)):
            continue
        print(label, *map(money, steam + switch), sep="\t")


def main():
    parser = argparse.ArgumentParser(description="Refresh US prices for every game in games.json.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", type=int, metavar="MINUTES", help="Keep refreshing at this interval")
    mode.add_argument("--show", action="store_true", help="List cached prices without refreshing")
    mode.add_argument("--deals", action="store_true", help="Show cached discounts on either store")
    parser.add_argument("--tag", action="append", help="Filter --show or --deals by all supplied tags")
    args = parser.parse_args()
    if args.watch is not None and args.watch < 1:
        parser.error("--watch needs a positive number of minutes")
    if args.tag and not (args.show or args.deals):
        parser.error("use --tag with --show or --deals")

    games = json.loads((ROOT / "games.json").read_text(encoding="utf-8"))
    with closing(sqlite3.connect(DATABASE)) as db:
        setup(db, games)
        if args.show or args.deals:
            display(db, args.tag, args.deals)
            return
        while True:
            ok = refresh(db, games)
            if not args.watch:
                return 0 if ok else 1
            time.sleep(args.watch * 60)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
