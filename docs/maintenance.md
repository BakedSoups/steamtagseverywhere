# Maintaining Steam Tags Everywhere

[Back to the quick start](../README.md)

The local server binds to 127.0.0.1 and opens SQLite in read-only mode by default. Run the refresh tools separately when you want to update the data. The viewer checks for changes every minute.

## Publish the Vercel snapshot

The root `index.html` is a template. [vercel.json](../vercel.json) runs `python3 game_shelf.py --site dist` and publishes only `dist/`. The build embeds the styles, icons, scripts and Switch catalog. It also packages the Steam catalog, the offline download and the link preview.

To preview the build locally, run

```sh
python3 game_shelf.py --site dist
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist
```

Open [the preview](http://127.0.0.1:8765/) and click the blue tag to check the Steam catalog. Keep `database/data/steam.json.gz` and the icons in `docs/images/` in Git so a fresh checkout has all the build inputs.

To publish the current data to [tagshopper.com](https://tagshopper.com), run `vercel deploy --prod` from the linked repository root. Local database changes only reach the site when you deploy or publish a catalog update.

## Daily Switch prices

The [GitHub Actions workflow](../.github/workflows/refresh-catalog.yml) runs when the workflow file changes on `main` and daily at 10:17 UTC (2:17 AM PST or 3:17 AM PDT). To run it manually, open **Actions → Refresh Switch prices → Run workflow** on `main`.

The job checks US Nintendo eShop prices with `python -m database.publish`. It publishes only `catalog.json` on the `catalog-data` branch using the repository's built-in Actions token. If fewer than 90% of known listings have fresh prices, the job fails and leaves the previous feed in place.

The hosted page loads its bundled catalog first, then checks the [price feed](https://raw.githubusercontent.com/BakedSoups/steamtagseverywhere/catalog-data/catalog.json) on load and every 15 minutes while visible. Check **Last price check** at the bottom of the Switch catalog to verify the update. The Steam-only catalog, Wikidata matches, reviews, tags and downloadable HTML stay at their bundled versions until rebuilt.

## Build a database offline

Run commands from the repository root. The [database tools](../database/) keep their SQLite database and JSON snapshots in `database/data/`. The viewer opens `database/data/games.sqlite3` by default.

The included database is ready to use. To build a separate copy from the bundled game listings and tags, run the following commands with Python 3.10 or newer.

```sh
python3 -m database.build --db /tmp/steam-tags.sqlite3
python3 game_shelf.py --db /tmp/steam-tags.sqlite3
```

A new database starts without prices or Nintendo product IDs. The viewer reads review summaries from the bundled JSON. Running `python3 -m database.build` without `--db` initializes or updates the default database, preserving existing prices and SteamSpy votes. The network refresh tools below use that default database.

## Refresh the catalog and prices

The refresh tools need Python 3.12+ and Requests. Set them up in a virtual environment.

```sh
python3 -m venv venv
venv/bin/python -m pip install -r database/requirements.txt
venv/bin/python -m database.sync_catalog --dry-run
```

Run `venv/bin/python -m database.sync_catalog` to import the latest matches from [Wikidata](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service). The query pairs Steam application IDs (P1733) with eShop slugs (P8084). It preserves existing listings omitted by Wikidata. Review the preview before syncing if you have customized the catalog.

To check Wikidata every six hours and refresh US prices every 15 minutes, run `venv/bin/python -m database.sync_catalog --watch` in another terminal. Keep the UI running separately. The combined watcher includes price updates, so only run one watcher at a time.

The updaters modify the local JSON and database files. To keep the bundled snapshot unchanged, run updates in a separate copy of the project.

### Price, tag and review commands

| Command | Result |
| --- | --- |
| `venv/bin/python -m database.prices` | Refresh US prices for the full catalog once |
| `venv/bin/python -m database.prices --watch 15` | Refresh now, then wait 15 minutes after each run and repeat until Ctrl+C |
| `venv/bin/python -m database.prices --show` | List cached regular and current USD prices side by side |
| `venv/bin/python -m database.prices --deals` | List games discounted on either store |
| `venv/bin/python -m database.prices --deals --tag Action --tag "Local Co-Op"` | Require both tags and a discount |
| `venv/bin/python -m database.tags --all` | Fetch SteamSpy tags for the entire catalog, independently of prices |
| `venv/bin/python -m database.reviews` | Refresh Steam review summaries |
| `venv/bin/python -m database.reviews --missing` | Fetch summaries missing from the snapshot |
| `venv/bin/python -m database.screenshots` | Refresh up to three all-ages Steam screenshot paths per game in `store_screenshots.json` |
| `venv/bin/python -m database.screenshots --missing` | Look up screenshot paths for games missing from the snapshot |
| `venv/bin/python -m unittest` | Run the offline test suite |

The price CLI shows both stores. The viewer only displays Switch prices. The watch command runs in the foreground. Run a display command in another terminal while it refreshes. Changes are picked up at the next successful check. A dash means the price is unknown. Only confirmed free games or zero-priced offers show $0.00. Tag filters only include games whose tags have already been fetched.

## Steam tags

For games without SteamSpy votes the app uses a bundled snapshot of ordered Steam tags. This works in read-only mode. To persist those associations in SQLite, start the app with `--import-tags`. This adds a `steam_store_tags` table keyed by Steam ID and tag. It also fills missing votes from the bundled snapshot of [SteamSpy](https://steamspy.com/api.php?request=appdetails&appid=99810). It never overwrites existing SteamSpy vote counts. The viewer prefers SteamSpy tags when they are present. Running `venv/bin/python -m database.tags --all` will fetch SteamSpy data for the full `games.json` catalog. Its CLI only queries SteamSpy votes.

The bundled store tags use Steam's [store items](https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=%7B%22ids%22%3A%5B%7B%22appid%22%3A620%7D%5D%2C%22context%22%3A%7B%22language%22%3A%22english%22%2C%22country_code%22%3A%22US%22%7D%2C%22data_request%22%3A%7B%22include_tag_count%22%3A20%7D%7D) and [English tag list](https://api.steampowered.com/IStoreService/GetTagList/v1/?language=english).

## Steam reviews

The viewer reads `store_reviews.json` alongside the local database. Run `venv/bin/python -m database.reviews` to refresh the bundled summaries, or add `--missing` to fetch only new or unavailable entries. The updater uses the same environment as the price tools above. The library picks up the file on its next refresh.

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

The viewer embeds Anton and Barlow Condensed from [vendor/fonts](../vendor/fonts/), including their [SIL Open Font License](../vendor/fonts/OFL.txt), so headings work offline.

The HTML includes the Bootstrap styles, Bootstrap Icons and the SteamSpy and Wikidata logos from `vendor/`. The compiled stylesheet sits alongside its Sass source. The browser requests Steam cover art and the GitHub star count separately. Missing cover art leaves a dark placeholder. Gallery view uses the bundled screenshot paths to load images from Steam as you scroll. Both the local app and exported HTML need a connection to display new images.
