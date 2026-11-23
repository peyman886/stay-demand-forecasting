from datetime import date

import numpy as np
import polars as pl
import pytest

from stay_demand_forecasting.backtest import FoldPlanner, SnapshotStore
from stay_demand_forecasting.calendar import JalaliMonth
from stay_demand_forecasting.metrics import bias, summarize, wape
from stay_demand_forecasting.models import MultiplicativePickup, ObservedOnly


def test_wape_and_bias() -> None:
    y = np.array([10.0, 0.0, 30.0])
    y_hat = np.array([12.0, 1.0, 27.0])
    assert wape(y, y_hat) == pytest.approx(6.0 / 40.0)
    assert bias(y, y_hat) == pytest.approx(0.0)


def test_summarize_groups_add_up() -> None:
    df = pl.DataFrame({"g": ["a", "a", "b"], "y": [10.0, 20.0, 70.0], "y_hat": [12.0, 18.0, 63.0]})
    out = summarize(df, ["g"])
    assert out["abs_err"].sum() == pytest.approx(11.0)
    assert out["volume_share"].sum() == pytest.approx(1.0)


def test_fold_origin_is_last_day_of_previous_month() -> None:
    folds = FoldPlanner(JalaliMonth(1403, 9), JalaliMonth(1404, 8), ["Azar 1403"]).folds()
    assert len(folds) == 12
    assert folds[0].origin == date(2024, 11, 20) and folds[0].holdout
    assert folds[-1].origin == date(2025, 10, 22) and folds[-1].last_checkin == date(2025, 11, 21)


def test_training_rows_only_have_complete_labels() -> None:
    frame = pl.DataFrame(
        {
            "origin": [date(2025, 1, 1), date(2025, 1, 1), date(2025, 1, 9)],
            "checkin": [date(2025, 1, 5), date(2025, 1, 15), date(2025, 1, 12)],
            "remaining": [1.0, 2.0, 3.0],
            "base": [5.0, 5.0, 5.0],
        }
    )
    rows = SnapshotStore(frame).training_rows(cutoff=date(2025, 1, 10))
    assert rows["checkin"].max() <= date(2025, 1, 10)
    assert rows.height == 1
    shock = SnapshotStore(frame, exclude_windows=((date(2025, 1, 4), date(2025, 1, 6)),))
    assert shock.training_rows(cutoff=date(2025, 1, 10)).height == 0


def test_forecasts_never_below_observed() -> None:
    frame = pl.DataFrame({"obs": [5.0, 0.0, 7.0], "pickup_mult": [4.0, np.nan, 20.0]})
    np.testing.assert_array_equal(MultiplicativePickup().predict(frame), [5.0, 0.0, 20.0])
    np.testing.assert_array_equal(ObservedOnly().predict(frame), [5.0, 0.0, 7.0])


def test_shap_explains_the_raw_prediction_and_shares_sum_to_one(cube, cities, province_idx) -> None:
    from datetime import timedelta

    from conftest import make_builder
    from stay_demand_forecasting.backtest import Fold
    from stay_demand_forecasting.explain import ShapExplainer
    from stay_demand_forecasting.features import LabelBuilder
    from stay_demand_forecasting.models import LightGBMForecaster, MeanEnsemble

    builder = make_builder(cube, cities, province_idx)
    origins = [date(2025, 1, 1) + timedelta(days=3 * k) for k in range(27)]  # last one = the fold origin
    frame = LabelBuilder(cube).attach(builder.build_many(origins), label_cutoff=date(2025, 4, 30))
    store = SnapshotStore(frame)
    fold = Fold(JalaliMonth(1404, 1), holdout=True)  # Farvardin 1404, origin 2025-03-20
    params = {"num_leaves": 7, "min_data_in_leaf": 5, "verbose": -1, "num_threads": 1}
    model = MeanEnsemble(
        [
            LightGBMForecaster(builder.model_features, [], params | {"objective": o}, 20, seed=1, name=f"m_{o}")
            for o in ("l1", "tweedie")
        ]
    ).fit(store.training_rows(fold.origin))
    test = store.origin_rows(fold.origin, fold.last_checkin)
    l1 = model.members[0]
    raw = l1._booster.predict(l1._matrix(test))
    full = l1._booster.predict(l1._matrix(test), pred_contrib=True)
    np.testing.assert_allclose(l1.contributions(test).sum(1) + full[:, -1], raw, rtol=1e-5, atol=1e-6)

    importance, sample = ShapExplainer(sample_per_fold=20, min_base=0.0).explain(
        store, [fold], {(fold.name, "lightgbm"): model}
    )
    sums = importance.group_by("h_bucket").agg(pl.col("share").sum())
    np.testing.assert_allclose(sums["share"].to_numpy(), 1.0, rtol=1e-6)
    assert sample.height == 20 and f"shap__{builder.model_features[0]}" in sample.columns
