import unittest

from guide.guide import LOCKED_TITLE, build_guide
from guide.schedule import EPOCH

HOUR = 3600
CHANNELS = [
    {"id": "news", "number": 101, "name": "News", "genre": "News"},
    {"id": "movies", "number": 301, "name": "Movies", "genre": "Movies"},
]
TEMPLATES = {
    "news": [{"title": "Headlines", "duration_min": 60, "rating": "TV-G", "genre": "News", "description": "d"}],
    "movies": [{"title": "Heist", "duration_min": 120, "rating": "TV-MA", "genre": "Movies", "description": "d"}],
}


def settings(**overrides):
    base = {"clock_format": "24h", "utc_offset_hours": 0, "max_rating": "TV-MA",
            "favorites": [], "favorites_only": False}
    base.update(overrides)
    return base


class BuildGuideTest(unittest.TestCase):
    def test_defaults_to_current_slot(self):
        now = EPOCH + 10 * HOUR + 17 * 60
        g = build_guide(CHANNELS, TEMPLATES, settings(), now)
        self.assertEqual(g["start"], EPOCH + 10 * HOUR)
        self.assertEqual(g["end"], g["start"] + 3 * HOUR)
        self.assertEqual(len(g["slots"]), 6)
        self.assertEqual(g["slots"][0]["label"], "10:00")
        self.assertEqual(g["now_label"], "10:17")

    def test_hours_clamped(self):
        g = build_guide(CHANNELS, TEMPLATES, settings(), EPOCH, hours=99)
        self.assertEqual(g["end"] - g["start"], 6 * HOUR)

    def test_airing_flag(self):
        now = EPOCH + 10 * HOUR + 5 * 60
        g = build_guide(CHANNELS, TEMPLATES, settings(), now)
        news = g["channels"][0]["programs"]
        self.assertTrue(news[0]["airing"])
        self.assertFalse(any(p["airing"] for p in news[1:]))

    def test_every_channel_shows_what_is_on_now(self):
        now = EPOCH + 11 * HOUR + 15 * 60  # movie started at 10:00
        g = build_guide(CHANNELS, TEMPLATES, settings(), now)
        for row in g["channels"]:
            self.assertTrue(row["programs"], row["id"])
            self.assertTrue(row["programs"][0]["airing"], row["id"])

    def test_labels_follow_settings(self):
        g = build_guide(CHANNELS, TEMPLATES, settings(clock_format="12h", utc_offset_hours=-5), EPOCH + 20 * HOUR)
        self.assertEqual(g["channels"][0]["programs"][0]["start_label"], "3:00 PM")

    def test_locked_program_is_redacted(self):
        g = build_guide(CHANNELS, TEMPLATES, settings(max_rating="TV-PG"), EPOCH)
        heist = g["channels"][1]["programs"][0]
        self.assertTrue(heist["locked"])
        self.assertEqual(heist["title"], LOCKED_TITLE)
        self.assertEqual(heist["description"], "")

    def test_unlocked_program_is_not_redacted(self):
        g = build_guide(CHANNELS, TEMPLATES, settings(), EPOCH)
        heist = g["channels"][1]["programs"][0]
        self.assertFalse(heist["locked"])
        self.assertEqual(heist["title"], "Heist")

    def test_favorites_only(self):
        g = build_guide(CHANNELS, TEMPLATES, settings(favorites=["movies"], favorites_only=True), EPOCH)
        self.assertEqual([c["id"] for c in g["channels"]], ["movies"])
        self.assertTrue(g["channels"][0]["favorite"])

    def test_favorites_marked_without_filter(self):
        g = build_guide(CHANNELS, TEMPLATES, settings(favorites=["movies"]), EPOCH)
        self.assertEqual([c["favorite"] for c in g["channels"]], [False, True])


if __name__ == "__main__":
    unittest.main()
