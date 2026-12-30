import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import game_shelf


class SiteTests(unittest.TestCase):
    def test_vercel_serves_compiled_site(self):
        config = json.loads((game_shelf.HERE / "vercel.json").read_text())
        self.assertEqual(config["outputDirectory"], "dist")
        self.assertIn("game_shelf.py --site dist", config["buildCommand"])
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / config["outputDirectory"]
            steam = Path(tmp) / "steam.json.gz"
            steam.write_bytes(gzip.compress(b'{"games":[]}'))
            with patch.object(game_shelf, "STEAM", steam):
                game_shelf.build_site(site, b'[{"name":"Example"}]')
            for filename, mode in (("index.html", "hosted"), (game_shelf.DOWNLOAD, "snapshot")):
                html = (site / filename).read_text()
                self.assertTrue(f'data-mode="{mode}"' in html)
                self.assertFalse("{{" in html)
                self.assertTrue('id="bi-tag-fill"' in html)
                self.assertTrue('[{"name":"Example"}]' in html)
            self.assertEqual((site / steam.name).read_bytes(), steam.read_bytes())
            for name in ("tag-icon.png", "favicon.ico", "social-preview.jpg"):
                self.assertGreater((site / name).stat().st_size, 0)
