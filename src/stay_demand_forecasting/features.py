"""As-of feature builders.

A *snapshot* is the grid ``cities × horizons`` seen from one origin ``o``: row ``(c, h)`` describes
check-in ``t = o + h``. Every builder receives an :class:`~.cube.AsOfView` (which cannot read
searches logged after ``o``) and returns named ``(n_cities, n_horizons)`` arrays.

Count-like features are also emitted relative to the city ``base`` level (``*_rel``) so that one
global model can share structure across cities whose volumes differ by orders of magnitude.
"""

from __future__ import annotations

import warnings
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import polars as pl

from .cube import AsOfView, SearchCube

YEAR = 364  # 52 weeks: "same weekday last year"
Features = dict[str, np.ndarray]


@dataclass(frozen=True)
class SnapshotGrid:
    """Check-in indices ``t = origin + h`` for the horizons of one snapshot."""

    origin_idx: int
    horizons: np.ndarray
    base: np.ndarray  # (n_cities,) scale of each city, computed once per origin

    @property
    def t_idx(self) -> np.ndarray:
        return self.origin_idx + self.horizons


# ---------------------------------------------------------------------------- shared helpers
def recent_level(view: AsOfView, days: int, offset: int = 0) -> np.ndarray:
    """Mean final demand per city over the ``days`` completed check-ins ending ``offset`` days before origin."""
    t = view.origin_idx - offset - np.arange(days)
    return np.nanmean(view.demand(t), axis=1)


def city_base(view: AsOfView, statistic: str = "mean") -> np.ndarray:
    """Scale used to normalise counts and the target: 28-day level (+1 to stay positive).

    median is robust to short shocks (e.g. the June-2025 exodus spike) that inflate the mean.
    """
    demand = view.demand(view.origin_idx - np.arange(28))
    level = np.nanmedian(demand, axis=1) if statistic == "median" else np.nanmean(demand, axis=1)
    return np.nan_to_num(level, nan=0.0) + 1.0


def _broadcast(values: np.ndarray, n_cities: int, n_h: int) -> np.ndarray:
    values = np.asarray(values, dtype=np.float64)
    if values.ndim == 1 and values.shape[0] == n_cities:
        return np.repeat(values[:, None], n_h, axis=1)
    return np.broadcast_to(values, (n_cities, n_h)).copy()


def _ratio(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, num / den, np.nan)


class FeatureBuilder(ABC):
    """One coherent group of as-of features."""

    #: names fed to the ML model (other outputs are auxiliary, e.g. used by baselines)
    model_features: tuple[str, ...] = ()

    @abstractmethod
    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features: ...


# ---------------------------------------------------------------------------- builders
class ObservedFeatures(FeatureBuilder):
    """What is already on the books for the target check-in and how fast it is arriving."""

    model_features = ("h", "obs_rel", "obs1_rel", "obs3_rel", "obs7_rel", "obs_prev7_rel", "obs_accel", "log_base")

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        t, h = grid.t_idx, grid.horizons
        base = grid.base[:, None]
        obs = view.tail(t, h)
        obs7 = view.window(t, h, h + 6)
        prev7 = view.window(t, h + 7, h + 13)
        return {
            "h": _broadcast(h, view.n_cities, len(h)),
            "obs": obs,
            "base": np.repeat(base, len(h), axis=1),
            "log_base": np.repeat(np.log(base), len(h), axis=1),
            "obs_rel": obs / base,
            "obs1_rel": view.window(t, h, h) / base,
            "obs3_rel": view.window(t, h, h + 2) / base,
            "obs7_rel": obs7 / base,
            "obs_prev7_rel": prev7 / base,
            "obs_accel": (obs7 + 1.0) / (prev7 + 1.0),
        }


