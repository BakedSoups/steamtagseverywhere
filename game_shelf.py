"""Browse Switch prices and Steam tags locally, or export a portable HTML snapshot."""
import argparse
import base64
import json
import re
import sqlite3
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent


# Steam's ordered store tags have no vote counts. Keep SteamSpy votes separate.
BUNDLED_TAGS = json.loads((HERE / "store_tags.json").read_text(encoding="utf-8"))


def import_tags(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=15)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            apps = {app for app, in db.execute("""
                SELECT steam_id FROM games EXCEPT SELECT steam_id FROM steam_tags
            """)}
            db.execute("""
                CREATE TABLE IF NOT EXISTS steam_store_tags (
                    steam_id TEXT NOT NULL,
                    tag TEXT COLLATE NOCASE NOT NULL,
                    position INTEGER NOT NULL,
                    PRIMARY KEY (steam_id, tag)
                )
            """)
            for app in apps:
                tags = BUNDLED_TAGS.get(app)
                if not tags:
                    continue
                if isinstance(tags, dict):  # SteamSpy reports actual votes.
                    db.executemany(
                        "INSERT OR IGNORE INTO steam_tags (steam_id, tag, votes) VALUES (?, ?, ?)",
                        ((app, tag, votes) for tag, votes in tags.items())
                    )
                else:
                    db.executemany(
                        "INSERT OR IGNORE INTO steam_store_tags (steam_id, tag, position) VALUES (?, ?, ?)",
                        ((app, tag, pos) for pos, tag in enumerate(tags))
                    )
            db.execute("CREATE INDEX IF NOT EXISTS store_by_tag ON steam_store_tags(tag, steam_id)")
            print(f"Added {db.total_changes:,} Steam tag assignments")


def catalog(path):
    reviews = json.loads((HERE / "store_reviews.json").read_text(encoding="utf-8"))
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        games = {}
        for app, slug, label in db.execute("SELECT steam_id, eshop_id, game_label FROM games"):
            slug = slug.rstrip("/")
            item = games.setdefault(app, dict(id=app, names=[], slugs=[], tags=[], switch=[]))
            if label not in item["names"]:
                item["names"].append(label)
            if slug not in item["slugs"]:
                item["slugs"].append(slug)
        for app, tag in db.execute("SELECT steam_id, tag FROM steam_tags ORDER BY votes DESC"):
            if app in games:
                games[app]["tags"].append(tag)
        direct = {app for app, item in games.items() if item["tags"]}
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='steam_store_tags'").fetchone():
            for app, tag in db.execute("SELECT steam_id, tag FROM steam_store_tags ORDER BY position"):
                if app in games and app not in direct:
                    games[app]["tags"].append(tag)
        quotes = {key: [base, current, checked, end]
                  for key, base, current, checked, end in db.execute("""
                    SELECT store_id, base_cents, current_cents, checked_at, sale_ends
                    FROM live_prices WHERE store = 'switch'""")}
        ids = dict(db.execute("SELECT slug, nsuid FROM switch_ids"))
    def tag_key(tag):
        return re.sub(r"[- ]", "", tag.casefold())

    spellings = {"puzzleplatformer": "Puzzle-Platformer", "roguelike": "Roguelike"}
    for app, item in games.items():
        item["reviews"] = reviews.get(app)
        tags = item["tags"] or BUNDLED_TAGS.get(app, [])
        item["tags"] = list(dict.fromkeys(spellings.setdefault(tag_key(t), t) for t in tags))
        labels = [n for n in item["names"] if not re.fullmatch(r"Q[0-9]+", n)]
        fallback = re.sub(r"-(switch-2|switch|3ds|wii-u)$", "", item["slugs"][0])
        item["name"] = max(labels, key=len) if labels else fallback.replace("-", " ").title()
        seen = set()
        for slug in item["slugs"]:
            if slug.endswith(("-switch-2", "-3ds", "-wii-u")):
                continue
            key = ids.get(slug) or slug
            if key not in seen:
                item["switch"].append([slug, quotes.get(slug)])
                seen.add(key)
        item["switch"].sort(key=lambda x: x[1][1] if x[1] and x[1][1] is not None else float("inf"))
    # Regional Steam IDs can share a title and the exact same eShop listing.
    sources = {(g["name"], tuple(g["slugs"])): g for g in games.values() if g["reviews"]}
    for item in games.values():
        if item["reviews"] is None:
            source = sources.get((item["name"], tuple(item["slugs"])))
            if source:
                item["reviews"] = dict(source["reviews"], appId=source["id"])
                if not item["tags"]:
                    item["tags"] = source["tags"]
    data = json.dumps(list(games.values()), ensure_ascii=False, separators=(",", ":"))
    return data.replace("<", "\\u003c").encode()


def page(data):
    html = (HERE / "index.html").read_text()
    for name in ["vendor/bootstrap.min.css", "vendor/icons.svg", "style.css", "shelf.js"]:
        html = html.replace("{{" + name + "}}", (HERE / name).read_text())
    logo = base64.b64encode((HERE / "vendor/wikidata.png").read_bytes()).decode("ascii")
    html = html.replace("{{wikidata}}", logo)
    return html.encode().replace(b"{{catalog}}", data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, help="Path to games.sqlite3")
    p.add_argument("--export", type=Path, help="Write standalone HTML and exit")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--import-tags", action="store_true",
                   help="Add bundled tags to SQLite for apps without SteamSpy votes before starting")
    args = p.parse_args()
    roots = [Path.cwd(), HERE, HERE.parent, Path.home() / "code/pp/nin+steam"]
    db = args.db or next((r / "games.sqlite3" for r in roots if (r / "games.sqlite3").is_file()), None)
    if not db or not db.is_file():
        p.error("Supply --db /path/to/games.sqlite3")
    if args.import_tags:
        import_tags(db)
    if args.export:
        if args.export.resolve() == db.resolve():
            p.error("Choose an HTML output file separate from the database")
        args.export.write_bytes(page(catalog(db)))
        return

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = urlsplit(self.path).path
            if route not in ("/", "/catalog.json"):
                self.send_error(404)
                return
            try:
                body = catalog(db)
            except sqlite3.Error:
                self.send_error(503, "Catalog unavailable")
                return
            if route == "/":
                body = page(body)
            self.send_response(200)
            self.send_header("Content-Type", ("text/html" if route == "/" else "application/json") + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Steam Tags Everywhere  {url}  •  {db}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
