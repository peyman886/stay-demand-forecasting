"""Model study (E9): alternatives to the production model, one change at a time, on *tuning* folds only.

    uv run python scripts/model_study.py                      # every variant, 5 screening folds
    uv run python scripts/model_study.py total_target recursive
    uv run python scripts/model_study.py --folds tuning bucket_models
    uv run python scripts/model_study.py --posthoc            # calibration per horizon, pickup blend (no training)

Results: artifacts/model_study.csv (per fold), artifacts/model_study/<variant>.parquet (per row) and
artifacts/model_study_posthoc.json. Hold-out folds are used only by ``--folds holdout``, the veto step for a
candidate already confirmed on the tuning folds; see docs/process/EXPERIMENTS.md (E9).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl

from stay_demand_forecasting.backtest import Backtester, Fold, SnapshotStore
from stay_demand_forecasting.calendar import to_jalali
from stay_demand_forecasting.calibration import HorizonScaleCalibrator, RemainingScaleCalibrator
from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.features import LabelBuilder
from stay_demand_forecasting.metrics import horizon_bucket, summarize, wape
from stay_demand_forecasting.models import Forecaster, HorizonBucketForecaster, MeanEnsemble
from stay_demand_forecasting.pipeline import ForecastPipeline
from stay_demand_forecasting.recursive import RecursiveForecaster, next_day_training_rows

log = logging.getLogger("model_study")
SCREEN_FOLDS = ("Dey 1403", "Esfand 1403", "Ordibehesht 1404", "Tir 1404", "Shahrivar 1404")
WAR_FOLD = "Tir 1404"


# ---------------------------------------------------------------------------- settings helpers
def with_features(s: Settings, **kw) -> Settings:
    return replace(s, features=replace(s.features, **kw))


def with_backtest(s: Settings, **kw) -> Settings:
    return replace(s, backtest=replace(s.backtest, **kw))


def with_lgbm(s: Settings, rounds: int | None = None, **params) -> Settings:
    lg = s.lightgbm
    return replace(
        s, lightgbm=replace(lg, params={**lg.params, **params}, num_boost_round=rounds or lg.num_boost_round)
    )


def with_objectives(s: Settings, *objectives: str, **objective_params) -> Settings:
    return replace(s, lightgbm=replace(s.lightgbm, objectives=objectives, objective_params=objective_params))


# ---------------------------------------------------------------------------- sample weights
def month_end_weight(factor: float) -> Callable[[pl.DataFrame], np.ndarray]:
    """``factor``× weight on rows whose origin is the last day of a Jalali month (exactly the production case)."""

    def fn(train: pl.DataFrame) -> np.ndarray:
        ends = [o for o in train["origin"].unique().to_list() if to_jalali(o + timedelta(days=1))[2] == 1]
        return np.where(train["origin"].is_in(ends).to_numpy(), factor, 1.0)

    return fn


def recency_weight(half_life_days: float) -> Callable[[pl.DataFrame], np.ndarray]:
    """Weight halves every ``half_life_days`` going back from the newest training origin."""

    def fn(train: pl.DataFrame) -> np.ndarray:
        age = (train["origin"].max() - train["origin"]).dt.total_days().to_numpy()
        return 0.5 ** (age / half_life_days)

    return fn


# ---------------------------------------------------------------------------- variants
@dataclass
class Variant:
    note: str
    settings: Callable[[Settings], Settings] = field(default=lambda s: s)
    model: Callable[[ForecastPipeline], Forecaster] | None = None  # default: the production ensemble
    recursive: bool = False
    freeze_base: bool = False
    from_backtest: bool = False  # the production model: reuse the v1.0 backtest predictions (identical)
    raw_truth: bool = False  # score against the raw data (the variant changes the data the model sees)


def log_l2(p: ForecastPipeline) -> Forecaster:
    return MeanEnsemble(
        [
            p.lightgbm("lightgbm_l1", None, None, objective="l1"),
            p.lightgbm("lightgbm_l2log", None, {"log_target": True}, objective="regression"),
        ],
        name="lightgbm",
    )


VARIANTS: dict[str, Variant] = {
    "direct": Variant("production: one direct model of R/base, L1 + Tweedie 1.3", from_backtest=True),
    "total_target": Variant(
        "direct total y/base instead of remaining R/base", model=lambda p: p.main_model(target="total")
    ),
    "bucket_models": Variant("one model per horizon bucket", model=lambda p: HorizonBucketForecaster(p.main_model)),
    "recursive": Variant("one-day-ahead model rolled forward day by day", recursive=True),
    "clean_spikes": Variant(
        "bot-like city-days replaced by a typical day before the cube (scored on the raw truth)",
        settings=lambda s: replace(s, data=replace(s.data, clean_spikes=True)),
        raw_truth=True,
    ),
    "recursive_frozen_base": Variant(
        "recursive, city scale (base) frozen at the real origin", recursive=True, freeze_base=True
    ),
    "curve_cluster": Variant(
        "curve shrinkage parent = curve-shape cluster (k = 6) instead of province",
        settings=lambda s: with_features(s, curve_parent="cluster"),
    ),
    "monthend_weight": Variant(
        "3× weight on month-end origins", model=lambda p: p.main_model(weight_fn=month_end_weight(3.0))
    ),
    "recency_weight": Variant(
        "weights halve every 180 days back", model=lambda p: p.main_model(weight_fn=recency_weight(180.0))
    ),
    "window_180d": Variant(
        "train only on the last 180 days of origins", settings=lambda s: with_backtest(s, train_window_days=180)
    ),
    "poisson": Variant("L1 + Poisson", settings=lambda s: with_objectives(s, "l1", "poisson")),
    "tweedie_1.1": Variant(
        "L1 + Tweedie 1.1",
        settings=lambda s: with_objectives(s, "l1", "tweedie", tweedie={"tweedie_variance_power": 1.1}),
    ),
    "tweedie_1.5": Variant(
        "L1 + Tweedie 1.5",
        settings=lambda s: with_objectives(s, "l1", "tweedie", tweedie={"tweedie_variance_power": 1.5}),
    ),
    "log_l2": Variant("L1 + L2 on log1p(R/base)", model=log_l2),
    # E13: the target normalisation (R/base) and the base weight, each removed on its own
    "unweighted": Variant(
        "target R/base with unit weights (every row counts the same, not by its searches)",
        model=lambda p: p.main_model(weight_fn=lambda t: 1.0 / t["base"].to_numpy()),
    ),
    "raw_target": Variant(
        "target R in searches with unit weights (same L1 loss, leaves in searches)",
        model=lambda p: p.main_model(scaled=False),
    ),
    "leaves_31": Variant("num_leaves 31", settings=lambda s: with_lgbm(s, num_leaves=31)),
    "leaves_127": Variant("num_leaves 127", settings=lambda s: with_lgbm(s, num_leaves=127)),
    "min_leaf_1000": Variant("min_data_in_leaf 1000", settings=lambda s: with_lgbm(s, min_data_in_leaf=1000)),
    "lr_0.04": Variant(
        "learning rate 0.04, 700 rounds", settings=lambda s: with_lgbm(s, rounds=700, learning_rate=0.04)
    ),
    "no_sampling": Variant(
        "no row/feature sampling", settings=lambda s: with_lgbm(s, feature_fraction=1.0, bagging_fraction=1.0)
    ),
    "stride_7": Variant("origin every 7 days", settings=lambda s: with_backtest(s, origin_stride_days=7)),
    "stride_6": Variant("origin every 6 days", settings=lambda s: with_backtest(s, origin_stride_days=6)),
    "stride_5": Variant("origin every 5 days", settings=lambda s: with_backtest(s, origin_stride_days=5)),
    "stride_4": Variant("origin every 4 days", settings=lambda s: with_backtest(s, origin_stride_days=4)),
    "stride_2": Variant("origin every 2 days", settings=lambda s: with_backtest(s, origin_stride_days=2)),
    "stride_1": Variant("origin every day", settings=lambda s: with_backtest(s, origin_stride_days=1)),
    # E11: how the model tells cities apart (city id, its encoding, a hand-made city embedding)
    "no_city_id": Variant(
        "no city_id (coordinates and behaviour only)", lambda s: with_features(s, use_city_category=False)
    ),
    "city_id_numeric": Variant(
        "city_id as a number: splits by code order instead of by sets",
        model=lambda p: p.main_model(categorical=("province",)),
    ),
    "city_id_regularized": Variant(
        "city_id with 5× stronger categorical regularisation",
        settings=lambda s: with_lgbm(s, cat_smooth=50.0, cat_l2=50.0, min_data_per_group=500, max_cat_threshold=16),
    ),
    "city_profile": Variant(
        "city profile embedding instead of city_id",
        settings=lambda s: with_features(s, use_city_category=False, extra_groups=("city_profile",)),
    ),
    "city_id_plus_profile": Variant(
        "city_id plus the city profile embedding", settings=lambda s: with_features(s, extra_groups=("city_profile",))
    ),
}


# ---------------------------------------------------------------------------- runners
def score(test: pl.DataFrame, fold: Fold, model: str, y_hat: np.ndarray) -> pl.DataFrame:
    return test.select("city_code", "checkin", "h", "base", "obs", "y").with_columns(
        fold=pl.lit(fold.name),
        holdout=pl.lit(fold.holdout),
        model=pl.lit(model),
        y_hat=pl.Series(y_hat, dtype=pl.Float64),
    )


def run_recursive(
    p: ForecastPipeline, folds: list[Fold], steps_path: Path | None = None, freeze_base: bool = False
) -> pl.DataFrame:
    """Recursive variant. Also records, per rolled day, predicted vs true searches of that day; the truth is read
    from the full cube *after* the prediction, for the diagnostic only, and never feeds the model."""
    bt, cfg = p.settings.backtest, p.settings.lightgbm
    store = SnapshotStore(LabelBuilder(p.cube).attach_next_day(p.store.frame), bt.exclude_windows)
    parts, steps = [], []
    for fold in folds:
        started = time.perf_counter()
        members = [
            p.lightgbm(
                f"next_day_{obj}", None, {"target": "next_day"}, objective=obj, **cfg.objective_params.get(obj, {})
            )
            for obj in cfg.objectives
        ]
        train = next_day_training_rows(store, fold.origin, bt.min_train_base, bt.exclude_windows)
        forecaster = RecursiveForecaster(p.cube, p.snapshot_builder, members, freeze_base).fit(train)
        o_idx = p.cube.axis.index(fold.origin)

        def record(k, c_idx, t_idx, predicted, fold=fold, o_idx=o_idx):
            true = np.nan_to_num(p.cube.logged_at(c_idx, t_idx, t_idx - (o_idx + k + 1)))
            steps.append(
                {"fold": fold.name, "step": k + 1, "predicted": float(predicted.sum()), "true": float(true.sum())}
            )

        pred = forecaster.forecast(fold.origin, fold.last_checkin, on_step=record)
        test = store.origin_rows(fold.origin, fold.last_checkin).join(pred, on=["city_code", "checkin"], how="left")
        y_hat = np.maximum(test["y_hat"].to_numpy(), test["obs"].to_numpy())
        parts.append(score(test, fold, "lightgbm", y_hat))
        log.info(
            "  %-16s WAPE %.4f (%s rows, %.0fs)",
            fold.name,
            wape(test["y"], y_hat),
            f"{train.height:,}",
            time.perf_counter() - started,
        )
    if steps_path is not None:
        pl.DataFrame(steps).write_parquet(steps_path)
    return pl.concat(parts)


def run_variant(name: str, variant: Variant, base: Settings, fold_set: str) -> pl.DataFrame:
    if variant.from_backtest:
        preds = pl.read_parquet(base.paths.artifacts_dir / "backtest" / "predictions.parquet").filter(
            (pl.col("model") == "lightgbm") & ~pl.col("holdout")
        )
        if fold_set == "holdout":
            preds = pl.read_parquet(base.paths.artifacts_dir / "backtest" / "predictions.parquet").filter(
                (pl.col("model") == "lightgbm") & pl.col("holdout")
            )
        keep = set(SCREEN_FOLDS) if fold_set == "screen" else set(preds["fold"].unique().to_list())
        return preds.filter(pl.col("fold").is_in(list(keep))).select(
            "city_code", "checkin", "h", "base", "obs", "y", "fold", "holdout", "model", "y_hat"
        )
    p = ForecastPipeline(variant.settings(base))
    if fold_set == "holdout":
        folds = [f for f in p.folds if f.holdout]
    else:
        folds = [f for f in p.folds if not f.holdout and (fold_set == "tuning" or f.name in SCREEN_FOLDS)]
    if variant.recursive:
        steps = base.paths.artifacts_dir / "model_study" / f"{name}_steps__{fold_set}.parquet"
        return run_recursive(p, folds, steps, variant.freeze_base)
    bt = p.settings.backtest
    factory = (lambda: variant.model(p)) if variant.model else p.main_model
    result = Backtester(p.store, folds, {"lightgbm": factory}, bt.train_window_days, bt.min_train_base).run()
    return result.predictions.select(
        "city_code", "checkin", "h", "base", "obs", "y", "fold", "holdout", "model", "y_hat"
    )


def summarise(preds: pl.DataFrame, name: str, fold_set: str) -> pl.DataFrame:
    table = summarize(preds, ["fold"]).select("fold", "wape", "bias")
    overall = summarize(preds, ["model"]).row(0, named=True)
    normal = summarize(preds.filter(pl.col("fold") != WAR_FOLD), ["model"]).row(0, named=True)
    log.info("%-16s WAPE %.4f (w/o war %.4f)  bias %+.4f", name, overall["wape"], normal["wape"], overall["bias"])
    return table.with_columns(
        variant=pl.lit(name),
        fold_set=pl.lit(fold_set),
        overall_wape=pl.lit(overall["wape"]),
        wape_no_war=pl.lit(normal["wape"]),
        overall_bias=pl.lit(overall["bias"]),
    )


# ---------------------------------------------------------------------------- post-hoc (no training)
def lofo(preds: pl.DataFrame, fit_apply: Callable[[pl.DataFrame, pl.DataFrame], np.ndarray]) -> float:
    """Leave-one-fold-out over tuning folds: fit on the other folds, apply to the left-out one, pool the errors."""
    err = tot = 0.0
    for fold in preds["fold"].unique().to_list():
        train, test = preds.filter(pl.col("fold") != fold), preds.filter(pl.col("fold") == fold)
        y_hat = fit_apply(train, test)
        err += float(np.abs(y_hat - test["y"].to_numpy()).sum())
        tot += float(test["y"].sum())
    return err / tot


def posthoc(base: Settings) -> dict:
    preds = pl.read_parquet(base.paths.artifacts_dir / "backtest" / "predictions.parquet").with_columns(
        h_bucket=horizon_bucket(pl.col("h"))
    )
    tuning = preds.filter(~pl.col("holdout"))
    gbm = tuning.filter(pl.col("model") == "lightgbm")

    def global_k(train, test):
        return RemainingScaleCalibrator().fit(train).apply(test["obs"].to_numpy(), test["y_hat"].to_numpy())

    def bucket_k(train, test):
        cal = HorizonScaleCalibrator().fit(train)
        return cal.apply(test["obs"].to_numpy(), test["y_hat"].to_numpy(), test["h_bucket"].to_numpy())

    out: dict = {
        "calibration": {
            "none": wape(gbm["y"], gbm["y_hat"]),
            "global_k": lofo(gbm, global_k),
            "per_bucket_k": lofo(gbm, bucket_k),
            "factors_all_tuning": HorizonScaleCalibrator().fit(gbm).factors,
        }
    }

    # blend with multiplicative pickup, one weight per horizon bucket (on top of the global calibration)
    mult = tuning.filter(pl.col("model") == "multiplicative_pickup").select(
        "fold", "city_code", "checkin", y_mult="y_hat"
    )
    both = gbm.join(mult, on=["fold", "city_code", "checkin"])
    grid = np.round(np.arange(0.0, 1.0001, 0.05), 2)

    def blend(train, test):
        k_train = RemainingScaleCalibrator().fit(train)
        weights = {}
        for (b,), rows in train.group_by("h_bucket"):
            cal = k_train.apply(rows["obs"].to_numpy(), rows["y_hat"].to_numpy())
            errs = [np.abs(w * cal + (1 - w) * rows["y_mult"].to_numpy() - rows["y"].to_numpy()).sum() for w in grid]
            weights[b] = float(grid[int(np.argmin(errs))])
        cal = k_train.apply(test["obs"].to_numpy(), test["y_hat"].to_numpy())
        w = np.array([weights.get(b, 1.0) for b in test["h_bucket"].to_list()])
        return w * cal + (1 - w) * test["y_mult"].to_numpy()

    out["blend"] = {"global_k_only": out["calibration"]["global_k"], "with_pickup_per_bucket": lofo(both, blend)}

    # top-down check: national daily totals of the final model vs multiplicative pickup (all folds, out of sample)
    nat = (
        preds.filter(pl.col("model").is_in(["lightgbm_calibrated", "multiplicative_pickup"]))
        .group_by("model", "fold", "checkin")
        .agg(pl.col("y").sum(), pl.col("y_hat").sum())
    )
    out["national_daily_wape"] = {m: wape(g["y"], g["y_hat"]) for (m,), g in nat.group_by("model")}
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # the summary table has non-ASCII notes; Windows pipes default to cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("variants", nargs="*")
    parser.add_argument(
        "--folds",
        choices=("screen", "tuning", "holdout"),
        default="screen",
        help="holdout = the veto step: only for a candidate already confirmed on the tuning folds",
    )
    parser.add_argument("--posthoc", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    base = Settings.load()
    out_dir = base.paths.artifacts_dir / "model_study"
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.posthoc:
        result = posthoc(base)
        (base.paths.artifacts_dir / "model_study_posthoc.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(json.dumps(result, indent=2))
        return

    path = base.paths.artifacts_dir / "model_study.csv"
    for name in args.variants or list(VARIANTS):
        if args.folds == "holdout":
            tuning_file = out_dir / f"{name}__tuning.parquet"
            if not tuning_file.exists():
                raise SystemExit(f"{name}: run --folds tuning first (the calibration k comes from the tuning folds)")
        variant = VARIANTS[name]
        log.info("── %s: %s", name, variant.note)
        preds = run_variant(name, variant, base, args.folds)
        if variant.raw_truth:  # replace the (possibly cleaned) label by the raw final demand of the same cell
            raw = ForecastPipeline(base)
            c_pos = {int(c): i for i, c in enumerate(raw.cube.city_codes)}
            c_idx = preds["city_code"].replace_strict(c_pos, return_dtype=pl.Int64).to_numpy()
            t_idx = (preds["checkin"] - raw.cube.axis.start).dt.total_days().to_numpy()
            y_raw = raw.cube.final_demand(np.arange(t_idx.max() + 1))[c_idx, t_idx]
            log.info("raw truth: %d cells changed by the cleaning", int((y_raw != preds["y"].to_numpy()).sum()))
            preds = preds.with_columns(y=pl.Series(y_raw, dtype=pl.Float64))
        preds.write_parquet(out_dir / f"{name}__{args.folds}.parquet")
        if args.folds == "holdout":
            k = RemainingScaleCalibrator().fit(pl.read_parquet(out_dir / f"{name}__tuning.parquet"))
            calibrated = preds.with_columns(
                model=pl.lit("calibrated"), y_hat=pl.col("obs") + k.factor * (pl.col("y_hat") - pl.col("obs"))
            )
            log.info(
                "%s hold-out: raw WAPE %.4f, calibrated (k = %.2f from tuning) WAPE %.4f bias %+.4f",
                name,
                wape(preds["y"], preds["y_hat"]),
                k.factor,
                wape(calibrated["y"], calibrated["y_hat"]),
                calibrated["y_hat"].sum() / calibrated["y"].sum() - 1,
            )
            calibrated.write_parquet(out_dir / f"{name}__holdout_calibrated.parquet")
        table = summarise(preds, name, args.folds)
        if path.exists():
            old = pl.read_csv(path)
            table = pl.concat(
                [old.filter(~((pl.col("variant") == name) & (pl.col("fold_set") == args.folds))), table],
                how="diagonal_relaxed",
            )
        table.write_csv(path)
    summary = (
        pl.read_csv(path)
        .group_by("fold_set", "variant")
        .agg(pl.col("overall_wape", "wape_no_war", "overall_bias").first())
        .sort("fold_set", "overall_wape")
    )
    with pl.Config(tbl_rows=60):
        print(summary)


if __name__ == "__main__":
    main()
