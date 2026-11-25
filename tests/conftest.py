"""Small synthetic fixtures (no real data needed for unit tests)."""

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl
import pytest

from stay_demand_forecasting.calendar import IranCalendar, same_jalali_day_last_year
from stay_demand_forecasting.candidate_features import (
    ActivityFeatures,
    CalendarExtraFeatures,
    CityProfileFeatures,
    CurveDriftFeatures,
    GeoFeatures,
    LastYearAlignFeatures,
    LeadMixFeatures,
    LongLevelFeatures,
    PaceFeatures,
)
from stay_demand_forecasting.cube import DateAxis, SearchCube
from stay_demand_forecasting.features import (
    AdditivePickupFeatures,
    CalendarFeatures,
    CompletionCurveFeatures,
    LevelFeatures,
    MarketFeatures,
    ObservedFeatures,
    SeasonalFeatures,
    SnapshotBuilder,
    StaticCityFeatures,
)

START = date(2024, 1, 1)
N_DAYS = 500
MAX_LEAD = 20
LAST_LOG = date(2025, 4, 30)


@pytest.fixture(scope="session")
def cities() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "city_code": [11, 22, 33, 44],
            "province_code": [1, 1, 2, 2],
            "lat": [36.0, 36.5, 27.0, 35.7],
            "long": [51.0, 52.0, 56.0, 51.4],
        }
    )


@pytest.fixture(scope="session")
def province_idx() -> np.ndarray:
    return np.array([0, 0, 1, 1])


def make_counts(seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    scale = np.array([200.0, 30.0, 5.0, 0.3])[:, None, None]
    decay = np.exp(-np.arange(MAX_LEAD + 1) / 5.0)[None, None, :]
    counts = rng.poisson(scale * decay, size=(4, N_DAYS, MAX_LEAD + 1)).astype(np.int32)
    # nothing can be logged after LAST_LOG: zero cells with log_date = t - L > LAST_LOG
    axis = DateAxis(START, N_DAYS)
    t = np.arange(N_DAYS)[:, None]
    lead = np.arange(MAX_LEAD + 1)[None, :]
    counts[:, (t - lead) > axis.index(LAST_LOG)] = 0
    return counts


@pytest.fixture(scope="session")
def cube() -> SearchCube:
    return SearchCube(make_counts(), np.array([11, 22, 33, 44]), DateAxis(START, N_DAYS), LAST_LOG)


def make_builder(
    cube: SearchCube, cities: pl.DataFrame, province_idx: np.ndarray, candidates: bool = False
) -> SnapshotBuilder:
    axis = cube.axis
    cal = IranCalendar(axis.start, axis.date(axis.size - 1)).features(axis.dates())
    builders = [
        ObservedFeatures(),
        CompletionCurveFeatures(province_idx, cal["dow"].to_numpy(), window=28, kappa=50.0),
        AdditivePickupFeatures(),
        LevelFeatures(),
        SeasonalFeatures(kappa=100.0),
        MarketFeatures(province_idx),
        CalendarFeatures(cal),
        StaticCityFeatures(cities, use_city_category=False),
    ]
    if candidates:  # the optional groups from the research review (features.extra_groups)
        jalali_ly = np.array([axis.index(d) for d in same_jalali_day_last_year(axis.dates())])
        builders += [
            LeadMixFeatures(),
            ActivityFeatures(MAX_LEAD, horizon_cap=10),
            PaceFeatures(province_idx),
            LongLevelFeatures(),
            CalendarExtraFeatures(cal),
            LastYearAlignFeatures(jalali_ly),
            GeoFeatures(cities),
            CurveDriftFeatures(province_idx, window=28, kappa=50.0),
            CityProfileFeatures(cal),
        ]
    return SnapshotBuilder(cube, builders, max_horizon=10)
