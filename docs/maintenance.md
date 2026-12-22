# Maintaining Steam Tags Everywhere

[Back to the quick start](../README.md)

The local server binds to 127.0.0.1 and opens SQLite in read-only mode by default. Run the refresh tools separately when you want to update the data. The viewer checks for changes every minute.

## Refresh the catalog and prices

The refresh tools need Python 3.12+ and Requests. Set them up in a virtual environment.

```sh
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python sync_catalog.py --dry-run
```

Run `venv/bin/python sync_catalog.py` to import the latest matches from [Wikidata](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service). The query pairs Steam application IDs (P1733) with eShop slugs (P8084). It preserves existing listings omitted by Wikidata. Review the preview before syncing if you have customized the catalog.

To check Wikidata every six hours and refresh US prices every 15 minutes, run `venv/bin/python sync_catalog.py --watch` in another terminal. Keep the UI running separately. The combined watcher includes price updates, so only run one watcher at a time.

The updaters modify the local JSON and database files. To keep the bundled snapshot unchanged, run updates in a separate copy of the project.

### Price, tag and review commands

| Command | Result |
| --- | --- |
| `venv/bin/python prices.py` | Refresh US prices for the full catalog once |
| `venv/bin/python prices.py --watch 15` | Refresh now, then wait 15 minutes after each run and repeat until Ctrl+C |
| `venv/bin/python prices.py --show` | List cached regular and current USD prices side by side |
| `venv/bin/python prices.py --deals` | List games discounted on either store |
| `venv/bin/python prices.py --deals --tag Action --tag "Local Co-Op"` | Require both tags and a discount |
| `venv/bin/python main.py --all` | Fetch SteamSpy tags for the entire catalog, independently of prices |
| `venv/bin/python reviews.py` | Refresh Steam review summaries |
| `venv/bin/python reviews.py --missing` | Fetch summaries missing from the snapshot |
| `venv/bin/python -m unittest` | Run the offline test suite |

The watch command runs in the foreground. Run a display command in another terminal while it refreshes. Changes are picked up at the next successful check. A dash means the price is unknown. Only confirmed free games or zero-priced offers show $0.00. Tag filters only include games whose tags have already been fetched.

## Steam tags

For games without SteamSpy votes the app uses a bundled snapshot of ordered Steam tags. This works in read-only mode. To persist those associations in SQLite, start the app with `--import-tags`. This adds a `steam_store_tags` table keyed by Steam ID and tag. It also fills missing votes for 21 apps with data from [SteamSpy](https://steamspy.com/api.php?request=appdetails&appid=99810). It never overwrites existing SteamSpy vote counts. The viewer prefers SteamSpy tags when they are present. Running `venv/bin/python main.py --all` will fetch SteamSpy data for the full `games.json` catalog. Its CLI only queries SteamSpy votes.

The bundled store tags use Steam's [store items](https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=%7B%22ids%22%3A%5B%7B%22appid%22%3A620%7D%5D%2C%22context%22%3A%7B%22language%22%3A%22english%22%2C%22country_code%22%3A%22US%22%7D%2C%22data_request%22%3A%7B%22include_tag_count%22%3A20%7D%7D) and [English tag list](https://api.steampowered.com/IStoreService/GetTagList/v1/?language=english).

## Steam reviews

The viewer reads `store_reviews.json` alongside the local database. Run `venv/bin/python reviews.py` to refresh the bundled summaries, or add `--missing` to fetch only new or unavailable entries. The updater uses the same environment as the price tools above. The library picks up the file on its next refresh.

The updater requests the overall review summary for each app from Steam. For games missing from the Steam store response, it checks SteamSpy for recorded positive and negative votes. The bundled [Super Bomberman R Online](https://steambase.io/games/super-bomberman-r-online/reviews) review totals and tags come from Steambase. When an app lacks a summary, the viewer can use another Steam release with the same title and identical eShop listings. Game details identify these sources. A missing summary displays “Reviews unavailable” and a confirmed zero count displays “No reviews yet”.

## Data in games.sqlite3

- `games` keeps the original Steam IDs, eShop slugs and game labels. A Steam app can have several listings.
- `steam_tags` stores each app's SteamSpy tags and vote counts.
- `switch_ids` caches US Switch product IDs from [Nintendo product pages](https://www.nintendo.com/us/store/products/fullblast-switch/). Missing IDs are retried after a day. Wii U, 3DS and Switch 2 slugs are excluded from Switch pricing.
- `us_prices` keeps the last known base price and latest offer in integer US cents. Steam keys are app IDs and Switch keys are eShop slugs without trailing slashes. Times are Unix seconds in UTC.
- Use the `live_prices` view for display. It drops current prices after 24 hours without a successful check. It reverts an ended Nintendo sale to the regular price before then. Steam's price response has no sale end time, so refresh to check whether a sale is still active.

The price sources are [Steam app details](https://store.steampowered.com/api/appdetails?appids=429220&filters=price_overview&cc=us) and [Nintendo eShop US prices](https://api.ec.nintendo.com/v1/price?country=US&lang=en&ids=70010000010103). The first run on an empty database also needs to resolve Nintendo product IDs and check for free Steam games. Updates are committed in batches so completed work survives interruptions.

To check price coverage in SQLite, run

```sql
SELECT store, count(base_cents) AS base_prices, count(current_cents) AS fresh_prices,
       sum(current_cents < base_cents) AS deals,
       datetime(max(checked_at), 'unixepoch') AS last_checked_utc
FROM live_prices
GROUP BY store;
```

## Viewer assets

The HTML includes the Bootstrap styles, Bootstrap Icons and Wikidata logo from `vendor/`. The compiled stylesheet sits alongside its Sass source. The browser requests Steam cover art and the GitHub star count separately. Missing cover art leaves a dark placeholder.
