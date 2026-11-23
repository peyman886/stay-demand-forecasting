"""The most important tests: features can never see searches logged after the origin."""

from datetime import date

import numpy as np
import polars as pl
import pytest

from conftest import LAST_LOG, MAX_LEAD, N_DAYS, START, make_builder, make_counts
from stay_demand_forecasting.cube import DateAxis, LeakageError, SearchCube
from stay_demand_forecasting.features import LabelBuilder


def test_tail_sums_match_brute_force(cube: SearchCube) -> None:
    counts = make_counts()
    view = cube.as_of(LAST_LOG)
    t = np.array([100, 200, 300])
    for lead in (0, 3, MAX_LEAD):
        expected = counts[:, t, lead:].sum(axis=2)
        np.testing.assert_array_equal(view.tail(t, np.full(3, lead)), expected)


def test_observed_is_sum_of_visible_cells(cube: SearchCube) -> None:
    counts = make_counts()
    origin = date(2024, 6, 1)
    view = cube.as_of(origin)
    o = cube.axis.index(origin)
    t = np.array([o + 1, o + 5])
    expected = np.stack([counts[:, ti, ti - o :].sum(axis=1) for ti in t], axis=1)
    np.testing.assert_array_equal(view.observed(t), expected)


def test_future_reads_raise(cube: SearchCube) -> None:
    view = cube.as_of(date(2024, 6, 1))
    o = view.origin_idx
    with pytest.raises(LeakageError):
        view.tail(np.array([o + 5]), np.array([2]))  # lead 2 of a check-in 5 days ahead → log in the future
    with pytest.raises(LeakageError):
        view.demand(np.array([o + 1]))
    with pytest.raises(LeakageError):
        cube.as_of(date(2025, 5, 1))  # after the last logged day


@pytest.mark.parametrize("candidates", [False, True], ids=["model", "candidate-groups"])
def test_snapshot_features_invariant_to_future_data(cube, cities, province_idx, candidates) -> None:
    """Replace every cell logged after the origin with random noise: features must not change."""
    origin = date(2025, 2, 10)
    o = cube.axis.index(origin)
    counts = make_counts()
    t = np.arange(N_DAYS)[:, None]
    lead = np.arange(MAX_LEAD + 1)[None, :]
    future = (t - lead) > o
    noisy = counts.copy()
    noisy[:, future] = np.random.default_rng(99).integers(0, 10_000, size=noisy[:, future].shape)
    other = SearchCube(noisy, cube.city_codes, DateAxis(START, N_DAYS), LAST_LOG)

    a = make_builder(cube, cities, province_idx, candidates).build(origin)
    b = make_builder(other, cities, province_idx, candidates).build(origin)
    assert a.columns == b.columns
    for col in a.columns:
        assert a[col].equals(b[col], null_equal=True) or np.allclose(
            a[col].to_numpy(), b[col].to_numpy(), equal_nan=True
        ), col


def test_labels_are_final_demand_and_null_after_cutoff(cube, cities, province_idx) -> None:
    origin = date(2025, 4, 25)
    frame = make_builder(cube, cities, province_idx).build(origin)
    labelled = LabelBuilder(cube).attach(frame, label_cutoff=LAST_LOG)
    known = labelled.filter(pl.col("checkin") <= LAST_LOG)
    assert known["y"].null_count() == 0
    assert (known["remaining"] >= 0).all()
    assert (
        labelled.filter(pl.col("checkin") > LAST_LOG)["y"].null_count()
        == labelled.filter(pl.col("checkin") > LAST_LOG).height
    )
    row = known.row(0, named=True)
    counts = make_counts()
    c = int(np.where(cube.city_codes == row["city_code"])[0][0])
    assert row["y"] == counts[c, cube.axis.index(row["checkin"])].sum()
