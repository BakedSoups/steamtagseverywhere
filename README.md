# Steam Tags Everywhere

Search your Steam and Switch catalog locally with Python 3.10+ and a browser. The server binds to 127.0.0.1 and opens SQLite in read-only mode by default. No package installation is required.

The repository includes a SQLite snapshot. From the repository root, run

```sh
python3 game_shelf.py
```

Open http://127.0.0.1:8765 if the browser doesn't launch. Use --port to change the port or --no-browser to skip opening the browser. Stop with Ctrl+C.

The library reads the local database. Use `--db /path/to/games.sqlite3` for another copy. It checks the local database every minute. Keep the existing price updater running separately for fresh store prices. When only the regular price is known, the UI labels it Base. Missing prices appear as a dash. The library shows US Switch prices in USD. The sale filter and discount sort use Switch offers only.

Search titles, aliases or numeric Steam app IDs. Press / to focus search. Each card shows Steam review totals and the percentage of positive reviews, the Switch price and up to three Steam tags. Select a tag to toggle its filter. Open a game to find its full tag list, review summary, store links and price check times. Featured shows a curated selection of games first, followed by the rest alphabetically. The library covers games in your database. A dark placeholder appears while Steam cover art loads or if it is unavailable.

To create a separate HTML snapshot that can open without a server, run

```sh
python3 game_shelf.py --export SteamTagsEverywhere.html
```

The snapshot keeps the prices at export time. Re-export it to include changes. The viewer embeds its Bootstrap styles, Bootstrap Icons and Wikidata logo locally. The compiled stylesheet is included alongside its Sass source in `vendor/`.

## Price and review filters

Use the **Switch discount** slider to set the minimum percentage off the regular price. Set it to 1% for any discount or 0% for all prices. Use the **Steam reviews** slider to set the minimum percentage of positive reviews. At zero, the slider shows **Any** and includes games without reviews. Both filters work alongside title searches and tag filters.

## Steam reviews

The viewer reads `store_reviews.json` alongside the local database. Run `venv/bin/python reviews.py` to refresh the bundled summaries, or add `--missing` to fetch only new or unavailable entries. The updater uses the same environment as the price tools below. The library picks up the file on its next refresh.

The updater requests the overall review summary for each app from Steam. For games missing from the Steam store response, it checks SteamSpy for recorded positive and negative votes. The bundled [Super Bomberman R Online](https://steambase.io/games/super-bomberman-r-online/reviews) review totals and tags come from Steambase. When an app lacks a summary, the viewer can use another Steam release with the same title and identical eShop listings. Game details identify these sources. A missing summary displays “Reviews unavailable” and a confirmed zero count displays “No reviews yet”.

## How tag filtering works

The tag picker counts unique Steam apps across the full set of matching games before pagination. Choose **Include** to require a tag or **Exclude** to hide any game with that tag. For example, include Action and Co-op and exclude Horror to see co-op action games without the Horror tag. Selecting the opposite option switches the filter. Press the active option again or remove its chip to clear it. **Clear tags** keeps your title search and sale filter.

Clicking a tag on a game toggles inclusion. The tag picker shows active filters first, followed by tags in the current results. Searching within the picker only filters the choices.

For games without SteamSpy votes the app uses a bundled snapshot of ordered Steam tags. This works in read-only mode. To persist those associations in SQLite, start the app with --import-tags. This adds a steam_store_tags table keyed by Steam ID and tag. It also fills missing votes for 21 apps with data from [SteamSpy](https://steamspy.com/api.php?request=appdetails&appid=99810). It never overwrites existing SteamSpy vote counts. The viewer prefers SteamSpy tags when they are present. Running `python3 main.py --all` will fetch SteamSpy data for the full games.json catalog. Its CLI only queries SteamSpy votes.

The bundled store tags use Steam's [store items](https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=%7B%22ids%22%3A%5B%7B%22appid%22%3A620%7D%5D%2C%22context%22%3A%7B%22language%22%3A%22english%22%2C%22country_code%22%3A%22US%22%7D%2C%22data_request%22%3A%7B%22include_tag_count%22%3A20%7D%7D) and [English tag list](https://api.steampowered.com/IStoreService/GetTagList/v1/?language=english).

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

### Price and tag commands

| Command | Result |
| --- | --- |
| `venv/bin/python prices.py` | Refresh US prices for the full catalog once |
| `venv/bin/python prices.py --watch 15` | Refresh now, then wait 15 minutes after each run and repeat until Ctrl+C |
| `venv/bin/python prices.py --show` | List cached regular and current USD prices side by side |
| `venv/bin/python prices.py --deals` | List games discounted on either store |
| `venv/bin/python prices.py --deals --tag Action --tag "Local Co-Op"` | Require both tags and a discount |
| `venv/bin/python main.py --all` | Fetch SteamSpy tags for the entire catalog, independently of prices |
| `venv/bin/python -m unittest` | Run offline price tests |

The watch command runs in the foreground. Run a display command in another terminal while it refreshes. Changes are picked up at the next successful check. A dash means the price is unknown. Only confirmed free games or zero-priced offers show $0.00. Tag filters only include games whose tags have already been fetched.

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
