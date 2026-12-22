"""Refresh Steam screenshot paths for the optional gallery, without downloading images."""
import argparse
import json
import time
from itertools import batched

import requests

from . import CATALOG, SCREENSHOTS

URL = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/"


def fetch_screenshots(session, apps):
    query = {
        "ids": [{"appid": int(app)} for app in apps],
        "context": {"language": "english", "country_code": "US"},
        "data_request": {"include_screenshots": True},
    }
    response = session.get(URL, params={"input_json": json.dumps(query, separators=(",", ":"))},
                           timeout=30)
    response.raise_for_status()
    result = {}
    for item in response.json()["response"]["store_items"]:
        app = str(item["id"])
        if app not in apps:
            continue
        shots = item.get("screenshots", {}).get("all_ages_screenshots", [])
        paths = []
        for shot in shots:
            path = shot.get("filename", "").partition("?")[0]
            if path.startswith("steam/apps/") and path.endswith(".jpg") and path not in paths:
                paths.append(path)
            if len(paths) == 3:
                break
        if paths:
            result[app] = paths
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missing", action="store_true", help="Only fetch missing galleries")
    args = parser.parse_args()
    games = json.loads(CATALOG.read_text(encoding="utf-8"))
    galleries = json.loads(SCREENSHOTS.read_text(encoding="utf-8")) if SCREENSHOTS.exists() else {}
    apps = sorted({g["steamId"] for g in games if not args.missing or g["steamId"] not in galleries})
    with requests.Session() as session:
        for i, batch in enumerate(batched(apps, 100)):
            if i:
                time.sleep(1)
            galleries.update(fetch_screenshots(session, batch))
            print(f"{len(galleries):,} galleries, batch {i + 1}", flush=True)
    if not galleries:
        raise ValueError("No Steam screenshots returned")
    tmp = SCREENSHOTS.with_suffix(".tmp")
    tmp.write_text(json.dumps(galleries, separators=(",", ":")), encoding="utf-8")
    tmp.replace(SCREENSHOTS)


if __name__ == "__main__":
    main()
