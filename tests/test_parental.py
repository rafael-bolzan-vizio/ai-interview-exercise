import unittest

from guide.parental import is_locked


class ParentalTest(unittest.TestCase):
    def test_no_restriction(self):
        for rating in ["TV-Y", "TV-G", "TV-PG", "TV-14", "TV-MA"]:
            self.assertFalse(is_locked(rating, "TV-MA"), rating)

    def test_at_limit_is_allowed(self):
        self.assertFalse(is_locked("TV-14", "TV-14"))

    def test_kids_only(self):
        self.assertFalse(is_locked("TV-Y", "TV-Y"))
        self.assertTrue(is_locked("TV-G", "TV-Y"))

    def test_unknown_rating_is_locked(self):
        self.assertTrue(is_locked("NR", "TV-MA"))


if __name__ == "__main__":
    unittest.main()
