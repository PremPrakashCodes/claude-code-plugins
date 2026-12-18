"""Turn a period such as ``week`` or ``3d`` into a start and end time."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

_DAYS_RE = re.compile(r"([1-9]\d{0,2})d")


@dataclass
class Period:
    start: datetime  # local time, included
    end: datetime  # local time, not included

    def contains(self, timestamp: float) -> bool:
        return self.start.timestamp() <= timestamp < self.end.timestamp()


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min)


def _previous_workday(day: date) -> date:
    day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def parse(text: str, now: datetime) -> Period:
    """Raises ValueError with a message for the user when ``text`` is not a period."""
    today = now.date()
    end = now + timedelta(seconds=1)  # includes what happened just now
    text = text.strip().lower()
    if not text:
        return Period(_midnight(_previous_workday(today)), end)
    if text == "today":
        return Period(_midnight(today), end)
    if text == "yesterday":
        return Period(_midnight(today - timedelta(days=1)), _midnight(today))
    if text == "week":
        text = "7d"
    days = _DAYS_RE.fullmatch(text)
    if days:
        return Period(_midnight(today - timedelta(days=int(days.group(1)))), end)
    try:
        start = _midnight(datetime.strptime(text, "%Y-%m-%d").date())
    except ValueError:
        raise ValueError(
            f"unknown period {text!r}: use today, yesterday, week, 3d, or a date like 2026-01-31"
        ) from None
    if start > now:
        raise ValueError(f"{text} is in the future")
    return Period(start, end)
