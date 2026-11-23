"""Model-study variants: recursive rolling cube, next-day labels, per-bucket models, total target."""

from datetime import date, timedelta

import numpy as np
import polars as pl

from conftest import LAST_LOG, MAX_LEAD, N_DAYS, START, make_builder, make_counts
from stay_demand_forecasting.backtest import SnapshotStore
from stay_demand_forecasting.cube import DateAxis, SearchCube
from stay_demand_forecasting.features import LabelBuilder
from stay_demand_forecasting.models import HorizonBucketForecaster, LightGBMForecaster
from stay_demand_forecasting.recursive import RollingCube

ORIGIN = date(2025, 2, 10)
PARAMS = {"num_leaves": 7, "min_data_in_leaf": 5, "verbose": -1, "num_threads": 1, "objective": "l1"}


def test_rolling_cube_forgets_the_future_and_appends_one_day(cube) -> None:
    o = cube.axis.index(ORIGIN)
    counts = make_counts()
    t = np.arange(N_DAYS)[:, None]
    lead = np.arange(MAX_LEAD + 1)[None, :]
    noisy = counts.copy()
    noisy[:, (t - lead) > o] = 7_777  # anything logged after the origin
    other = SearchCube(noisy, cube.city_codes, DateAxis(START, N_DAYS), LAST_LOG)
    a, b = RollingCube(cube, ORIGIN), RollingCube(other, ORIGIN)
    np.testing.assert_array_equal(a._tail, b._tail)

    # append tomorrow's searches for check-in o + 3 (lead 2) of city 0
    before = a.as_of(ORIGIN).tail(np.array([o + 3]), np.array([3]))[0, 0]
    a.log_next_day(np.array([0]), np.array([o + 3]), np.array([5.0]))
    after = a.as_of(ORIGIN + timedelta(days=1)).tail(np.array([o + 3]), np.array([2]))[0, 0]
    assert after == before + 5.0


def test_next_day_label_is_the_count_logged_the_day_after_the_origin(cube, cities, province_idx) -> None:
    frame = make_builder(cube, cities, province_idx).build(ORIGIN)
    labelled = LabelBuilder(cube).attach_next_day(frame)
    row = labelled.filter(pl.col("h") == 4).row(0, named=True)
    c = int(np.flatnonzero(cube.city_codes == row["city_code"])[0])
    assert row["next_day"] == make_counts()[c, cube.axis.index(row["checkin"]), 3]


def _store(cube, cities, province_idx) -> SnapshotStore:
    builder = make_builder(cube, cities, province_idx)
    origins = [date(2025, 1, 1) + timedelta(days=3 * k) for k in range(27)]
    return SnapshotStore(LabelBuilder(cube).attach(builder.build_many(origins), label_cutoff=LAST_LOG)), builder


def test_bucket_models_route_rows_to_their_bucket(cube, cities, province_idx) -> None:
    store, builder = _store(cube, cities, province_idx)
    train = store.training_rows(date(2025, 3, 20))
    test = store.origin_rows(date(2025, 3, 20), date(2025, 4, 19))
    seen: list[set[int]] = []

    class Spy(LightGBMForecaster):
        def fit(self, rows):
            seen.append(set(rows["h"].to_list()))
            return super().fit(rows)

    model = HorizonBucketForecaster(lambda: Spy(builder.model_features, [], PARAMS, 10, seed=1), edges=(3, 6))
    pred = model.fit(train).predict(test)
    assert [max(s) for s in seen] == [3, 6, 10] and min(seen[1]) == 4
    assert (pred >= test["obs"].to_numpy()).all()


def test_total_target_never_below_observed(cube, cities, province_idx) -> None:
    store, builder = _store(cube, cities, province_idx)
    model = LightGBMForecaster(builder.model_features, [], PARAMS, 10, seed=1, target="total")
    test = store.origin_rows(date(2025, 3, 20), date(2025, 4, 19))
    pred = model.fit(store.training_rows(date(2025, 3, 20))).predict(test)
    assert (pred >= test["obs"].to_numpy()).all()


def test_scaled_target_is_a_share_of_base_and_raw_target_is_searches() -> None:
    """Normalising by base changes what a leaf means, not the loss: each form represents its own "constant" exactly."""
    rng = np.random.default_rng(0)
    base = rng.choice([2.0, 30.0, 2000.0], 300)
    frame = pl.DataFrame({"x": rng.normal(size=300), "base": base, "obs": np.full(300, 5.0)})
    share = frame.with_columns(remaining=0.5 * pl.col("base"))  # R is half a normal day in every city
    count = frame.with_columns(remaining=pl.lit(10.0))  # R is ten searches in every city
    scaled = LightGBMForecaster(["x"], [], PARAMS, 5, seed=1).fit(share).predict(share)
    raw = LightGBMForecaster(["x"], [], PARAMS, 5, seed=1, scaled=False).fit(count).predict(count)
    np.testing.assert_allclose(scaled, 5.0 + 0.5 * base)
    np.testing.assert_allclose(raw, 15.0)