class CompletionCurveFeatures(FeatureBuilder):
    """Multiplicative pickup: share of final demand typically observed at horizon ``h``.

    ``F_c(h)`` is estimated on the last ``window`` completed check-ins and shrunk
    city → province → national with a pseudo-count ``kappa`` (in searches), then adjusted for
    the check-in weekday using the national weekday-specific curve.
    """

    model_features = ("curve_f", "curve_nat", "pickup_mult_rel", "pickup_rem_rel")

    def __init__(self, province_idx: np.ndarray, checkin_dow: np.ndarray, window: int, kappa: float) -> None:
        self._prov = province_idx
        self._n_prov = int(province_idx.max()) + 1
        self._dow = checkin_dow  # weekday of every index on the cube axis
        self._window = window
        self._kappa = kappa

    def components(self, view: AsOfView, grid: SnapshotGrid) -> dict[str, np.ndarray]:
        """Every intermediate of the curve: raw and shrunk curves, weights and weekday curves.

        ``build`` uses these; the docs' worked example (reporting/feature_explainer.py) shows them.
        """
        h, t = grid.horizons, grid.t_idx
        past = view.origin_idx - np.arange(self._window)
        observed = view.tail(past[:, None], h[None, :])  # (C, W, H)  searches at lead ≥ h
        final = view.demand(past)  # (C, W)
        num, den = np.nansum(observed, axis=1), np.nansum(final, axis=1)

        f_nat = num.sum(0) / den.sum()
        num_p = np.zeros((self._n_prov, len(h)))
        den_p = np.zeros(self._n_prov)
        np.add.at(num_p, self._prov, num)
        np.add.at(den_p, self._prov, den)
        # hierarchical shrinkage (empirical Bayes): kappa pseudo-searches of the parent curve
        f_prov = (num_p + self._kappa * f_nat) / (den_p[:, None] + self._kappa)
        f_city = (num + self._kappa * f_prov[self._prov]) / (den[:, None] + self._kappa)

        # weekday adjustment: national curve of past check-ins on each weekday, relative to all days
        past_dow = self._dow[past]
        f_by_dow = np.full((7, len(h)), np.nan)
        for d in range(7):
            same = past_dow == d
            f_by_dow[d] = np.nansum(observed[:, same, :], axis=(0, 1)) / max(np.nansum(final[:, same]), 1.0)
        f_dow = f_by_dow[self._dow[t], np.arange(len(h))]
        with np.errstate(divide="ignore", invalid="ignore"):
            adj = np.where(f_nat > 0, f_dow / f_nat, 1.0)
            f_city_raw = num / den[:, None]
        return {
            "num": num,
            "den": den,
            "f_nat": f_nat,
            "f_prov": f_prov,
            "den_prov": den_p,
            "f_city_raw": f_city_raw,
            "f_city": f_city,
            "f_by_dow": f_by_dow,
            "f_dow": f_dow,
            "adj": adj,
            "curve": np.clip(f_city * adj[None, :], 1e-3, 1.0),
        }

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        h, t = grid.horizons, grid.t_idx
        parts = self.components(view, grid)
        curve = parts["curve"]
        base = grid.base[:, None]
        obs = view.tail(t, h)
        mult = obs / curve
        return {
            "curve_f": curve,
            "curve_nat": _broadcast(parts["f_dow"], view.n_cities, len(h)),
            "pickup_mult": mult,
            "pickup_mult_rel": mult / base,
            "pickup_rem_rel": (mult - obs) / base,
        }


class AdditivePickupFeatures(FeatureBuilder):
    """Additive pickup and same-weekday level from the last four completed same-weekday check-ins."""

    model_features = ("add_rem_rel", "lvl_dow_rel")

    def __init__(self, n_weeks: int = 4) -> None:
        self._n_weeks = n_weeks

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        h, t = grid.horizons, grid.t_idx
        k = np.ceil(h / 7).astype(int)[None, :] + np.arange(self._n_weeks)[:, None]  # (K, H)
        past = t[None, :] - 7 * k
        final = view.tail(past, 0)  # (C, K, H)
        remaining = final - view.tail(past, np.broadcast_to(h, past.shape))
        base = grid.base[:, None]
        add_rem = np.nanmean(remaining, axis=1)
        lvl_dow = np.nanmean(final, axis=1)
        return {
            "add_rem": add_rem,
            "lvl_dow": lvl_dow,
            "add_rem_rel": add_rem / base,
            "lvl_dow_rel": lvl_dow / base,
        }


class LevelFeatures(FeatureBuilder):
    """Recent demand level, momentum and sparsity of each city (completed check-ins only)."""

    model_features = ("lvl7_rel", "trend_28_56", "zero_share28")

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_h = len(grid.horizons)
        t = view.origin_idx - np.arange(28)
        last28 = view.demand(t)
        lvl7 = recent_level(view, 7)
        lvl28 = np.nanmean(last28, axis=1)
        prev28 = recent_level(view, 28, offset=28)
        base = grid.base
        return {
            "lvl7_rel": _broadcast(lvl7 / base, view.n_cities, n_h),
            "trend_28_56": _broadcast((lvl28 + 1) / (np.nan_to_num(prev28) + 1), view.n_cities, n_h),
            "zero_share28": _broadcast(np.mean(last28 == 0, axis=1), view.n_cities, n_h),
        }


