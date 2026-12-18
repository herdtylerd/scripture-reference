import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from chapters import BOOKS, TOTAL_CHAPTERS, Chapter, chapter_for_date, parse_chapter, today_in_tz  # noqa: E402

ANCHOR = date(2026, 1, 1)


class TestSequence(unittest.TestCase):
    def test_total_is_239(self):
        self.assertEqual(TOTAL_CHAPTERS, 239)
        self.assertEqual(sum(n for _, n, _ in BOOKS), 239)

    def test_book_order_and_counts(self):
        expected = [("1 Nephi", 22), ("2 Nephi", 33), ("Jacob", 7), ("Enos", 1), ("Jarom", 1),
                    ("Omni", 1), ("Words of Mormon", 1), ("Mosiah", 29), ("Alma", 63),
                    ("Helaman", 16), ("3 Nephi", 30), ("4 Nephi", 1), ("Mormon", 9),
                    ("Ether", 15), ("Moroni", 10)]
        self.assertEqual([(b, n) for b, n, _ in BOOKS], expected)


class TestParse(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_chapter("Alma 32"), Chapter("Alma", 32))
        self.assertEqual(parse_chapter("  words of  mormon 1 "), Chapter("Words of Mormon", 1))
        self.assertEqual(parse_chapter("1 nephi 22"), Chapter("1 Nephi", 22))

    def test_invalid(self):
        for bad in ["Alma 64", "Alma 0", "Enos 2", "Genesis 1", "Alma", "", "32"]:
            with self.assertRaises(ValueError, msg=bad):
                parse_chapter(bad)


class TestChapterForDate(unittest.TestCase):
    def test_anchor_day(self):
        self.assertEqual(chapter_for_date(ANCHOR, ANCHOR, Chapter("Alma", 32)), Chapter("Alma", 32))

    def test_advance_within_book(self):
        self.assertEqual(chapter_for_date(date(2026, 1, 4), ANCHOR, Chapter("Alma", 32)), Chapter("Alma", 35))

    def test_advance_across_books(self):
        self.assertEqual(chapter_for_date(date(2026, 1, 2), ANCHOR, Chapter("1 Nephi", 22)), Chapter("2 Nephi", 1))
        self.assertEqual(chapter_for_date(date(2026, 1, 2), ANCHOR, Chapter("Enos", 1)), Chapter("Jarom", 1))
        self.assertEqual(chapter_for_date(date(2026, 1, 3), ANCHOR, Chapter("Enos", 1)), Chapter("Omni", 1))
        self.assertEqual(chapter_for_date(date(2026, 1, 4), ANCHOR, Chapter("Enos", 1)), Chapter("Words of Mormon", 1))
        self.assertEqual(chapter_for_date(date(2026, 1, 2), ANCHOR, Chapter("Words of Mormon", 1)), Chapter("Mosiah", 1))

    def test_wraparound(self):
        self.assertEqual(chapter_for_date(date(2026, 1, 2), ANCHOR, Chapter("Moroni", 10)), Chapter("1 Nephi", 1))

    def test_full_cycle(self):
        c = Chapter("Alma", 32)
        self.assertEqual(chapter_for_date(date(2026, 1, 1 + 0), ANCHOR, c), c)
        from datetime import timedelta
        self.assertEqual(chapter_for_date(ANCHOR + timedelta(days=239), ANCHOR, c), c)
        self.assertEqual(chapter_for_date(ANCHOR + timedelta(days=239 * 3 + 1), ANCHOR, c), Chapter("Alma", 33))

    def test_before_anchor(self):
        self.assertEqual(chapter_for_date(date(2025, 12, 31), ANCHOR, Chapter("1 Nephi", 1)), Chapter("Moroni", 10))
        self.assertEqual(chapter_for_date(date(2025, 12, 31), ANCHOR, Chapter("Alma", 32)), Chapter("Alma", 31))


class TestTimezone(unittest.TestCase):
    def utc(self, *a):
        return datetime(*a, tzinfo=timezone.utc)

    def test_not_utc_during_mdt(self):
        # 05:30 UTC on Mar 10 2026 is 23:30 on Mar 9 in Denver (MDT, UTC-6)
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 3, 10, 5, 30)), date(2026, 3, 9))
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 3, 10, 6, 0)), date(2026, 3, 10))

    def test_not_utc_during_mst(self):
        # MST is UTC-7
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 1, 15, 6, 59)), date(2026, 1, 14))
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 1, 15, 7, 0)), date(2026, 1, 15))

    def test_dst_transition_day(self):
        # DST starts 2026-03-08 at 02:00 local: 08:59 UTC is still Mar 8 01:59 MST; 09:00 UTC is 03:00 MDT
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 3, 8, 8, 59)), date(2026, 3, 8))
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 3, 8, 9, 0)), date(2026, 3, 8))
        self.assertEqual(today_in_tz("America/Denver", self.utc(2026, 3, 8, 6, 59)), date(2026, 3, 7))

    def test_chapter_changes_at_local_midnight(self):
        c = Chapter("Alma", 32)
        before = chapter_for_date(today_in_tz("America/Denver", self.utc(2026, 1, 2, 6, 59)), ANCHOR, c)
        after = chapter_for_date(today_in_tz("America/Denver", self.utc(2026, 1, 2, 7, 0)), ANCHOR, c)
        self.assertEqual(before, Chapter("Alma", 32))
        self.assertEqual(after, Chapter("Alma", 33))

    def test_naive_datetime_rejected(self):
        with self.assertRaises(ValueError):
            today_in_tz("America/Denver", datetime(2026, 1, 1))


class TestUrl(unittest.TestCase):
    def test_chapter_urls(self):
        self.assertEqual(Chapter("Alma", 32).url,
                         "https://www.churchofjesuschrist.org/study/scriptures/bofm/alma/32?lang=eng")
        self.assertIn("/bofm/w-of-m/1", Chapter("Words of Mormon", 1).url)
        self.assertIn("/bofm/1-ne/22", Chapter("1 Nephi", 22).url)


if __name__ == "__main__":
    unittest.main()
