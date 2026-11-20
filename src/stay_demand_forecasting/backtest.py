"""Rolling-origin backtest that replays the production situation month by month.

Fold for Jalali month ``m``: stand at the last day of ``m − 1`` (the origin), train only on
snapshot rows whose labels are complete at that origin (``checkin ≤ origin``), forecast every
check-in of ``m``. This is exactly "forecast Azar with data as of Aban 30", shifted in time.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

import polars as pl

from .calendar import JalaliMonth
from .models import Forecaster

log = logging.getLogger(__name__)
ModelFactory = Callable[[], Forecaster]


@dataclass(frozen=True)
class Fold:
    month: JalaliMonth
    holdout: bool

    @property
    def name(self) -> str:
        return self.month.name

    @property
    def origin(self) -> date:
        return self.month.start - timedelta(days=1)

    @property
    def last_checkin(self) -> date:
        return self.month.end


class FoldPlanner:
    """Creates one fold per Jalali month in ``[first, last]``."""

    def __init__(self, first: JalaliMonth, last: JalaliMonth, holdout: Iterable[str]) -> None:
        self._months = first.range_to(last)
        self._holdout = set(holdout)
        unknown = self._holdout - {m.name for m in self._months}
        if unknown:
            raise ValueError(f"hold-out folds outside the backtest range: {sorted(unknown)}")

    def folds(self) -> list[Fold]:
        return [Fold(m, m.name in self._holdout) for m in self._months]


class SnapshotStore:
    """Labelled snapshot rows for many origins, built once and sliced per fold.

    Labels attached here are final demands of check-ins ``≤`` the data cutoff. A fold only ever
    sees rows with ``checkin ≤ fold.origin``, whose labels were already final at that origin.
    """

    def __init__(self, frame: pl.DataFrame, exclude_windows: tuple[tuple[date, date], ...] = ()) -> None:
        self._frame = frame
        self._exclude = exclude_windows

    @property
    def frame(self) -> pl.DataFrame:
        return self._frame

    def training_rows(self, cutoff: date, window_days: int | None = None, min_base: float = 0.0) -> pl.DataFrame:
        """Rows whose labels are final at ``cutoff``.

        ``min_base`` drops rows of near-silent cities: their training weight (= base) is ~1 against
        thousands for active cities, so they cost compute without moving the WAPE-aligned loss.
        """
        rows = self._frame.filter(
            (pl.col("checkin") <= cutoff) & pl.col("remaining").is_not_null() & (pl.col("base") >= min_base)
        )
        if window_days is not None:
            rows = rows.filter(pl.col("origin") > cutoff - timedelta(days=window_days))
        for start, end in self._exclude:  # known past shocks: neither features nor labels are representative
            rows = rows.filter(~pl.col("origin").is_between(start, end) & ~pl.col("checkin").is_between(start, end))
        return rows

    def origin_rows(self, origin: date, last_checkin: date) -> pl.DataFrame:
        return self._frame.filter((pl.col("origin") == origin) & (pl.col("checkin") <= last_checkin))


@dataclass(frozen=True)
class BacktestResult:
    predictions: pl.DataFrame  # fold, holdout, model, city_code, checkin, h, obs, y, y_hat
    fitted: dict[tuple[str, str], Forecaster]

    def fold_table(self) -> pl.DataFrame:
        from .metrics import summarize

        return summarize(self.predictions, ["model", "fold", "holdout"], within=["model"])


class Backtester:
    def __init__(
        self,
        store: SnapshotStore,
        folds: Iterable[Fold],
        factories: Mapping[str, ModelFactory],
        train_window_days: int | None = None,
        min_train_base: float = 0.0,
    ) -> None:
        self._store = store
        self._folds = list(folds)
        self._factories = dict(factories)
        self._window = train_window_days
        self._min_base = min_train_base

    def run(self) -> BacktestResult:
        from .metrics import wape

        parts: list[pl.DataFrame] = []
        fitted: dict[tuple[str, str], Forecaster] = {}
        for i, fold in enumerate(self._folds, start=1):
            test = self._store.origin_rows(fold.origin, fold.last_checkin)
            train = self._store.training_rows(fold.origin, self._window, self._min_base)
            for name, factory in self._factories.items():
                started = time.perf_counter()
                model = factory().fit(train)
                scored = self._score(test, fold, name, model.predict(test))
                parts.append(scored)
                fitted[(fold.name, name)] = model
                log.info(
                    "fold %2d/%d %-15s %-22s WAPE %.4f  (%s train rows, %.1fs)",
                    i,
                    len(self._folds),
                    fold.name,
                    name,
                    wape(scored["y"], scored["y_hat"]),
                    f"{train.height:,}",
                    time.perf_counter() - started,
                )
        return BacktestResult(pl.concat(parts, how="vertical"), fitted)

    @staticmethod
    def _score(test: pl.DataFrame, fold: Fold, model: str, y_hat) -> pl.DataFrame:
        return test.select("city_code", "checkin", "h", "base", "obs", "y").with_columns(
            fold=pl.lit(fold.name),
            fold_start=pl.lit(fold.month.start),
            holdout=pl.lit(fold.holdout),
            model=pl.lit(model),
            y_hat=pl.Series(y_hat, dtype=pl.Float64),
        )
