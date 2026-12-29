"""Browse Switch prices and Steam tags locally, or export a portable HTML snapshot."""
import argparse
import base64
import json
import re
import shutil
import sqlite3
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from database import DATA, DATABASE, REVIEWS, SCREENSHOTS, TAGS

HERE = Path(__file__).resolve().parent
STEAM = DATA / "steam.json.gz"
DOWNLOAD = "SteamTagsEverywhere.html"

# Steam's ordered store tags have no vote counts. Keep SteamSpy votes separate.
BUNDLED_TAGS = json.loads(TAGS.read_text(encoding="utf-8"))


def catalog(path):
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8"))
    screenshots = json.loads(SCREENSHOTS.read_text(encoding="utf-8")) if SCREENSHOTS.exists() else {}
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
        item["screenshots"] = screenshots.get(app, [])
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


def page(data, *, snapshot=False, hosted=False):
    html = (HERE / "index.html").read_text()
    html = html.replace("{{mode}}", "hosted" if hosted else "snapshot" if snapshot else "live")
    for name in ["vendor/bootstrap.min.css", "vendor/icons.svg", "style.css", "shelf.js"]:
        html = html.replace("{{" + name + "}}", (HERE / name).read_text())
    for name in ("wikidata.png", "steamspy.png", "fonts/anton.woff2", "fonts/barlow-condensed.woff2"):
        asset = HERE / "vendor" / name
        encoded = base64.b64encode(asset.read_bytes()).decode("ascii")
        html = html.replace("{{" + asset.stem + "}}", encoded)
    html = html.replace("{{font_license}}", (HERE / "vendor/fonts/OFL.txt").read_text(encoding="utf-8"))
    steam = base64.b64encode(STEAM.read_bytes()) if snapshot and STEAM.exists() else b""
    return html.encode().replace(b"{{steam_data}}", steam).replace(b"{{catalog}}", data)


def build_site(directory, data):
    if not STEAM.is_file():
        raise FileNotFoundError("Run python -m database.steam before building the site")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.html").write_bytes(page(data, hosted=True))
    (directory / DOWNLOAD).write_bytes(page(data, snapshot=True))
    shutil.copyfile(STEAM, directory / STEAM.name)
    for name in ("social-preview.jpg", "tag-icon.png", "favicon.ico"):
        shutil.copyfile(HERE / "docs/images" / name, directory / name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, help="Path to games.sqlite3")
    exports = p.add_mutually_exclusive_group()
    exports.add_argument("--export", type=Path, help="Write standalone HTML and exit")
    exports.add_argument("--site", type=Path, help="Build hosted files in an output directory and exit")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--import-tags", action="store_true",
                   help="Add bundled tags to SQLite for apps without SteamSpy votes before starting")
    args = p.parse_args()
    db = args.db or DATABASE
    if not db.is_file():
        p.error(f"Missing {db}. Run python3 -m database.build or supply --db /path/to/games.sqlite3")
    if args.import_tags:
        from database.build import import_tags
        import_tags(db)
    if args.site:
        build_site(args.site, catalog(db))
        return
    if args.export:
        if args.export.resolve() == db.resolve():
            p.error("Choose an HTML output file separate from the database")
        args.export.write_bytes(page(catalog(db), snapshot=True))
        return

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = urlsplit(self.path).path
            if route in ("/steam.json.gz", "/favicon.ico", "/tag-icon.png"):
                asset = STEAM if route == "/steam.json.gz" else HERE / "docs/images" / route[1:]
                if not asset.is_file():
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", {".ico":"image/x-icon", ".png":"image/png", ".gz":"application/gzip"}[asset.suffix])
                self.send_header("Content-Length", str(asset.stat().st_size))
                self.end_headers()
                with asset.open("rb") as f:
                    shutil.copyfileobj(f, self.wfile)
                return
            if route not in ("/", "/catalog.json", "/" + DOWNLOAD):
                self.send_error(404)
                return
            try:
                body = catalog(db)
            except sqlite3.Error:
                self.send_error(503, "Catalog unavailable")
                return
            if route != "/catalog.json":
                body = page(body, snapshot=route == "/" + DOWNLOAD)
            self.send_response(200)
            self.send_header("Content-Type", ("application/json" if route == "/catalog.json" else "text/html") + "; charset=utf-8")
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
