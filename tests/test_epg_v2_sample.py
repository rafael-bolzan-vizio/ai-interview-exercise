"""Guards the shape of the EPG v2 sample used by the Channel Categories feature brief.

The loader does not accept v2 yet; supporting it is part of docs/feature-channel-categories.md.
"""

import json
import unittest
from pathlib import Path

from guide.epg import parse_iso_utc

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "epg-v2.json"


class EpgV2SampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.epg = json.loads(SAMPLE.read_text())

    def test_header(self):
        self.assertEqual(self.epg["version"], 2)
        parse_iso_utc(self.epg["generated_at"])

    def test_categories(self):
        cats = self.epg["categories"]
        ids = [c["id"] for c in cats]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sorted(c["order"] for c in cats), list(range(1, len(cats) + 1)))
        self.assertTrue(all(c["name"] for c in cats))

    def test_every_channel_has_a_known_category(self):
        ids = {c["id"] for c in self.epg["categories"]}
        for ch in self.epg["channels"]:
            self.assertIn(ch["category"], ids, ch["id"])

    def test_every_category_has_channels(self):
        used = {ch["category"] for ch in self.epg["channels"]}
        self.assertEqual(used, {c["id"] for c in self.epg["categories"]})

    def test_v1_rules_still_hold(self):
        numbers = [c["number"] for c in self.epg["channels"]]
        self.assertEqual(numbers, sorted(numbers))
        self.assertEqual(len(set(numbers)), len(numbers))
        for ch in self.epg["channels"]:
            starts = [parse_iso_utc(p["start"]) for p in ch["programs"]]
            ends = [parse_iso_utc(p["end"]) for p in ch["programs"]]
            self.assertEqual(starts[1:], ends[:-1], ch["id"])
            self.assertEqual(ends[-1] - starts[0], 86400, ch["id"])
            self.assertEqual(len({p["id"] for p in ch["programs"]}), len(ch["programs"]), ch["id"])


if __name__ == "__main__":
    unittest.main()
