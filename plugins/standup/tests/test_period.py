import unittest
from datetime import datetime

import _path  # noqa: F401
from digest import period

WEDNESDAY = datetime(2026, 1, 14, 9, 30)


class TestPeriod(unittest.TestCase):
    def start(self, text, now=WEDNESDAY):
        return period.parse(text, now).start

    def test_default_starts_at_the_previous_workday(self):
        self.assertEqual(self.start(""), datetime(2026, 1, 13))
        for day in (17, 18, 19):  # Saturday, Sunday, Monday
            self.assertEqual(self.start("", datetime(2026, 1, day, 9)), datetime(2026, 1, 16))

    def test_named_periods(self):
        self.assertEqual(self.start("today"), datetime(2026, 1, 14))
        self.assertEqual(self.start("Week"), datetime(2026, 1, 7))
        self.assertEqual(self.start("3d"), datetime(2026, 1, 11))
        self.assertEqual(self.start("2026-01-02"), datetime(2026, 1, 2))

    def test_yesterday_ends_at_midnight(self):
        p = period.parse("yesterday", WEDNESDAY)
        self.assertTrue(p.contains(datetime(2026, 1, 13, 23, 59).timestamp()))
        self.assertFalse(p.contains(datetime(2026, 1, 14).timestamp()))

    def test_now_is_included(self):
        self.assertTrue(period.parse("", WEDNESDAY).contains(WEDNESDAY.timestamp()))

    def test_bad_periods(self):
        for text in ("soon", "0d", "2026-13-01", "2027-01-01"):
            with self.assertRaises(ValueError):
                period.parse(text, WEDNESDAY)


if __name__ == "__main__":
    unittest.main()
