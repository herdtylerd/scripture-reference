"""Book of Mormon chapter sequence and the daily chapter calculation."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo

# (display name, number of chapters, URL slug on churchofjesuschrist.org)
BOOKS: list[tuple[str, int, str]] = [
    ("1 Nephi", 22, "1-ne"),
    ("2 Nephi", 33, "2-ne"),
    ("Jacob", 7, "jacob"),
    ("Enos", 1, "enos"),
    ("Jarom", 1, "jarom"),
    ("Omni", 1, "omni"),
    ("Words of Mormon", 1, "w-of-m"),
    ("Mosiah", 29, "mosiah"),
    ("Alma", 63, "alma"),
    ("Helaman", 16, "hel"),
    ("3 Nephi", 30, "3-ne"),
    ("4 Nephi", 1, "4-ne"),
    ("Mormon", 9, "morm"),
    ("Ether", 15, "ether"),
    ("Moroni", 10, "moro"),
]

TOTAL_CHAPTERS = sum(n for _, n, _ in BOOKS)  # 239


class Chapter(NamedTuple):
    book: str
    number: int

    def __str__(self) -> str:
        return f"{self.book} {self.number}"

    @property
    def url(self) -> str:
        slug = next(s for b, _, s in BOOKS if b == self.book)
        return f"https://www.churchofjesuschrist.org/study/scriptures/bofm/{slug}/{self.number}?lang=eng"


def _flat() -> list[Chapter]:
    return [Chapter(b, i) for b, n, _ in BOOKS for i in range(1, n + 1)]


_SEQUENCE = _flat()
_INDEX = {c: i for i, c in enumerate(_SEQUENCE)}


def parse_chapter(text: str) -> Chapter:
    """Parse e.g. 'Alma 32' (case-insensitive). Raises ValueError if invalid."""
    m = re.match(r"^\s*(.*\S)\s+(\d+)\s*$", text or "")
    if not m:
        raise ValueError(f"Cannot parse chapter {text!r}; expected e.g. 'Alma 32'")
    name = re.sub(r"\s+", " ", m.group(1)).lower()
    num = int(m.group(2))
    for book, count, _ in BOOKS:
        if book.lower() == name:
            if not 1 <= num <= count:
                raise ValueError(f"{book} has chapters 1-{count}, got {num}")
            return Chapter(book, num)
    raise ValueError(f"Unknown book in {text!r}")


def chapter_for_date(target: date, anchor_date: date, anchor_chapter: Chapter) -> Chapter:
    """Anchor chapter advanced by whole days since anchor_date, wrapping around."""
    days = (target - anchor_date).days
    return _SEQUENCE[(_INDEX[anchor_chapter] + days) % TOTAL_CHAPTERS]


def today_in_tz(tz_name: str, now: datetime | None = None) -> date:
    """Calendar date in the given IANA timezone (not UTC). `now` is for tests."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(ZoneInfo(tz_name)).date()
