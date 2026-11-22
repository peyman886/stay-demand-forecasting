"""Jalali (Persian) calendar helpers and Iranian day-type features.

All internal computation is done on Gregorian ``datetime.date`` objects; Jalali values
are only derived attributes. Holiday dates come from the official Iranian calendar shipped
with ``python-holidays`` (lunar holidays move ~11 days per solar year).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

import holidays
import jdatetime
import numpy as np
import polars as pl

JALALI_MONTHS_EN = (
    "Farvardin",
    "Ordibehesht",
    "Khordad",
    "Tir",
    "Mordad",
    "Shahrivar",
    "Mehr",
    "Aban",
    "Azar",
    "Dey",
    "Bahman",
    "Esfand",
)
JALALI_MONTHS_FA = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)
_FRIDAY = 4  # Python weekday(): Monday=0 … Sunday=6


def to_jalali(d: date) -> tuple[int, int, int]:
    j = jdatetime.date.fromgregorian(date=d)
    return j.year, j.month, j.day


def iran_weekday(d: date) -> int:
    """Iranian week index: Saturday=0 … Friday=6."""
    return (d.weekday() + 2) % 7


@dataclass(frozen=True, order=True)
class JalaliMonth:
    """A Jalali calendar month and its Gregorian date span."""

    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise ValueError(f"invalid Jalali month: {self.month}")

    @classmethod
    def of(cls, d: date) -> JalaliMonth:
        y, m, _ = to_jalali(d)
        return cls(y, m)

    @property
    def start(self) -> date:
        return jdatetime.date(self.year, self.month, 1).togregorian()

    @property
    def end(self) -> date:
        return self.next().start - timedelta(days=1)

    @property
    def n_days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def name(self) -> str:
        return f"{JALALI_MONTHS_EN[self.month - 1]} {self.year}"

    @property
    def name_fa(self) -> str:
        return f"{JALALI_MONTHS_FA[self.month - 1]} {self.year}"

    def dates(self) -> list[date]:
        return [self.start + timedelta(days=i) for i in range(self.n_days)]

    def next(self) -> JalaliMonth:
        return JalaliMonth(self.year + self.month // 12, self.month % 12 + 1)

    def range_to(self, last: JalaliMonth) -> list[JalaliMonth]:
        months, cur = [], self
        while cur <= last:
            months.append(cur)
            cur = cur.next()
        return months


class IranCalendar:
    """Day-type information relevant for travel demand (weekend, official holidays, special nights).

    Only the *officially published* calendar is used: it is known in advance, hence safe to use
    for future check-in dates. Ad-hoc closures (pollution, energy saving) are deliberately absent.
    """

    def __init__(self, first: date, last: date) -> None:
        self._first, self._last = first - timedelta(days=10), last + timedelta(days=10)
        # one extra year on each side: days_to/since_holiday look up to 45 days past the span, so a date
        # in late Azar must still see the holidays of the next Gregorian year (13 Dey 1404 = 3 Jan 2026)
        years = range(self._first.year - 1, self._last.year + 2)
        self._holidays = holidays.country_holidays("IR", years=list(years))

    def is_official_holiday(self, d: date) -> bool:
        return d in self._holidays

    def is_off(self, d: date) -> bool:
        return d.weekday() == _FRIDAY or self.is_official_holiday(d)

    def holiday_name(self, d: date) -> str | None:
        return self._holidays.get(d)

    @cached_property
    def _off_days(self) -> np.ndarray:
        """Sorted ordinal days of official (non-Friday-only) holidays in the padded span."""
        return np.array(sorted(d.toordinal() for d in self._holidays), dtype=np.int64)

    def features(self, dates: list[date]) -> pl.DataFrame:
        """One row per date with calendar features (all known in advance)."""
        rows = [self._row(d) for d in dates]
        return pl.DataFrame(rows).with_columns(pl.col("date").cast(pl.Date))

    def _row(self, d: date) -> dict[str, object]:
        _, jm, jd = to_jalali(d)
        off = [self.is_off(d + timedelta(days=k)) for k in range(-2, 3)]
        ordinal = d.toordinal()
        hol = self._off_days
        nxt = hol[hol >= ordinal]
        prv = hol[hol <= ordinal]
        return {
            "date": d,
            "dow": iran_weekday(d),
            "jalali_month": jm,
            "jalali_day": jd,
            "is_holiday": int(self.is_official_holiday(d)),
            "is_off": int(off[2]),
            "next_day_off": int(off[3]),
            "prev_day_off": int(off[1]),
            "off_next3": int(sum(self.is_off(d + timedelta(days=k)) for k in range(3))),
            "is_bridge": int(not off[2] and (off[0] or off[1]) and (off[3] or off[4])),
            "days_to_holiday": int(min(nxt[0] - ordinal, 45)) if nxt.size else 45,
            "days_since_holiday": int(min(ordinal - prv[-1], 45)) if prv.size else 45,
            "is_yalda": int(jm == 9 and jd == 30),
            "is_nowruz": int(jm == 1 and jd <= 13),
        }
