# Steam Tags Everywhere

## How it works

<a href="https://steamspy.com/"><img src="vendor/steamspy.png" alt="" width="30" align="absmiddle"> SteamSpy</a> supplies community tags for each Steam app ID. [Wikidata](https://www.wikidata.org/) connects that ID to the game’s Nintendo eShop listing. Together, they let you find Nintendo Switch games by Steam tag.

For example, *Stardew Valley* is Steam app `413150`. Wikidata links it to `stardew-valley-switch`, so searching for **Farming Sim** brings up the [Switch edition](https://www.nintendo.com/us/store/products/stardew-valley-switch/).

![Steam Tags Everywhere showing Stardew Valley, Hades, Hollow Knight and Celeste with Steam tags, review scores and Switch prices](docs/images/library.jpg)

## How the database is built and synced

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