class SeasonalFeatures(FeatureBuilder):
    """Same-weekday-last-year demand, last year's pace at the same lead and YoY growth."""

    model_features = (
        "season_ratio",
        "obs_ly_rel",
        "growth_city",
        "growth_nat",
        "pace_nat",
        "yoy_fc_rel",
    )

    def __init__(self, kappa: float) -> None:
        self._kappa = kappa

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        h, t = grid.horizons, grid.t_idx
        n_c, n_h = view.n_cities, len(h)
        t_ly = t - YEAR
        y_ly = np.nanmean(np.stack([view.tail(t_ly + d, 0) for d in (-7, 0, 7)]), axis=0)
        obs_ly = view.tail(t_ly, h)

        # YoY growth over the last 28 completed days, compared day-by-day with the same weekdays a year
        # earlier; only days that exist in the data a year back are matched (early origins have fewer).
        days = np.arange(28)
        now = view.demand(view.origin_idx - days)
        last_year = view.tail(view.origin_idx - YEAR - days, 0)
        matched = np.isfinite(last_year[0])
        if matched.sum() >= 7:
            sum_now, sum_ly = now[:, matched].sum(1), last_year[:, matched].sum(1)
            g_nat = sum_now.sum() / max(sum_ly.sum(), 1.0)
            g_city = (sum_now + self._kappa * g_nat) / (sum_ly + self._kappa)
            lvl_ly = sum_ly / matched.sum() + 1.0
        else:
            g_nat, g_city, lvl_ly = np.nan, np.full(n_c, np.nan), np.full(n_c, np.nan)

        base = grid.base
        obs = view.tail(t, h)
        nat_obs_ly = np.where(np.isfinite(obs_ly).any(0), np.nansum(obs_ly, axis=0), np.nan)
        yoy_fc = y_ly * g_city[:, None]
        return {
            "yoy_fc": yoy_fc,
            "yoy_fc_rel": yoy_fc / base[:, None],
            "season_ratio": y_ly / lvl_ly[:, None],
            "obs_ly_rel": obs_ly / lvl_ly[:, None],
            "growth_city": _broadcast(g_city, n_c, n_h),
            "growth_nat": np.full((n_c, n_h), g_nat),
            "pace_nat": _broadcast(_ratio(obs.sum(0), nat_obs_ly), n_c, n_h),
        }


class MarketFeatures(FeatureBuilder):
    """Province- and country-wide booked-ahead indices for the same check-in date."""

    model_features = ("nat_obs_rel", "prov_obs_rel", "city_vs_prov")

    def __init__(self, province_idx: np.ndarray) -> None:
        self._prov = province_idx
        self._n_prov = int(province_idx.max()) + 1

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        h, t = grid.horizons, grid.t_idx
        n_c, n_h = view.n_cities, len(h)
        obs = view.tail(t, h)
        base = grid.base
        prov_obs = np.zeros((self._n_prov, n_h))
        prov_base = np.zeros(self._n_prov)
        np.add.at(prov_obs, self._prov, obs)
        np.add.at(prov_base, self._prov, base)
        prov_rel = prov_obs / prov_base[:, None]
        return {
            "nat_obs_rel": _broadcast(obs.sum(0) / base.sum(), n_c, n_h),
            "prov_obs_rel": prov_rel[self._prov],
            "city_vs_prov": (obs / base[:, None] + 0.01) / (prov_rel[self._prov] + 0.01),
        }


class CalendarFeatures(FeatureBuilder):
    """Check-in day type from the published calendar, plus the origin weekday."""

    COLUMNS = (
        "dow",
        "jalali_month",
        "jalali_day",
        "is_holiday",
        "is_off",
        "next_day_off",
        "prev_day_off",
        "off_next3",
        "is_bridge",
        "days_to_holiday",
        "days_since_holiday",
        "is_yalda",
        "is_nowruz",
    )
    model_features = (*COLUMNS, "origin_dow")

    def __init__(self, calendar_frame: pl.DataFrame) -> None:
        """``calendar_frame`` has one row per cube-axis day, in axis order."""
        self._table = {c: calendar_frame[c].to_numpy().astype(np.float64) for c in self.COLUMNS}

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        out = {c: _broadcast(v[grid.t_idx], n_c, n_h) for c, v in self._table.items()}
        out["origin_dow"] = np.full((n_c, n_h), self._table["dow"][grid.origin_idx])
        return out


