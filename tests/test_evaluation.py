"""Business view of the backtest (E12): level vs shape, high-demand nights, identities of WAPE and bias."""

import numpy as np
import polars as pl
import pytest

from stay_demand_forecasting.backtest import Fold
from stay_demand_forecasting.calendar import JalaliMonth
from stay_demand_forecasting.evaluation import BENCHMARK, BusinessEvaluator, high_demand, level_shape


def cells(y: list[float], y_hat: list[float], model: str = "m") -> pl.DataFrame:
    n = len(y)
    return pl.DataFrame({"model": [model] * n, "fold": ["f"] * n, "city_code": [1] * n, "y": y, "y_hat": y_hat})


def test_level_and_shape_split_the_error() -> None:
    y = [10.0, 20.0, 30.0, 40.0]
    perfect = level_shape(cells(y, y)).row(0, named=True)
    assert perfect["wape"] == perfect["level"] == perfect["shape"] == 0
    doubled = level_shape(cells(y, [2 * v for v in y])).row(0, named=True)  # right shape, twice the level
    assert doubled["shape"] == pytest.approx(0) and doubled["level"] == pytest.approx(1) == doubled["wape"]
    flat = level_shape(cells(y, [25.0] * 4)).row(0, named=True)  # right level, no shape at all
    assert flat["level"] == pytest.approx(0) and flat["shape"] == pytest.approx(flat["wape"])
    rng = np.random.default_rng(0)
    noisy = level_shape(cells(y, list(np.array(y) * rng.uniform(0.5, 1.5, 4)))).row(0, named=True)
    assert noisy["wape"] <= noisy["level"] + noisy["shape"] + 1e-12


def test_high_demand_nights_ignore_the_level() -> None:
    y = [10.0, 10.0, 10.0, 40.0]  # one night at 2.3× the month mean
    scaled = high_demand(cells(y, [3 * v for v in y]), lam=1.3).row(0, named=True)
    assert scaled["recall"] == scaled["precision"] == 1.0  # a level error does not cost a single flag
    assert scaled["high_share"] == 0.25
    flat = high_demand(cells(y, [17.5] * 4), lam=1.3).row(0, named=True)
    assert flat["recall"] == 0.0  # a forecast without shape flags nothing


def test_summary_identities_and_growth(cube) -> None:
    fold = Fold(JalaliMonth(1404, 1), holdout=True)  # Farvardin 1404; last year's Farvardin is in the cube
    t = np.arange(cube.axis.index(fold.month.start), cube.axis.index(fold.month.end) + 1)
    y = cube.final_demand(t)
    rows = []
    for model, factor in (("lightgbm_calibrated", 1.1), (BENCHMARK, 0.7)):
        for ci, c in enumerate(cube.city_codes):
            for k, tt in enumerate(t):
                truth = float(y[ci, k])
                rows.append(
                    (fold.name, True, model, int(c), cube.axis.date(int(tt)), k + 1, 0.0, truth, factor * truth)
                )
    pred = pl.DataFrame(
        rows, schema=["fold", "holdout", "model", "city_code", "checkin", "h", "obs", "y", "y_hat"], orient="row"
    )
    result = BusinessEvaluator(pred, cube, [fold]).run(top_cities=cube.city_codes.tolist())
    s = {r["model"]: r for r in result.summary.iter_rows(named=True)}
    final = s["lightgbm_calibrated"]
    assert final["under"] == pytest.approx((final["wape"] - final["bias"]) / 2)
    assert final["over"] == pytest.approx((final["wape"] + final["bias"]) / 2)
    assert s[BENCHMARK]["skill"] == 0.0 and final["skill"] == pytest.approx(1 - 0.1 / 0.3)
    assert final["shape"] == pytest.approx(0) and final["recall"] == 1.0  # a pure level error
    g = result.growth.filter(pl.col("model") == "lightgbm_calibrated").row(0, named=True)
    ly = JalaliMonth(1403, 1)
    total_ly = cube.final_demand(np.arange(cube.axis.index(ly.start), cube.axis.index(ly.end) + 1)).sum()
    assert g["growth_actual"] == pytest.approx(y.sum() / total_ly - 1)
    # ĝ − g = bias · (1 + g)
    assert g["growth_forecast"] - g["growth_actual"] == pytest.approx(final["bias"] * (1 + g["growth_actual"]))
