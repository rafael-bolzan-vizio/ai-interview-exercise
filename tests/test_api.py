import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

EPOCH = 1767571200  # 2026-01-05T00:00:00Z, a UTC midnight
from server import App, create_server

NOW = EPOCH + 400 * 86400 + 19 * 3600 + 10 * 60


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.settings_path = Path(cls.tmp.name) / "settings.json"
        cls.server = create_server(App(settings_path=cls.settings_path, clock=lambda: NOW, log_requests=False), port=0)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        self.settings_path.unlink(missing_ok=True)

    def request(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, res.headers.get("Content-Type"), res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type"), e.read()

    def get_json(self, path):
        status, _, body = self.request(path)
        return status, json.loads(body)

    def test_guide(self):
        status, g = self.get_json("/api/guide")
        self.assertEqual(status, 200)
        self.assertEqual(g["now"], NOW)
        self.assertEqual(len(g["channels"]), 12)
        self.assertEqual(len(g["slots"]), 6)

    def test_guide_custom_window(self):
        start = NOW - (NOW % 1800) + 3600
        status, g = self.get_json(f"/api/guide?start={start}&hours=2")
        self.assertEqual(status, 200)
        self.assertEqual(g["start"], start)
        self.assertEqual(len(g["slots"]), 4)

    def test_guide_bad_params(self):
        self.assertEqual(self.get_json("/api/guide?hours=abc")[0], 400)
        self.assertEqual(self.get_json(f"/api/guide?start={NOW + 30 * 86400}")[0], 400)

    def test_channels_without_programs(self):
        status, channels = self.get_json("/api/channels")
        self.assertEqual(status, 200)
        self.assertEqual(channels[0]["number"], 101)
        self.assertNotIn("programs", channels[0])

    def test_guide_programs_carry_contract_ids(self):
        _, g = self.get_json("/api/guide")
        self.assertTrue(all(p["id"] for c in g["channels"] for p in c["programs"]))

    def test_settings_roundtrip(self):
        status, _, _ = self.request("/api/settings", "PUT", {"clock_format": "24h", "utc_offset_hours": 2})
        self.assertEqual(status, 200)
        status, s = self.get_json("/api/settings")
        self.assertEqual(s["clock_format"], "24h")
        self.assertEqual(s["utc_offset_hours"], 2)

    def test_settings_partial_update_keeps_other_settings(self):
        self.request("/api/settings", "PUT", {"utc_offset_hours": 2, "max_rating": "TV-PG"})
        self.request("/api/settings", "PUT", {"clock_format": "24h"})
        _, s = self.get_json("/api/settings")
        self.assertEqual(s["utc_offset_hours"], 2)
        self.assertEqual(s["max_rating"], "TV-PG")

    def test_settings_validation_error(self):
        status, _, raw = self.request("/api/settings", "PUT", {"max_rating": "R"})
        self.assertEqual(status, 400)
        self.assertIn("max_rating", json.loads(raw)["error"])

    def test_settings_invalid_json(self):
        req = urllib.request.Request(self.base + "/api/settings", data=b"{oops", method="PUT")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)

    def test_parental_setting_applies_to_guide(self):
        self.request("/api/settings", "PUT", {"max_rating": "TV-PG"})
        _, g = self.get_json("/api/guide")
        programs = [p for c in g["channels"] for p in c["programs"]]
        mature = [p for p in programs if p["rating"] in ("TV-14", "TV-MA")]
        self.assertTrue(mature)
        self.assertTrue(all(p["locked"] for p in mature))

    def test_thumbnail_route(self):
        status, ctype, body = self.request("/thumbs/freeview-news-0000.png")
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "image/png")
        self.assertTrue(body.startswith(b"\x89PNG"))
        self.assertEqual(self.request("/thumbs/nope.png")[0], 404)
        self.assertEqual(self.request("/thumbs/freeview-news-0000.jpg")[0], 404)

    def test_guide_programs_carry_details(self):
        _, g = self.get_json("/api/guide")
        p = g["channels"][0]["programs"][0]
        for field in ("thumbnail", "series_title", "season", "episode", "episode_title", "year"):
            self.assertIn(field, p)
        self.assertTrue(p["thumbnail"].startswith("/thumbs/"))

    def test_static_files(self):
        status, ctype, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"FreeView", body)
        self.assertEqual(self.request("/app.js")[0], 200)

    def test_static_path_traversal_blocked(self):
        self.assertEqual(self.request("/../server.py")[0], 404)
        self.assertEqual(self.request("/%2e%2e/server.py")[0], 404)

    def test_unknown_api_route(self):
        self.assertEqual(self.get_json("/api/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
