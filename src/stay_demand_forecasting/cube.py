"""Dense search cube ``[city, check-in, lead]`` and the leakage-proof ``AsOfView``.

Every feature in this project is a sum of searches over some lead window for some check-in.
With ``tail[c, t, l] = Σ_{L ≥ l} counts[c, t, L]`` any such sum is one array lookup:

* searches already logged at origin ``o`` for check-in ``t`` (``h = t - o``) = ``tail[c, t, h]``
* searches logged in the last ``k`` days                                 = ``tail[c, t, h] - tail[c, t, h + k]``
* final demand of a completed check-in                                   = ``tail[c, t, 0]``

A cell ``(t, l)`` corresponds to ``log_date = t - l``. It is visible at origin ``o`` iff
``t - l ≤ o`` ⇔ ``l ≥ t - o``. ``AsOfView`` enforces that rule on *every* read and raises
``LeakageError`` otherwise, so feature code cannot accidentally look into the future.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import polars as pl


class LeakageError(RuntimeError):
    """Raised when code asks for searches logged after the as-of origin."""


@dataclass(frozen=True)
class DateAxis:
    """Contiguous daily axis ``start, start+1, …`` of length ``size``."""

    start: date
    size: int

    def index(self, d: date) -> int:
        return (d - self.start).days

    def date(self, i: int) -> date:
        return self.start + timedelta(days=int(i))

    def dates(self) -> list[date]:
        return [self.date(i) for i in range(self.size)]


class SearchCube:
    """Immutable dense tensor of search counts with pre-computed tail sums."""

    def __init__(self, counts: np.ndarray, city_codes: np.ndarray, axis: DateAxis, last_log_date: date) -> None:
        if counts.shape != (len(city_codes), axis.size, counts.shape[2]):
            raise ValueError("counts shape does not match city/date axes")
        self._city_codes = np.asarray(city_codes)
        self._axis = axis
        self._max_lead = counts.shape[2] - 1
        self._last_log_idx = axis.index(last_log_date)
        tail = np.zeros((counts.shape[0], counts.shape[1], counts.shape[2] + 1), dtype=np.int32)
        tail[:, :, :-1] = np.cumsum(counts[:, :, ::-1], axis=2, dtype=np.int64)[:, :, ::-1]
        tail.setflags(write=False)
        self._tail = tail

    # ------------------------------------------------------------------ construction
    @classmethod
    def from_searches(
        cls,
        searches: pl.DataFrame,
        city_codes: np.ndarray,
        first_checkin: date,
        last_checkin: date,
        max_lead: int,
    ) -> SearchCube:
        axis = DateAxis(first_checkin, (last_checkin - first_checkin).days + 1)
        city_pos = {int(c): i for i, c in enumerate(city_codes)}
        df = searches.with_columns(
            c=pl.col("city_code").replace_strict(city_pos, return_dtype=pl.Int64),
            t=(pl.col("checkin") - pl.lit(first_checkin)).dt.total_days(),
            lead=(pl.col("checkin") - pl.col("log_date")).dt.total_days(),
        ).filter(pl.col("t").is_between(0, axis.size - 1))
        counts = np.zeros((len(city_codes), axis.size, max_lead + 1), dtype=np.int32)
        index = (df["c"].to_numpy(), df["t"].to_numpy(), df["lead"].to_numpy())
        np.add.at(counts, index, df["search_count"].to_numpy().astype(np.int32))
        return cls(counts, city_codes, axis, last_log_date=searches["log_date"].max())

    # ------------------------------------------------------------------ properties
    @property
    def city_codes(self) -> np.ndarray:
        return self._city_codes

    @property
    def axis(self) -> DateAxis:
        return self._axis

    @property
    def max_lead(self) -> int:
        return self._max_lead

    @property
    def n_cities(self) -> int:
        return len(self._city_codes)

    @property
    def last_log_date(self) -> date:
        return self._axis.date(self._last_log_idx)

    # ------------------------------------------------------------------ access
    def as_of(self, origin: date) -> AsOfView:
        """Information set available at the end of ``origin`` (log_date ≤ origin)."""
        if origin > self.last_log_date:
            raise LeakageError(f"origin {origin} is after the last logged day {self.last_log_date}")
        return AsOfView(self, self._axis.index(origin))

    def final_demand(self, t_idx: np.ndarray) -> np.ndarray:
        """Total demand ``y[c, t]`` — for *labels only*; never pass to feature code."""
        t_idx = np.asarray(t_idx)
        if np.any(t_idx > self._last_log_idx):
            raise LeakageError("final demand requested for check-ins that are not complete yet")
        return self._gather(t_idx, np.zeros_like(t_idx))

    def logged_at(self, c_idx: np.ndarray, t_idx: np.ndarray, lead: np.ndarray) -> np.ndarray:
        """Searches of city ``c`` for check-in ``t`` logged at exactly ``lead`` — for *labels only*.

        NaN where that log day (``t − lead``) is after the last logged day or ``t`` is off the axis.
        """
        c_idx, t_idx, lead = np.broadcast_arrays(np.asarray(c_idx), np.asarray(t_idx), np.asarray(lead))
        ok = (t_idx >= 0) & (t_idx < self._axis.size) & (lead >= 0) & (t_idx - lead <= self._last_log_idx)
        safe_t, safe_l = np.where(ok, t_idx, 0), np.clip(lead, 0, self._max_lead)
        values = self._tail[c_idx, safe_t, safe_l].astype(np.float64) - self._tail[c_idx, safe_t, safe_l + 1]
        return np.where(ok, values, np.nan)

    def _gather(self, t_idx: np.ndarray, lead: np.ndarray) -> np.ndarray:
        t_idx, lead = np.broadcast_arrays(np.asarray(t_idx), np.asarray(lead))
        valid = (t_idx >= 0) & (t_idx < self._axis.size)
        safe_t = np.where(valid, t_idx, 0)
        safe_l = np.clip(lead, 0, self._max_lead + 1)
        out = self._tail[:, safe_t, safe_l].astype(np.float64)
        out[:, ~valid] = np.nan
        return out


class AsOfView:
    """Read-only window on a ``SearchCube`` restricted to ``log_date ≤ origin``.

    All methods return arrays shaped ``(n_cities, *index_shape)``; check-ins outside the
    cube's date axis yield ``NaN`` (e.g. "same day last year" before the data starts).
    """

    def __init__(self, cube: SearchCube, origin_idx: int) -> None:
        self._cube = cube
        self._origin_idx = origin_idx

    @property
    def origin(self) -> date:
        return self._cube.axis.date(self._origin_idx)

    @property
    def origin_idx(self) -> int:
        return self._origin_idx

    @property
    def n_cities(self) -> int:
        return self._cube.n_cities

    def tail(self, t_idx: np.ndarray | int, lead: np.ndarray | int) -> np.ndarray:
        """Searches for check-in ``t`` logged at lead ≥ ``lead`` (must be visible at the origin)."""
        t_idx, lead = np.broadcast_arrays(np.asarray(t_idx), np.asarray(lead))
        if np.any(lead < t_idx - self._origin_idx):
            raise LeakageError(f"read of searches logged after origin {self.origin}")
        return self._cube._gather(t_idx, lead)

    def window(self, t_idx: np.ndarray | int, lead_lo: np.ndarray | int, lead_hi: np.ndarray | int) -> np.ndarray:
        """Searches for check-in ``t`` logged at leads ``lead_lo … lead_hi`` (inclusive)."""
        return self.tail(t_idx, lead_lo) - self.tail(t_idx, np.asarray(lead_hi) + 1)

    def observed(self, t_idx: np.ndarray | int) -> np.ndarray:
        """Everything logged so far for check-in ``t`` (complete if ``t ≤ origin``)."""
        t_idx = np.asarray(t_idx)
        return self.tail(t_idx, np.maximum(t_idx - self._origin_idx, 0))

    def demand(self, t_idx: np.ndarray | int) -> np.ndarray:
        """Final demand of check-ins that are already complete at the origin."""
        t_idx = np.asarray(t_idx)
        if np.any(t_idx > self._origin_idx):
            raise LeakageError("demand() is only defined for check-ins on or before the origin")
        return self.tail(t_idx, 0)
