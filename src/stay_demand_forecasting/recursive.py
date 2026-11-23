"""Recursive forecasting, for the model study (scripts/model_study.py).

The production model is **direct**: from the origin it predicts the whole remaining pickup ``R`` of every
check-in in one step. The **recursive** alternative predicts only the searches that will be logged
*tomorrow*, writes them into a copy of the cube as if they had happened, moves the origin one day forward
and repeats until every check-in of the month has been reached. Every feature of the next day is rebuilt
from that copy with the same builders, so the model sees its own predictions as history; that is what makes
it recursive, and why its errors can compound.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, timedelta

import numpy as np
import polars as pl

from .backtest import SnapshotStore
from .cube import SearchCube
from .features import SnapshotBuilder, city_base
from .models import LightGBMForecaster


class RollingCube(SearchCube):
    """A float copy of a cube cut at an origin, to which predicted searches are appended one log day at a time."""

    def __init__(self, cube: SearchCube, origin: date) -> None:
        # deliberately not SearchCube.__init__: these counts are floats and grow by one log day per step
        o = cube.axis.index(origin)
        tail = cube._tail.astype(np.float64)
        counts = tail[:, :, :-1] - tail[:, :, 1:]  # (C, T, L + 1) recovered from the tail sums
        t = np.arange(cube.axis.size)[:, None]
        lead = np.arange(cube.max_lead + 1)[None, :]
        counts[:, (t - lead) > o] = 0.0  # forget everything logged after the origin
        self._counts = counts
        self._city_codes = cube.city_codes
        self._axis = cube.axis
        self._max_lead = cube.max_lead
        self._last_log_idx = o
        self._tail = np.zeros((counts.shape[0], counts.shape[1], counts.shape[2] + 1))
        self._refresh()

    def _refresh(self) -> None:
        self._tail[:, :, :-1] = np.cumsum(self._counts[:, :, ::-1], axis=2)[:, :, ::-1]

    def log_next_day(self, c_idx: np.ndarray, t_idx: np.ndarray, values: np.ndarray) -> None:
        """Adds ``values`` as the searches of (city, check-in) logged on the day after the current last day."""
        day = self._last_log_idx + 1
        lead = t_idx - day
        ok = (lead >= 0) & (lead <= self._max_lead) & (t_idx < self._axis.size)
        np.add.at(self._counts, (c_idx[ok], t_idx[ok], lead[ok]), values[ok])
        self._last_log_idx = day
        self._refresh()


def next_day_training_rows(
    store: SnapshotStore, cutoff: date, min_base: float, exclude: Sequence[tuple[date, date]] = ()
) -> pl.DataFrame:
    """Rows whose one-day label (searches logged on origin + 1) is known at ``cutoff``.

    Unlike the direct model, a check-in does not need to be complete: only the day after its origin must have
    passed, so the recursive model trains on more recent rows.
    """
    rows = store.frame.filter(
        (pl.col("origin") < cutoff) & pl.col("next_day").is_not_null() & (pl.col("base") >= min_base)
    )
    for start, end in exclude:
        nxt = pl.col("origin") + timedelta(days=1)
        rows = rows.filter(
            ~pl.col("origin").is_between(start, end)
            & ~nxt.is_between(start, end)
            & ~pl.col("checkin").is_between(start, end)
        )
    return rows


class RecursiveForecaster:
    """Equal-weight ensemble of one-day-ahead models, rolled forward over a month."""

    name = "recursive"

    def __init__(
        self,
        cube: SearchCube,
        builder: SnapshotBuilder,
        members: Sequence[LightGBMForecaster],
        freeze_base: bool = False,
    ) -> None:
        """``freeze_base`` keeps every city's scale (``base``) at its value on the real origin instead of
        recomputing it from check-ins the model itself filled in, which cuts one feedback loop of the recursion."""
        if any(m.target != "next_day" for m in members):
            raise ValueError("recursive members must be trained on target='next_day'")
        self._cube = cube
        self._builder = builder
        self._members = list(members)
        self._freeze_base = freeze_base

    def fit(self, train: pl.DataFrame) -> RecursiveForecaster:
        for m in self._members:
            m.fit(train)
        return self

    def forecast(
        self,
        origin: date,
        last_checkin: date,
        on_step: Callable[[int, np.ndarray, np.ndarray, np.ndarray], None] | None = None,
    ) -> pl.DataFrame:
        """Total demand ŷ for every city and check-in in ``origin + 1 … last_checkin``.

        ``on_step(k, c_idx, t_idx, predicted)`` is called after each day is predicted (diagnostics only).
        """
        roll = RollingCube(self._cube, origin)
        builder = SnapshotBuilder(roll, self._builder.builders, self._builder.max_horizon, self._builder.base_statistic)
        c_pos = {int(c): i for i, c in enumerate(self._cube.city_codes)}
        base = city_base(roll.as_of(origin), self._builder.base_statistic) if self._freeze_base else None
        for k in range((last_checkin - origin).days):
            snap = builder.build(origin + timedelta(days=k), base=base)
            day = np.mean([m.predict_rel(snap) for m in self._members], axis=0) * snap["base"].to_numpy()
            c_idx = snap["city_code"].replace_strict(c_pos, return_dtype=pl.Int64).to_numpy()
            t_idx = (snap["checkin"] - self._cube.axis.start).dt.total_days().to_numpy()
            roll.log_next_day(c_idx, t_idx, day)
            if on_step is not None:
                on_step(k, c_idx, t_idx, day)
        t = np.arange(self._cube.axis.index(origin) + 1, self._cube.axis.index(last_checkin) + 1)
        y_hat = roll.as_of(last_checkin).tail(t, 0)  # (C, T): logged so far + every predicted day
        dates = [self._cube.axis.date(int(i)) for i in t]
        return pl.DataFrame(
            {
                "city_code": np.repeat(self._cube.city_codes, len(t)),
                "checkin": dates * self._cube.n_cities,
                "y_hat": y_hat.reshape(-1),
            }
        ).with_columns(pl.col("checkin").cast(pl.Date))
