import json
import unittest
from unittest.mock import Mock

from database.screenshots import fetch_screenshots


class ScreenshotTests(unittest.TestCase):
    def test_first_three_distinct_all_ages_images_for_requested_apps(self):
        client = Mock()
        shots = [{"filename": f"steam/apps/42/ss_{i}.jpg?t={n}"}
                 for n, i in enumerate((1, 1, 2, 3, 4))]
        client.get.return_value.json.return_value = {"response": {"store_items": [
            {"id": 42, "screenshots": {"all_ages_screenshots": shots}},
            {"id": 43, "screenshots": {"mature_content_screenshots": shots}},
            {"id": 44},
            {"id": 99, "screenshots": {"all_ages_screenshots": shots}},
        ]}}
        self.assertEqual(fetch_screenshots(client, ("42", "43", "44")), {
            "42": [f"steam/apps/42/ss_{i}.jpg" for i in (1, 2, 3)]
        })
        query = json.loads(client.get.call_args.kwargs["params"]["input_json"])
        self.assertTrue(query["data_request"]["include_screenshots"])