class StaticCityFeatures(FeatureBuilder):
    """Time-invariant metadata: province, coordinates (and optionally the city id)."""

    def __init__(self, cities: pl.DataFrame, province_idx: np.ndarray, use_city_category: bool) -> None:
        self._prov = province_idx.astype(np.float64)
        self._lat = cities["lat"].to_numpy()
        self._lon = cities["long"].to_numpy()
        self._city = np.arange(cities.height, dtype=np.float64)
        self.model_features = ("province", "lat", "lon") + (("city_id",) if use_city_category else ())

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        return {
            "province": _broadcast(self._prov, n_c, n_h),
            "lat": _broadcast(self._lat, n_c, n_h),
            "lon": _broadcast(self._lon, n_c, n_h),
            "city_id": _broadcast(self._city, n_c, n_h),
        }


# ---------------------------------------------------------------------------- composition
class SnapshotBuilder:
    """Runs every builder for a set of origins and flattens the result into a Polars frame."""

    KEYS = ("origin", "city_code", "checkin")

    def __init__(
        self, cube: SearchCube, builders: Sequence[FeatureBuilder], max_horizon: int, base_statistic: str = "mean"
    ) -> None:
        self._cube = cube
        self._base_statistic = base_statistic
        self._builders = list(builders)
        self._horizons = np.arange(1, max_horizon + 1)

    @property
    def model_features(self) -> list[str]:
        names: list[str] = []
        for b in self._builders:
            names.extend(n for n in b.model_features if n not in names)
        return names

    def build(self, origin: date) -> pl.DataFrame:
        view = self._cube.as_of(origin)
        horizons = self._horizons[view.origin_idx + self._horizons < self._cube.axis.size]
        grid = SnapshotGrid(view.origin_idx, horizons, city_base(view, self._base_statistic))
        feats: Features = {}
        with warnings.catch_warnings():  # all-NaN slices (no history yet) are expected → NaN feature
            warnings.simplefilter("ignore", category=RuntimeWarning)
            for builder in self._builders:
                feats.update(builder.build(view, grid))
        n_c, n_h = self._cube.n_cities, len(horizons)
        checkins = [self._cube.axis.date(i) for i in grid.t_idx]
        frame = pl.DataFrame(
            {
                "origin": [origin] * (n_c * n_h),
                "city_code": np.repeat(self._cube.city_codes, n_h),
                "checkin": checkins * n_c,
                **{k: v.reshape(-1).astype(np.float32) for k, v in feats.items()},
            }
        )
        return frame.with_columns(pl.col("origin").cast(pl.Date), pl.col("checkin").cast(pl.Date))

    def build_many(self, origins: Sequence[date]) -> pl.DataFrame:
        return pl.concat([self.build(o) for o in origins], how="vertical")


class LabelBuilder:
    """Attaches final demand ``y`` and remaining pickup ``R = y − O`` to snapshot rows.

    Uses the full cube, so it is the *only* place where post-origin searches are read, and only
    for check-ins that are complete at ``label_cutoff``.
    """

    def __init__(self, cube: SearchCube) -> None:
        self._cube = cube

    def attach(self, frame: pl.DataFrame, label_cutoff: date) -> pl.DataFrame:
        """Adds ``y`` and ``remaining``; rows with ``checkin > label_cutoff`` get nulls."""
        demand = self._cube.final_demand(np.arange(self._cube.axis.index(label_cutoff) + 1))  # (C, T)
        c_pos = {int(c): i for i, c in enumerate(self._cube.city_codes)}
        c_idx = frame["city_code"].replace_strict(c_pos, return_dtype=pl.Int64).to_numpy()
        t_idx = (frame["checkin"] - self._cube.axis.start).dt.total_days().to_numpy()
        known = t_idx < demand.shape[1]
        y = np.full(frame.height, np.nan)
        y[known] = demand[c_idx[known], t_idx[known]]
        return frame.with_columns(y=pl.Series(y, dtype=pl.Float64).fill_nan(None)).with_columns(
            remaining=pl.col("y") - pl.col("obs")
        )
