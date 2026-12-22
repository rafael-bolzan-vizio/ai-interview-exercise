import json
import tempfile
import unittest
from pathlib import Path

from guide.settings import SettingsError, SettingsStore, default_settings, merge, validate

CHANNELS = {"freeview-news", "sports-zone", "movie-vault"}


class ValidateTest(unittest.TestCase):
    def test_valid_patch(self):
        patch = {"clock_format": "24h", "utc_offset_hours": -3.5, "max_rating": "TV-14",
                 "favorites": ["sports-zone"], "favorites_only": True}
        self.assertEqual(validate(patch, CHANNELS), patch)

    def test_favorites_deduplicated_in_order(self):
        clean = validate({"favorites": ["movie-vault", "sports-zone", "movie-vault"]}, CHANNELS)
        self.assertEqual(clean["favorites"], ["movie-vault", "sports-zone"])

    def test_rejects_invalid_values(self):
        bad = [
            {"clock_format": "13h"},
            {"utc_offset_hours": 15},
            {"utc_offset_hours": 1.25},
            {"utc_offset_hours": "3"},
            {"utc_offset_hours": True},
            {"max_rating": "R"},
            {"favorites": "sports-zone"},
            {"favorites": ["no-such-channel"]},
            {"favorites_only": "yes"},
            {"volume": 11},
        ]
        for patch in bad:
            with self.subTest(patch=patch), self.assertRaises(SettingsError):
                validate(patch, CHANNELS)

    def test_rejects_non_object(self):
        with self.assertRaises(SettingsError):
            validate(["clock_format"], CHANNELS)


class MergeTest(unittest.TestCase):
    def test_does_not_mutate_current(self):
        current = default_settings()
        merge(current, {"clock_format": "24h"})
        self.assertEqual(current["clock_format"], "12h")


class SettingsStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "settings.json"
        self.store = SettingsStore(self.path, CHANNELS)

    def tearDown(self):
        self.tmp.cleanup()

    def test_defaults_when_no_file(self):
        self.assertEqual(self.store.load(), default_settings())
        self.assertFalse(self.path.exists())

    def test_update_persists(self):
        self.store.update({"clock_format": "24h"})
        reloaded = SettingsStore(self.path, CHANNELS).load()
        self.assertEqual(reloaded["clock_format"], "24h")

    def test_invalid_update_does_not_write(self):
        with self.assertRaises(SettingsError):
            self.store.update({"max_rating": "R"})
        self.assertFalse(self.path.exists())

    def test_corrupt_file_falls_back_to_defaults(self):
        self.path.write_text("{not json")
        self.assertEqual(self.store.load(), default_settings())

    def test_file_is_valid_json(self):
        self.store.update({"favorites": ["movie-vault"]})
        self.assertEqual(json.loads(self.path.read_text())["favorites"], ["movie-vault"])


if __name__ == "__main__":
    unittest.main()
