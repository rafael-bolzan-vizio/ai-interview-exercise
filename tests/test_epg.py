import json
import tempfile
import unittest
from pathlib import Path

from guide.epg import DAY, ContractError, is_airing, load_epg, parse_iso_utc, programs_in_window

HOUR = 3600
DAY0 = parse_iso_utc("2026-01-05T00:00:00Z")


def program(pid, start_h, end_h, **extra):
    base = {"id": pid, "title": pid.upper(), "rating": "TV-G", "genre": "News", "description": "d",
            "start": f"2026-01-05T{start_h:02d}:00:00Z", "end": f"2026-01-0{5 + end_h // 24}T{end_h % 24:02d}:00:00Z"}
    base.update(extra)
    return base


def channel(cid="news", programs=None, **extra):
    base = {"id": cid, "number": 101, "name": "News", "genre": "News", "logo": "", "language": "en",
            "programs": programs if programs is not None else [program("a", 0, 12), program("b", 12, 24)]}
    base.update(extra)
    return base


def contract(*channels, **extra):
    base = {"version": 1, "generated_at": "2026-01-05T00:00:00Z", "channels": list(channels) or [channel()]}
    base.update(extra)
    return base


class LoadEpgTest(unittest.TestCase):
    def load(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "epg.json"
            path.write_text(json.dumps(data) if not isinstance(data, str) else data)
            return load_epg(path)

    def test_shipped_contract_is_valid(self):
        epg = load_epg()
        self.assertEqual(len(epg["channels"]), 12)
        numbers = [c["number"] for c in epg["channels"]]
        self.assertEqual(numbers, sorted(numbers))

    def test_programs_get_offsets(self):
        epg = self.load(contract())
        a, b = epg["channels"][0]["programs"]
        self.assertEqual((a["offset"], a["duration"]), (0, 12 * HOUR))
        self.assertEqual((b["offset"], b["duration"]), (12 * HOUR, 12 * HOUR))
        self.assertEqual(epg["day_start"], DAY0)

    def test_detail_fields_default_when_missing(self):
        epg = self.load(contract())
        a = epg["channels"][0]["programs"][0]
        self.assertEqual((a["thumbnail"], a["series_title"], a["season"], a["episode"], a["episode_title"], a["year"]),
                         ("", "", 0, 0, "", 0))

    def test_detail_fields_are_kept(self):
        prog = program("a", 0, 24, thumbnail="/thumbs/a.png", series_title="A", season=3, episode=7, episode_title="X", year=2022)
        a = self.load(contract(channel(programs=[prog])))["channels"][0]["programs"][0]
        self.assertEqual((a["season"], a["episode"], a["episode_title"], a["year"]), (3, 7, "X", 2022))
        window = programs_in_window(self.load(contract(channel(programs=[prog])))["channels"][0], DAY0, DAY0 + HOUR)
        self.assertEqual(window[0]["thumbnail"], "/thumbs/a.png")

    def test_channels_sorted_by_number(self):
        epg = self.load(contract(channel("b", number=202), channel("a", number=101)))
        self.assertEqual([c["id"] for c in epg["channels"]], ["a", "b"])

    def test_rejects_invalid_contracts(self):
        bad = {
            "unsupported version": contract(version=2),
            "no channels": contract(channels=[]),
            "bad timestamp": contract(generated_at="yesterday"),
            "not json": "{nope",
            "duplicate channel": contract(channel("x"), channel("x")),
            "missing channel field": contract({k: v for k, v in channel().items() if k != "number"}),
            "missing program field": contract(channel(programs=[{k: v for k, v in program("a", 0, 24).items() if k != "rating"}])),
            "end before start": contract(channel(programs=[program("a", 0, 24, end="2026-01-04T23:00:00Z")])),
            "gap": contract(channel(programs=[program("a", 0, 11), program("b", 12, 24)])),
            "overlap": contract(channel(programs=[program("a", 0, 13), program("b", 12, 24)])),
            "does not start at midnight": contract(channel(programs=[program("a", 1, 24)])),
            "does not cover the day": contract(channel(programs=[program("a", 0, 23)])),
            "no programs": contract(channel(programs=[])),
            "season not int": contract(channel(programs=[program("a", 0, 24, season="2")])),
            "season bool": contract(channel(programs=[program("a", 0, 24, season=True)])),
            "thumbnail not str": contract(channel(programs=[program("a", 0, 24, thumbnail=5)])),
        }
        for name, data in bad.items():
            with self.subTest(name), self.assertRaises(ContractError):
                self.load(data)


class ProgramsInWindowTest(unittest.TestCase):
    def setUp(self):
        self.channel = load_epg_from(contract(channel(programs=[program("a", 0, 1), program("b", 1, 2), program("c", 2, 24)])))

    def test_window_aligned(self):
        day = DAY0 + 40 * DAY
        programs = programs_in_window(self.channel, day, day + 3 * HOUR)
        self.assertEqual([p["id"] for p in programs], ["a", "b", "c"])
        self.assertEqual(programs[0]["start"], day)
        self.assertEqual(programs[2]["end"], day + DAY)

    def test_program_already_airing_at_window_start_is_included(self):
        day = DAY0 + 40 * DAY
        start = day + 30 * 60
        programs = programs_in_window(self.channel, start, start + HOUR)
        self.assertEqual(programs[0]["id"], "a")
        self.assertLess(programs[0]["start"], start)

    def test_program_ending_exactly_at_window_start_is_excluded(self):
        day = DAY0 + 40 * DAY
        programs = programs_in_window(self.channel, day + HOUR, day + 2 * HOUR)
        self.assertEqual([p["id"] for p in programs], ["b"])

    def test_program_starting_exactly_at_window_end_is_excluded(self):
        day = DAY0 + 40 * DAY
        programs = programs_in_window(self.channel, day, day + HOUR)
        self.assertEqual([p["id"] for p in programs], ["a"])

    def test_window_crossing_midnight_spans_two_days(self):
        midnight = DAY0 + 41 * DAY
        programs = programs_in_window(self.channel, midnight - 30 * 60, midnight + 30 * 60)
        self.assertEqual([p["id"] for p in programs], ["c", "a"])
        self.assertEqual(programs[0]["end"], midnight)
        self.assertEqual(programs[1]["start"], midnight)

    def test_contiguous_across_many_days(self):
        start = DAY0 + 400 * DAY + 17 * 60
        programs = programs_in_window(self.channel, start, start + 3 * DAY)
        for prev, nxt in zip(programs, programs[1:]):
            self.assertEqual(prev["end"], nxt["start"])
        self.assertLessEqual(programs[0]["start"], start)
        self.assertGreaterEqual(programs[-1]["end"], start + 3 * DAY)

    def test_empty_window(self):
        self.assertEqual(programs_in_window(self.channel, DAY0, DAY0), [])


class IsAiringTest(unittest.TestCase):
    def test_start_inclusive_end_exclusive(self):
        p = {"start": 100, "end": 200}
        self.assertTrue(is_airing(p, 100))
        self.assertTrue(is_airing(p, 199))
        self.assertFalse(is_airing(p, 200))
        self.assertFalse(is_airing(p, 99))


def load_epg_from(data):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "epg.json"
        path.write_text(json.dumps(data))
        return load_epg(path)["channels"][0]


if __name__ == "__main__":
    unittest.main()
