# Steam Tags Everywhere

## Did you know you can search Steam and Nintendo Switch games by the same tag?

This project is built around one Wikidata query that matches the Steam and Switch versions of a game.

```sparql
SELECT DISTINCT ?gameLabel ?steamId ?eshopId WHERE {
  ?game wdt:P1733 ?steamId ;
        wdt:P8084 ?eshopId .
  FILTER(REGEX(?eshopId, "-switch/?$"))
  SERVICE wikibase:label {
    bd:serviceParam wikibase:language "en".
  }
}
```

[Run this query on Wikidata](https://query.wikidata.org/#SELECT%20DISTINCT%20%3FgameLabel%20%3FsteamId%20%3FeshopId%20WHERE%20%7B%0A%20%20%3Fgame%20wdt%3AP1733%20%3FsteamId%20%3B%0A%20%20%20%20%20%20%20%20wdt%3AP8084%20%3FeshopId%20.%0A%20%20FILTER%28REGEX%28%3FeshopId%2C%20%22-switch%2F%3F%24%22%29%29%0A%20%20SERVICE%20wikibase%3Alabel%20%7B%0A%20%20%20%20bd%3AserviceParam%20wikibase%3Alanguage%20%22en%22.%0A%20%20%7D%0A%7D)

- `P1733` gives you the Steam app ID.
- `P8084` gives you the Nintendo eShop ID.
- `FILTER` keeps eShop listings ending in `-switch` or `-switch/`.

For example, Wikidata pairs *Stardew Valley*’s Steam ID `413150` with `stardew-valley-switch`. We use that Steam ID to get tags from [SteamSpy](https://steamspy.com/), so searching for **Farming Sim** finds the Switch version too.

[Browse the catalog](https://tagshopper.com) · [Update the hosted snapshot](docs/maintenance.md#publish-the-vercel-snapshot)

![Steam Tags Everywhere showing Stardew Valley, Hades, Hollow Knight and Celeste with Steam tags, review scores and Switch prices](docs/images/library.jpg)

## How the database is built and synced

The [daily GitHub Actions workflow](docs/maintenance.md#daily-switch-prices) refreshes US Switch prices and discounts for the hosted site. The diagram below shows how the local database and watcher work.

The repository includes a ready-to-use database. To rebuild it offline, run `python3 -m database.build`. It reads `games.json` and `store_tags.json` and preserves existing prices and SteamSpy votes.

```mermaid
flowchart TD
    wiki[Wikidata] -->|Every 6 hours| sync[Merge listings and titles]
    sync --> games[games.json]
    games --> build[database.build]
    tags[store_tags.json] --> build
    build --> db[(games.sqlite3)]
    sync --> db
    prices[Nintendo eShop + Steam] -->|US prices every 15 min| db
    spy[SteamSpy] -->|Manual tag refresh| db
    db -->|Games, tags and Switch prices| app[Local catalog]
    steam[Steam] -->|Manual refresh| reviews[store_reviews.json]
    steam -->|Manual refresh| shots[store_screenshots.json]
    reviews --> app
    shots --> app
```

After [setting up the refresh tools](docs/maintenance.md#refresh-the-catalog-and-prices), run `venv/bin/python -m database.sync_catalog --watch` for timed updates. The watcher keeps previous listings if they disappear from Wikidata. A fresh build gets its first prices when the price updater runs.

The open catalog checks local data every minute. Tags, reviews and screenshot links have [separate refresh commands](docs/maintenance.md#price-tag-and-review-commands). Exported HTML keeps the data it had when you created it.

## Run it

With Python 3.10 or newer, run one command from the project folder.

```sh
python3 game_shelf.py
```

The library opens at [localhost:8765](http://localhost:8765). The catalog comes with the project. You don’t need an API key or any extra Python packages. Press **Ctrl+C** to stop the server.

## Try a search

Looking for a co-op action game at half price or less? Here’s how to skip horror games, too.

1. Open **Tags**. Include **Action** and **Co-op**, then exclude **Horror**.
2. Set **Steam reviews** to **85%** and **Switch discount** to **50%**.
3. Open **Featured** and choose **Relevance** to put games with lots of reviews and a high percentage of positive ratings first.
4. Open a game to see all its tags, read Steam reviews or jump to the Nintendo eShop.

![Filtered list with Action and Co-op included, Horror excluded, at least 85% positive Steam reviews and at least 50% off on Switch](docs/images/results.jpg)

Click a tag on any card to filter by it. Open the game to see the full list. **Clear tags** keeps your other filters and search.

**Steam reviews** sets the minimum percentage of positive reviews. **Review count** lets you set a minimum, maximum or both. For example, enter `100` in **Min** and `500` in **Max** to see games with 100–500 reviews, including both endpoints. Leave a box empty for no limit.

**Relevance** gives each additional review less influence as the total grows. Unrated games appear last. The badge shows the share of positive Steam reviews in green at 70% or higher, amber at 40–69% and red below 40%.

<details>
<summary>See the tag picker and game details</summary>

| Include or exclude tags | Open a game |
| --- | --- |
| ![Tag picker with Action and Co-op included and Horror excluded](docs/images/tags.png) | ![Stardew Valley details with its Steam app ID, store links and full tag list](docs/images/details.png) |

</details>

## Browse Steam screenshots

The desktop catalog opens in a four-column grid. Choose the third view button, **Gallery**, to see up to three Steam screenshots beside each cover. Click a screenshot to enlarge it, use **←** and **→** to browse, and press **Esc** to return to your results.

![Gallery view showing Stardew Valley and Hades with three Steam screenshots per game](docs/images/gallery.jpg)

The library uses bundled Steam tags when SteamSpy votes are missing. Steam supplies review summaries and Nintendo supplies US Switch prices. Prices in the screenshots are examples. **Base** means only the regular price is known.

## More options

- Press **/** to search by title, alias or Steam app ID.
- Run `python3 game_shelf.py --export SteamTagsEverywhere.html` to save a standalone copy with the current data.
- Use `--port` to change ports, `--no-browser` to skip opening the browser or `--db /path/to/games.sqlite3` to use another database.
- The [database tools](database/) are separate from the viewer. See [Building and refreshing the catalog](docs/maintenance.md) to create a database or update tags, reviews and prices.
