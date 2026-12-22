"""Paths shared by the local viewer and the optional catalog tools."""
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
DATABASE = DATA / "games.sqlite3"
CATALOG = DATA / "games.json"
TAGS = DATA / "store_tags.json"
REVIEWS = DATA / "store_reviews.json"
SCREENSHOTS = DATA / "store_screenshots.json"
