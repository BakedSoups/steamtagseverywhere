"""Download a compact US Steam game catalog for the alternate store view."""
import argparse
import gzip
import json
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import DATA

API = "https://api.steampowered.com/"
OUTPUT = DATA / "steam.json.gz"


def encode_game(item):
    if (item.get("type") != 0 or not item.get("visible") or item.get("is_coming_soon")
            or not item.get("name", "").strip() or not item.get("appid")):
        return None
    app = int(item["appid"])
    option = item.get("best_purchase_option", {})
    price = None
    if item.get("is_free"):
        price = [0, 0]
    elif "final_price_in_cents" in option:
        final = int(option["final_price_in_cents"])
        original = int(option.get("original_price_in_cents", final))
        end = min((d["discount_end_date"] for d in option.get("active_discounts", [])
                   if d.get("discount_end_date")), default=None)
        price = [max(original, final), final, end]
    review = item.get("reviews", {}).get("summary_filtered")
    scores = [review.get("review_count", 0), review.get("percent_positive", 0),
              review.get("review_score_label", "")] if review else None
    shots = []
    for shot in item.get("screenshots", {}).get("all_ages_screenshots", []):
        path = shot.get("filename", "").partition("?")[0]
        if path.startswith("steam/apps/") and path.endswith(".jpg") and path not in shots:
            shots.append(path)
        if len(shots) == 3:
            break
    return [app, item["name"].strip(), item.get("tagids", []), price, scores, shots]


def get(session, service, **params):
    response = session.get(API + service + "/v1/", params=params, timeout=60)
    response.raise_for_status()
    return response.json()["response"]


def download(session, output, cache=None):
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    tags = get(session, "IStoreService/GetTagList", language="english")["tags"]
    names = {tag["tagid"]: tag["name"] for tag in tags}
    games = {}
    start = 0
    checked = int(time.time())
    while True:
        part = cache / f"{start}.json" if cache else None
        if part and part.exists():
            total, count, rows = json.loads(part.read_text())
            checked = min(checked, int(part.stat().st_mtime))
        else:
            request = {
                "query": {"start": start, "count": 1000, "sort": 2,
                          "filters": {"type_filters": {"include_games": True}}},
                "context": {"language": "english", "country_code": "US"},
                "data_request": {"include_reviews": True, "include_tag_count": 20,
                                 "include_screenshots": True},
            }
            before = time.monotonic()
            result = get(session, "IStoreQueryService/Query",
                         input_json=json.dumps(request, separators=(",", ":")))
            total = result["metadata"]["total_matching_records"]
            count = result["metadata"]["count"]
            if not count or result["metadata"].get("start", 0) != start or not result["store_items"]:
                raise ValueError(f"Invalid Steam page at {start}")
            rows = [row for item in result["store_items"] if (row := encode_game(item))]
            if part:
                part.write_text(json.dumps([total, count, rows]))
            time.sleep(max(0, 1 - (time.monotonic() - before)))
        games.update((row[0], row) for row in rows)
        start += count
        if start % 10000 == 0 or start >= total or start == 1000:
            print(f"{start:,}/{total:,} listings, {len(games):,} released games", flush=True)
        if start >= total:
            break
    if len(games) < total / 2 or not names:
        raise ValueError("Incomplete Steam catalog")
    payload = {"checked": checked, "tags": names, "games": list(games.values())}
    temp = output.with_suffix(".tmp")
    with gzip.open(temp, "wt", encoding="utf-8", compresslevel=5) as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    temp.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Resume an interrupted download from this directory")
    args = parser.parse_args()
    with requests.Session() as session:
        session.mount(API, HTTPAdapter(max_retries=Retry(total=4, backoff_factor=2,
                                                         status_forcelist=(429, 500, 502, 503, 504))))
        download(session, OUTPUT, args.cache)
