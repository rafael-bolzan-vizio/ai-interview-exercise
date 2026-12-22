import unittest

EPOCH = 1767571200  # 2026-01-05T00:00:00Z, a UTC midnight
from guide.timefmt import floor_to_slot, format_time

HOUR = 3600


class FormatTimeTest(unittest.TestCase):
    def test_24h(self):
        self.assertEqual(format_time(EPOCH + 19 * HOUR + 30 * 60, 0, "24h"), "19:30")
        self.assertEqual(format_time(EPOCH, 0, "24h"), "00:00")

    def test_12h_afternoon(self):
        self.assertEqual(format_time(EPOCH + 19 * HOUR + 30 * 60, 0, "12h"), "7:30 PM")

    def test_12h_morning(self):
        self.assertEqual(format_time(EPOCH + 9 * HOUR, 0, "12h"), "9:00 AM")

    def test_12h_noon_and_midnight(self):
        self.assertEqual(format_time(EPOCH + 12 * HOUR + 30 * 60, 0, "12h"), "12:30 PM")
        self.assertEqual(format_time(EPOCH + 30 * 60, 0, "12h"), "12:30 AM")

    def test_utc_offset(self):
        self.assertEqual(format_time(EPOCH + 20 * HOUR, -8, "24h"), "12:00")
        self.assertEqual(format_time(EPOCH, 5.5, "24h"), "05:30")


class FloorToSlotTest(unittest.TestCase):
    def test_floor(self):
        self.assertEqual(floor_to_slot(EPOCH + 29 * 60 + 59), EPOCH)
        self.assertEqual(floor_to_slot(EPOCH + 30 * 60), EPOCH + 30 * 60)


if __name__ == "__main__":
    unittest.main()
