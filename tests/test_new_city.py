"""A city the pipeline has not met before: unknown to cities.csv, never trained on, or without any history (E11)."""

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from conftest import LAST_LOG, START, make_counts
from stay_demand_forecasting.backtest import SnapshotStore
from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.cube import DateAxis, SearchCube
from stay_demand_forecasting.data import CITY_SCHEMA, SEARCH_SCHEMA, UNKNOWN_CITY_MAX_SHARE, DataValidator, RawData
from stay_demand_forecasting.features import (
    LabelBuilder,
    LevelFeatures,
    ObservedFeatures,
    SnapshotBuilder,
    StaticCityFeatures,
)
from stay_demand_forecasting.models import LightGBMForecaster
from stay_demand_forecasting.pipeline import ForecastPipeline

CUTOFF = date(2025, 11, 21)
PARAMS = {"num_leaves": 7, "min_data_in_leaf": 5, "min_data_per_group": 5, "verbose": -1, "num_threads": 1}


def raw_with_unknown_city(unknown_searches: int) -> RawData:
    """Cities 11 and 22 with metadata, 100 searches a day each; city 99 is searched but not in cities.csv."""
    day = timedelta(days=1)
    rows = [(CUTOFF - (d + 1) * day, c, CUTOFF - d * day, 100) for d in range(30) for c in (11, 22)]
    rows.append((CUTOFF - 3 * day, 99, CUTOFF - 2 * day, unknown_searches))
    history = pl.DataFrame(rows, schema=SEARCH_SCHEMA, orient="row")
    evaluation = pl.DataFrame([(CUTOFF, 11, CUTOFF + day, 5)], schema=SEARCH_SCHEMA, orient="row")
    cities = pl.DataFrame([(11, 1, 36.0, 51.0), (22, 1, 36.5, 52.0)], schema=CITY_SCHEMA, orient="row")
    return RawData(history, evaluation, cities)


def check(raw: RawData, prefix: str) -> bool:
    report = DataValidator(CUTOFF, 59, date(2025, 11, 22), date(2025, 12, 21)).validate(raw)
    return next(c for c in report.checks if c.name.startswith(prefix)).passed


def test_a_few_unknown_cities_pass_validation_and_many_stop_it() -> None:
    total = 2 * 30 * 100 + 5
    few = int(UNKNOWN_CITY_MAX_SHARE * total / 2)  # half the allowed share
    assert check(raw_with_unknown_city(few), "searches of cities missing from cities.csv")
    assert not check(raw_with_unknown_city(10 * total), "searches of cities missing from cities.csv")


def test_pipeline_drops_searches_of_unknown_cities(caplog) -> None:
    p = ForecastPipeline(Settings.load())
    p.__dict__["raw"] = raw_with_unknown_city(30)  # the cached property, without reading the real files
    with caplog.at_level("WARNING"):
        cube = p.cube
    assert cube.n_cities == 2
    complete = np.arange(cube.axis.index(cube.last_log_date) + 1)
    assert cube.final_demand(complete).sum() == 2 * 30 * 100  # city 99 is gone, nothing else
    assert "missing from cities.csv" in caplog.text


@pytest.fixture(scope="module")
def stranger_store(cities) -> SnapshotStore:
    """Cities 11 and 22 as usual, 33 never trained on, 44 without a single search (a brand-new city)."""
    counts = make_counts()
    counts[3] = 0
    cube = SearchCube(counts, np.array([11, 22, 33, 44]), DateAxis(START, counts.shape[1]), LAST_LOG)
    builder = SnapshotBuilder(
        cube, [ObservedFeatures(), LevelFeatures(), StaticCityFeatures(cities, use_city_category=True)], 10
    )
    origins = [date(2025, 1, 1) + timedelta(days=3 * k) for k in range(27)]
    return SnapshotStore(LabelBuilder(cube).attach(builder.build_many(origins), label_cutoff=LAST_LOG))


def test_unseen_and_brand_new_cities_are_forecast(stranger_store: SnapshotStore) -> None:
    origin = date(2025, 3, 20)
    features = ["h", "obs_rel", "obs7_rel", "log_base", "lvl7_rel", "province", "lat", "lon", "city_id"]
    train = stranger_store.training_rows(origin).filter(pl.col("city_code").is_in([11, 22]))
    model = LightGBMForecaster(features, ["province", "city_id"], PARAMS | {"objective": "l1"}, 20, seed=1)
    model.fit(train)
    test = stranger_store.origin_rows(origin, origin + timedelta(days=10))
    pred = model.predict(test)
    assert np.isfinite(pred).all() and (pred >= test["obs"].to_numpy()).all()
    # a city id the model never saw takes the same branch as a missing id: the "other" side of every city split
    stranger = test["city_code"].to_numpy() == 33
    as_missing = model.predict(
        test.with_columns(city_id=pl.when(pl.col("city_code") == 33).then(None).otherwise(pl.col("city_id")))
    )
    np.testing.assert_allclose(pred[stranger], as_missing[stranger])
    # a city without history: base = 1, nothing on the books, so the forecast stays near zero
    new = test["city_code"].to_numpy() == 44
    assert (test.filter(pl.col("city_code") == 44)["base"] == 1.0).all()
    assert pred[new].max() < 5.0
