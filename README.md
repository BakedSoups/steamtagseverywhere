# Steam Tags Everywhere

## How it works

<a href="https://steamspy.com/"><img src="vendor/steamspy.png" alt="" width="30" align="absmiddle"> SteamSpy</a> supplies community tags for each Steam app ID. [Wikidata](https://www.wikidata.org/) connects that ID to the game’s Nintendo eShop listing. Together, they let you find Nintendo Switch games by Steam tag.

For example, *Stardew Valley* is Steam app `413150`. Wikidata links it to `stardew-valley-switch`, so searching for **Farming Sim** brings up the [Switch edition](https://www.nintendo.com/us/store/products/stardew-valley-switch/).

![Steam Tags Everywhere showing Stardew Valley, Hades, Hollow Knight and Celeste with Steam tags, review scores and Switch prices](docs/images/library.jpg)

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
3. Open a game to see all its tags, read Steam reviews or jump to the Nintendo eShop.

![Filtered list with Action and Co-op included, Horror excluded, at least 85% positive Steam reviews and at least 50% off on Switch](docs/images/results.jpg)

Click a tag on any card to filter by it. **Clear tags** keeps your search and slider settings. Move either slider back to zero to clear that requirement.

<details>
<summary>See the tag picker and game details</summary>

| Include or exclude tags | Open a game |
| --- | --- |
| ![Tag picker with Action and Co-op included and Horror excluded](docs/images/tags.png) | ![Stardew Valley details with its Steam app ID, store links and full tag list](docs/images/details.png) |

</details>

The library uses bundled Steam tags when SteamSpy votes are missing. Steam supplies review summaries and Nintendo supplies US Switch prices. Prices in the screenshots are examples. **Base** means only the regular price is known, and a dash means the price is unavailable.

## More options

- Press **/** to search by title, alias or Steam app ID.
- Run `python3 game_shelf.py --export SteamTagsEverywhere.html` to save a standalone copy with the current data.
- Use `--port` to change ports, `--no-browser` to skip opening the browser or `--db /path/to/games.sqlite3` to use another database.
- The [database tools](database/) are separate from the viewer. See [Building and refreshing the catalog](docs/maintenance.md) to create a database or update tags, reviews and prices.
