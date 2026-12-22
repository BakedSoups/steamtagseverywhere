"""Refresh the library's bundled Steam review summaries."""
import argparse
import json
import time
from itertools import batched
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "store_reviews.json"
URL = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/"


def fetch_reviews(session, apps):
    query = {
        "ids": [{"appid": int(app)} for app in apps],
        "context": {"language": "english", "country_code": "US"},
        "data_request": {"include_reviews": True},
    }
    response = session.get(URL, params={"input_json": json.dumps(query, separators=(",", ":"))},
                           timeout=30)
    response.raise_for_status()
    reviews = {}
    for item in response.json()["response"]["store_items"]:
        app = str(item["id"])
        summary = item.get("reviews", {}).get("summary_filtered")
        if app not in apps or not summary:
            continue
        reviews[app] = {
            "count": summary.get("review_count", 0),
            "positive": summary.get("percent_positive", 0),
            "label": summary.get("review_score_label", ""),
        }
    return reviews


def fetch_spy_reviews(session, app):
    """SteamSpy retains votes for some games that no longer have a store page."""
    response = session.get("https://steamspy.com/api.php",
                           params={"request": "appdetails", "appid": app}, timeout=30)
    response.raise_for_status()
    data = response.json()
    if str(data.get("appid")) != app:
        return None
    count = data["positive"] + data["negative"]
    if not count:
        return None
    return {
        "count": count,
        "positive": 100 * data["positive"] // count,
        "label": "Via SteamSpy",
        "source": "steamspy",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missing", action="store_true", help="Only fetch missing summaries")
    args = parser.parse_args()
    games = json.loads((HERE / "games.json").read_text(encoding="utf-8"))
    apps = sorted({g["steamId"] for g in games})
    reviews = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    if args.missing:
        apps = [app for app in apps if app not in reviews]
    with requests.Session() as session:
        missing = []
        for i, batch in enumerate(batched(apps, 100)):
            if i:
                time.sleep(1)
            summaries = fetch_reviews(session, batch)
            reviews.update(summaries)
            missing.extend(app for app in batch if app not in summaries)
            print(f"{len(reviews):,} Steam summaries, batch {i + 1}", flush=True)
        for app in missing:
            time.sleep(1.1)
            try:
                summary = fetch_spy_reviews(session, app)
            except (requests.RequestException, ValueError, KeyError) as exc:
                print(f"Steam reviews unavailable for {app} ({type(exc).__name__})")
                continue
            if summary is not None:
                reviews[app] = summary
    if not reviews:
        raise ValueError("No Steam reviews returned")
    tmp = OUTPUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(reviews, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUTPUT)
    print(f"Saved {len(reviews):,} Steam summaries")


if __name__ == "__main__":
    main()
