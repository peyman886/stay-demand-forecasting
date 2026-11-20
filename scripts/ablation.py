"""Ablation study on a subset of the *tuning* folds (hold-out folds are never touched here).

Each variant changes one thing relative to configs/default.yaml and is scored with the same
rolling-origin backtest. Results go to artifacts/ablation.csv and are summarised in
docs/process/EXPERIMENTS.md.

    uv run python scripts/ablation.py                 # all variants
    uv run python scripts/ablation.py city_category   # one variant
"""

from __future__ import annotations

import logging
import sys
from dataclasses import replace
from datetime import date

import polars as pl

from stay_demand_forecasting.backtest import Backtester
from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.metrics import summarize
from stay_demand_forecasting.pipeline import ForecastPipeline

log = logging.getLogger("ablation")
# five tuning folds spread over the year keep each variant to ~10 minutes on a laptop CPU
FOLDS = ("Dey 1403", "Esfand 1403", "Ordibehesht 1404", "Tir 1404", "Shahrivar 1404")


def with_features(s: Settings, **kw) -> Settings:
    return replace(s, features=replace(s.features, **kw))


def with_backtest(s: Settings, **kw) -> Settings:
    return replace(s, backtest=replace(s.backtest, **kw))


def with_params(s: Settings, **kw) -> Settings:
    return replace(s, lightgbm=replace(s.lightgbm, params={**s.lightgbm.params, **kw}))


def with_objectives(s: Settings, *objectives: str) -> Settings:
    params = {"tweedie": {"tweedie_variance_power": 1.3}}
    return replace(s, lightgbm=replace(s.lightgbm, objectives=objectives, objective_params=params))


WAR = ((date(2025, 6, 12), date(2025, 7, 5)),)  # 12-day war + airspace closure / reopening


def without_war(s: Settings) -> Settings:
    return with_backtest(s, exclude_windows=WAR)


VARIANTS = {
    "default": lambda s: s,
    "city_category": lambda s: with_features(s, use_city_category=True),
    "window_365d": lambda s: with_backtest(s, train_window_days=365),
    "objective_tweedie": lambda s: with_objectives(s, "tweedie"),
    "curve_window_28d": lambda s: with_features(s, curve_window_days=28),
    "median_base": lambda s: with_features(s, base_statistic="median"),
    "tweedie_city": lambda s: with_objectives(with_features(s, use_city_category=True), "tweedie"),
    "l1_tweedie_city": lambda s: with_objectives(with_features(s, use_city_category=True), "l1", "tweedie"),
    "exclude_war": lambda s: without_war(s),
    "city_no_war": lambda s: without_war(with_features(s, use_city_category=True)),
    "tweedie_city_no_war": lambda s: without_war(with_objectives(with_features(s, use_city_category=True), "tweedie")),
    "l1_tweedie_city_no_war": lambda s: without_war(
        with_objectives(with_features(s, use_city_category=True), "l1", "tweedie")
    ),
}


def run_variant(name: str, settings: Settings) -> pl.DataFrame:
    pipe = ForecastPipeline(settings)
    folds = [f for f in pipe.folds if f.name in FOLDS and not f.holdout]
    bt = settings.backtest
    result = Backtester(pipe.store, folds, {"lightgbm": pipe.main_model}, bt.train_window_days, bt.min_train_base).run()
    table = summarize(result.predictions, ["fold"]).select("fold", "wape", "bias")
    overall = summarize(result.predictions, ["model"]).select("wape", "bias")
    log.info("%-18s tuning WAPE %.4f bias %+.4f", name, overall["wape"][0], overall["bias"][0])
    return table.with_columns(variant=pl.lit(name), overall_wape=overall["wape"][0], overall_bias=overall["bias"][0])


def main(names: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    base = Settings.load()
    frames = [run_variant(n, VARIANTS[n](base)) for n in (names or list(VARIANTS))]
    out = pl.concat(frames)
    path = base.paths.artifacts_dir / "ablation.csv"
    if path.exists() and names:
        out = pl.concat([pl.read_csv(path).filter(~pl.col("variant").is_in(names)), out], how="diagonal_relaxed")
    out.write_csv(path)
    summary = out.group_by("variant").agg(pl.col("overall_wape").first(), pl.col("overall_bias").first())
    print(summary.sort("overall_wape"))


if __name__ == "__main__":
    main(sys.argv[1:])
