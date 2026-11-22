from datetime import date

import pytest

from stay_demand_forecasting.calendar import IranCalendar, JalaliMonth, iran_weekday, to_jalali


@pytest.mark.parametrize(
    ("month", "start", "end"),
    [
        (JalaliMonth(1404, 9), date(2025, 11, 22), date(2025, 12, 21)),  # Azar 1404 (target)
        (JalaliMonth(1403, 9), date(2024, 11, 21), date(2024, 12, 20)),  # Azar 1403 (leap year shift)
        (JalaliMonth(1402, 9), date(2023, 11, 22), date(2023, 12, 21)),  # Azar 1402
        (JalaliMonth(1404, 8), date(2025, 10, 23), date(2025, 11, 21)),  # Aban 1404
    ],
)
def test_jalali_month_anchors(month: JalaliMonth, start: date, end: date) -> None:
    assert month.start == start
    assert month.end == end
    assert month.n_days == 30


def test_cutoff_is_aban_30() -> None:
    assert to_jalali(date(2025, 11, 21)) == (1404, 8, 30)


def test_month_navigation() -> None:
    assert JalaliMonth(1403, 12).next() == JalaliMonth(1404, 1)
    names = [m.name for m in JalaliMonth(1404, 7).range_to(JalaliMonth(1404, 9))]
    assert names == ["Mehr 1404", "Aban 1404", "Azar 1404"]
    assert JalaliMonth.of(date(2025, 12, 1)) == JalaliMonth(1404, 9)
    assert JalaliMonth(1404, 1).n_days == 31


def test_iran_weekday_starts_on_saturday() -> None:
    assert iran_weekday(date(2025, 11, 22)) == 0  # Saturday, 1 Azar 1404
    assert iran_weekday(date(2025, 11, 21)) == 6  # Friday


def test_official_holidays_and_special_days() -> None:
    cal = IranCalendar(date(2023, 11, 1), date(2025, 12, 31))
    # martyrdom of Fatima moves ~11 days a year
    for d in (date(2023, 12, 17), date(2024, 12, 5), date(2025, 11, 24)):
        assert cal.is_official_holiday(d)
    assert not cal.is_official_holiday(date(2025, 11, 23))
    feats = cal.features([date(2025, 11, 22), date(2025, 11, 23), date(2025, 12, 21)]).to_dicts()
    sat, sun, yalda = feats
    assert sat["is_bridge"] == 1 and sun["is_bridge"] == 1  # between Fri 21 Nov and Mon 24 Nov
    assert sun["next_day_off"] == 1
    assert yalda["is_yalda"] == 1 and yalda["jalali_day"] == 30


def test_holiday_distance_sees_past_the_end_of_the_span() -> None:
    # the calendar is built up to the end of the target month (30 Azar 1404 = 21 Dec 2025); the next
    # official holiday (13 Dey 1404) falls in the next Gregorian year and must still be found
    cal = IranCalendar(date(2025, 10, 1), date(2025, 12, 21))
    first, last = cal.features([date(2025, 11, 27), date(2025, 12, 21)]).to_dicts()
    assert first["days_to_holiday"] == 37 and first["days_since_holiday"] == 3  # 3 Jan 2026 / 24 Nov 2025
    assert last["days_to_holiday"] == 13
