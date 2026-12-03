"""Working-day calendar built from an input holiday list (CLAUDE.md §3.2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

WEEKEND_START = 5  # Saturday; date.weekday() is Monday = 0


@dataclass(frozen=True)
class Calendar:
    holidays: frozenset[date]

    def is_working(self, day: date) -> bool:
        return day.weekday() < WEEKEND_START and day not in self.holidays

    def next_working(self, day: date) -> date:
        """`day` itself if it is a working day, otherwise the next one."""
        while not self.is_working(day):
            day += timedelta(days=1)
        return day

    def prev_working(self, day: date) -> date:
        """`day` itself if it is a working day, otherwise the previous one."""
        while not self.is_working(day):
            day -= timedelta(days=1)
        return day

    def add_working(self, day: date, n: int) -> date:
        """The date n working days after `day` (n >= 0); n = 0 rolls forward to a working day."""
        if n < 0:
            raise ValueError("add_working needs n >= 0")
        day = self.next_working(day)
        for _ in range(n):
            day = self.next_working(day + timedelta(days=1))
        return day
