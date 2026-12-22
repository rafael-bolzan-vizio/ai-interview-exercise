import unittest

from guide.guide import LOCKED_TITLE, build_guide

HOUR = 3600
DAY = 86400
EPOCH = 1767571200  # 2026-01-05T00:00:00Z, a UTC midnight


def program(pid, title, offset_h, hours, rating):
    return {"id": pid, "title": title, "rating": rating, "genre": "x", "description": "d",
            "thumbnail": f"/thumbs/{pid}.png", "series_title": title, "season": 2, "episode": 4,
            "episode_title": "Ep", "year": 2024, "offset": offset_h * HOUR, "duration": hours * HOUR}


CHANNELS = [
    {"id": "news", "number": 101, "name": "News", "genre": "News",
     "programs": [program(f"n{h}", "Headlines", h, 1, "TV-G") for h in range(24)]},
    {"id": "movies", "number": 301, "name": "Movies", "genre": "Movies",
     "programs": [program(f"m{h}", "Heist", h, 2, "TV-MA") for h in range(0, 24, 2)]},
]


def settings(**overrides):
    base = {"clock_format": "24h", "utc_offset_hours": 0, "max_rating": "TV-MA"}
    base.update(overrides)
    return base


class BuildGuideTest(unittest.TestCase):
    def test_defaults_to_current_slot(self):
        now = EPOCH + 10 * HOUR + 17 * 60
        g = build_guide(CHANNELS, settings(), now)
        self.assertEqual(g["start"], EPOCH + 10 * HOUR)
        self.assertEqual(g["end"], g["start"] + 3 * HOUR)
        self.assertEqual(len(g["slots"]), 6)
        self.assertEqual(g["slots"][0]["label"], "10:00")
        self.assertEqual(g["now_label"], "10:17")

    def test_hours_clamped(self):
        g = build_guide(CHANNELS, settings(), EPOCH, hours=99)
        self.assertEqual(g["end"] - g["start"], 6 * HOUR)

    def test_airing_flag(self):
        now = EPOCH + 10 * HOUR + 5 * 60
        g = build_guide(CHANNELS, settings(), now)
        news = g["channels"][0]["programs"]
        self.assertTrue(news[0]["airing"])
        self.assertFalse(any(p["airing"] for p in news[1:]))

    def test_every_channel_shows_what_is_on_now(self):
        now = EPOCH + 11 * HOUR + 15 * 60  # movie started at 10:00
        g = build_guide(CHANNELS, settings(), now)
        for row in g["channels"]:
            self.assertTrue(row["programs"], row["id"])
            self.assertTrue(row["programs"][0]["airing"], row["id"])

    def test_labels_follow_settings(self):
        g = build_guide(CHANNELS, settings(clock_format="12h", utc_offset_hours=-5), EPOCH + 20 * HOUR)
        self.assertEqual(g["channels"][0]["programs"][0]["start_label"], "3:00 PM")

    def test_locked_program_is_redacted(self):
        g = build_guide(CHANNELS, settings(max_rating="TV-PG"), EPOCH)
        heist = g["channels"][1]["programs"][0]
        self.assertTrue(heist["locked"])
        self.assertEqual(heist["title"], LOCKED_TITLE)
        self.assertEqual(heist["description"], "")
        self.assertEqual(heist["thumbnail"], "")
        self.assertEqual(heist["series_title"], "")
        self.assertEqual((heist["season"], heist["episode"], heist["year"]), (0, 0, 0))

    def test_unlocked_program_is_not_redacted(self):
        g = build_guide(CHANNELS, settings(), EPOCH)
        heist = g["channels"][1]["programs"][0]
        self.assertFalse(heist["locked"])
        self.assertEqual(heist["title"], "Heist")
        self.assertEqual(heist["thumbnail"], "/thumbs/m0.png")
        self.assertEqual((heist["season"], heist["episode"], heist["episode_title"], heist["year"]), (2, 4, "Ep", 2024))


if __name__ == "__main__":
    unittest.main()
