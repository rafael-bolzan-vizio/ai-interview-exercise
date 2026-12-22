import unittest

from guide.schedule import EPOCH, is_airing, load_channels, load_templates, programs_in_window

HOUR = 3600
TEMPLATE = [
    {"title": "A", "duration_min": 60, "rating": "TV-G", "genre": "News", "description": ""},
    {"title": "B", "duration_min": 30, "rating": "TV-G", "genre": "News", "description": ""},
    {"title": "C", "duration_min": 90, "rating": "TV-G", "genre": "News", "description": ""},
]  # 3h cycle


class ProgramsInWindowTest(unittest.TestCase):
    def test_window_aligned_with_cycle(self):
        programs = programs_in_window(TEMPLATE, EPOCH, EPOCH + 3 * HOUR)
        self.assertEqual([p["title"] for p in programs], ["A", "B", "C"])
        self.assertEqual(programs[0]["start"], EPOCH)
        self.assertEqual(programs[-1]["end"], EPOCH + 3 * HOUR)

    def test_program_already_airing_at_window_start_is_included(self):
        start = EPOCH + 30 * 60  # halfway through "A"
        programs = programs_in_window(TEMPLATE, start, start + HOUR)
        self.assertEqual(programs[0]["title"], "A")
        self.assertEqual(programs[0]["start"], EPOCH)
        self.assertLess(programs[0]["start"], start)

    def test_program_ending_exactly_at_window_start_is_excluded(self):
        start = EPOCH + HOUR  # "A" ends here
        programs = programs_in_window(TEMPLATE, start, start + HOUR)
        self.assertNotIn("A", [p["title"] for p in programs])
        self.assertEqual(programs[0]["title"], "B")

    def test_program_starting_exactly_at_window_end_is_excluded(self):
        programs = programs_in_window(TEMPLATE, EPOCH, EPOCH + HOUR)
        self.assertEqual([p["title"] for p in programs], ["A"])

    def test_programs_are_contiguous_across_cycles(self):
        start = EPOCH + 10 * 24 * HOUR + 17 * 60
        programs = programs_in_window(TEMPLATE, start, start + 12 * HOUR)
        for prev, nxt in zip(programs, programs[1:]):
            self.assertEqual(prev["end"], nxt["start"])
        self.assertLessEqual(programs[0]["start"], start)
        self.assertGreaterEqual(programs[-1]["end"], start + 12 * HOUR)

    def test_program_crossing_midnight_utc(self):
        midnight = EPOCH + 24 * HOUR
        # 24h is a multiple of the 3h cycle, so "A" starts at midnight; window
        # from 23:30 must include "C" (22:30-00:00) and "A".
        programs = programs_in_window(TEMPLATE, midnight - 30 * 60, midnight + 30 * 60)
        self.assertEqual([p["title"] for p in programs], ["C", "A"])

    def test_empty_template_or_window(self):
        self.assertEqual(programs_in_window([], EPOCH, EPOCH + HOUR), [])
        self.assertEqual(programs_in_window(TEMPLATE, EPOCH, EPOCH), [])


class IsAiringTest(unittest.TestCase):
    def test_start_inclusive_end_exclusive(self):
        p = {"start": 100, "end": 200}
        self.assertTrue(is_airing(p, 100))
        self.assertTrue(is_airing(p, 199))
        self.assertFalse(is_airing(p, 200))
        self.assertFalse(is_airing(p, 99))


class DataFilesTest(unittest.TestCase):
    def test_every_channel_has_a_schedule(self):
        templates = load_templates()
        for channel in load_channels():
            self.assertTrue(templates.get(channel["id"]), channel["id"])

    def test_channels_sorted_by_number(self):
        numbers = [c["number"] for c in load_channels()]
        self.assertEqual(numbers, sorted(numbers))


if __name__ == "__main__":
    unittest.main()
