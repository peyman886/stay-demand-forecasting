"""End-to-end orchestration: load → validate → cube → snapshots → backtest → final forecast."""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta
from functools import cached_property

import numpy as np
import polars as pl

from .backtest import Backtester, BacktestResult, FoldPlanner, ModelFactory, SnapshotStore
from .calendar import IranCalendar, JalaliMonth
from .config import Settings
from .cube import SearchCube
from .data import CsvDataLoader, DataValidator, RawData, ValidationReport
from .features import (
    AdditivePickupFeatures,
    CalendarFeatures,
    CompletionCurveFeatures,
    LabelBuilder,
    LevelFeatures,
    MarketFeatures,
    ObservedFeatures,
    SeasonalFeatures,
    SnapshotBuilder,
    StaticCityFeatures,
)
from .models import (
    AdditivePickup,
    Forecaster,
    LightGBMForecaster,
    MeanEnsemble,
    MultiplicativePickup,
    ObservedOnly,
    SeasonalNaive,
    YoYSeasonal,
)

log = logging.getLogger(__name__)
CATEGORICAL = ("province", "city_id")


class ForecastPipeline:
    """Facade wiring the components together; each step is usable on its own (CLI, tests, notebooks)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.target_month = JalaliMonth(*settings.forecast.target_month)

    # ------------------------------------------------------------------ data
    @cached_property
    def raw(self) -> RawData:
        return CsvDataLoader(self.settings.paths.raw_dir, self.settings.files).load()

    def validate(self) -> ValidationReport:
        validator = DataValidator(
            cutoff=self.settings.forecast.cutoff,
            max_lead=self.settings.forecast.max_lead,
            target_start=self.target_month.start,
            target_end=self.target_month.end,
        )
        return validator.validate(self.raw)

    @cached_property
    def cities(self) -> pl.DataFrame:
        return self.raw.cities

    @cached_property
    def province_idx(self) -> np.ndarray:
        codes = sorted(self.cities["province_code"].unique().to_list())
        pos = {c: i for i, c in enumerate(codes)}
        return np.array([pos[c] for c in self.cities["province_code"].to_list()], dtype=np.int64)

    @cached_property
    def cube(self) -> SearchCube:
        started = time.perf_counter()
        cube = SearchCube.from_searches(
            self.raw.searches,
            city_codes=self.cities["city_code"].to_numpy(),
            first_checkin=self.raw.history["checkin"].min(),
            last_checkin=self.target_month.end,
            max_lead=self.settings.forecast.max_lead,
        )
        log.info("cube %s built in %.1fs", (cube.n_cities, cube.axis.size, cube.max_lead + 1),
                 time.perf_counter() - started)
        return cube

    @cached_property
    def calendar(self) -> IranCalendar:
        axis = self.cube.axis
        return IranCalendar(axis.start, axis.date(axis.size - 1))

    @cached_property
    def calendar_frame(self) -> pl.DataFrame:
        return self.calendar.features(self.cube.axis.dates())

    # ------------------------------------------------------------------ features
    @cached_property
    def snapshot_builder(self) -> SnapshotBuilder:
        f = self.settings.features
        dow = self.calendar_frame["dow"].to_numpy()
        builders = [
            ObservedFeatures(),
            CompletionCurveFeatures(self.province_idx, dow, f.curve_window_days, f.curve_shrinkage),
            AdditivePickupFeatures(),
            LevelFeatures(),
            SeasonalFeatures(f.growth_shrinkage),
            MarketFeatures(self.province_idx),
            CalendarFeatures(self.calendar_frame),
            StaticCityFeatures(self.cities, self.province_idx, f.use_city_category),
        ]
        return SnapshotBuilder(self.cube, builders, self.settings.forecast.max_horizon, f.base_statistic)

    @cached_property
    def folds(self):
        bt = self.settings.backtest
        return FoldPlanner(JalaliMonth(*bt.first_fold), JalaliMonth(*bt.last_fold), bt.holdout_folds).folds()

    def origins(self) -> list[date]:
        bt, cutoff = self.settings.backtest, self.settings.forecast.cutoff
        grid, day = set(), bt.first_train_origin
        while day < cutoff:
            grid.add(day)
            day += timedelta(days=bt.origin_stride_days)
        grid.update(f.origin for f in self.folds)
        grid.add(cutoff)
        return sorted(grid)

    @cached_property
    def store(self) -> SnapshotStore:
        started = time.perf_counter()
        origins = self.origins()
        frame = self.snapshot_builder.build_many(origins)
        frame = LabelBuilder(self.cube).attach(frame, label_cutoff=self.settings.forecast.cutoff)
        log.info("snapshot store: %d origins, %s rows, %d features in %.1fs",
                 len(origins), f"{frame.height:,}", len(self.snapshot_builder.model_features),
                 time.perf_counter() - started)
        return SnapshotStore(frame, self.settings.backtest.exclude_windows)

    # ------------------------------------------------------------------ models
    def lightgbm(self, name: str = "lightgbm", **param_overrides) -> LightGBMForecaster:
        cfg = self.settings.lightgbm
        return LightGBMForecaster(
            features=self.snapshot_builder.model_features,
            categorical=CATEGORICAL,
            params={**cfg.params, **param_overrides},
            num_boost_round=cfg.num_boost_round,
            seed=self.settings.seed,
            name=name,
        )

    def main_model(self) -> Forecaster:
        """One LightGBM per configured objective; several are averaged with equal weights."""
        cfg = self.settings.lightgbm
        members = [
            self.lightgbm(f"lightgbm_{obj}", objective=obj, **cfg.objective_params.get(obj, {}))
            for obj in cfg.objectives
        ]
        return members[0] if len(members) == 1 else MeanEnsemble(members, name="lightgbm")

    def model_factories(self) -> dict[str, ModelFactory]:
        return {
            ObservedOnly.name: ObservedOnly,
            SeasonalNaive.name: SeasonalNaive,
            YoYSeasonal.name: YoYSeasonal,
            AdditivePickup.name: AdditivePickup,
            MultiplicativePickup.name: MultiplicativePickup,
            "lightgbm": self.main_model,
        }

    def quantile_factories(self) -> dict[str, ModelFactory]:
        return {
            f"lightgbm_q{round(q * 100):02d}": (lambda q=q: self.lightgbm(f"lightgbm_q{round(q * 100):02d}",
                                                                          objective="quantile", alpha=q))
            for q in self.settings.quantiles
        }

    # ------------------------------------------------------------------ steps
    def backtest(self, factories: dict[str, ModelFactory] | None = None, holdout_only: bool = False) -> BacktestResult:
        folds = [f for f in self.folds if f.holdout] if holdout_only else self.folds
        bt = self.settings.backtest
        return Backtester(
            self.store, folds, factories or self.model_factories(), bt.train_window_days, bt.min_train_base
        ).run()

    def forecast(self) -> tuple[pl.DataFrame, Forecaster]:
        """Fit on every label known at the cutoff and predict the target month (with intervals)."""
        cutoff, bt = self.settings.forecast.cutoff, self.settings.backtest
        train = self.store.training_rows(cutoff, bt.train_window_days, bt.min_train_base)
        test = self.store.origin_rows(cutoff, self.target_month.end)
        main = self.main_model().fit(train)
        out = test.select("city_code", "checkin", "h", "obs", "base").with_columns(
            y_hat=pl.Series(main.predict(test))
        )
        for name, factory in self.quantile_factories().items():
            out = out.with_columns(pl.Series(name, factory().fit(train).predict(test)))
        return out, main
