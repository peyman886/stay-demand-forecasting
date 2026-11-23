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
from typing import ClassVar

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

    def __init__(
        self,
        province_idx: np.ndarray,
        checkin_dow: np.ndarray,
        window: int,
        kappa: float,
        parent: str = "province",
        n_clusters: int = 6,
        min_cluster_searches: float = 2000.0,
    ) -> None:
        if parent not in ("province", "cluster"):
            raise ValueError(f"curve parent must be 'province' or 'cluster', got {parent!r}")
        self._prov = province_idx
        self._n_prov = int(province_idx.max()) + 1
        self._dow = checkin_dow  # weekday of every index on the cube axis
        self._window = window
        self._kappa = kappa
        self._parent = parent
        self._k = n_clusters
        self._min_searches = min_cluster_searches

    def curve_clusters(self, num: np.ndarray, den: np.ndarray) -> np.ndarray:
        """Groups cities by the *shape* of their completion curve (model study, ``parent="cluster"``).

        Weighted k-means (weight = searches in the window) on the raw curves of cities with enough data,
        started from quantiles of their mid-horizon share so it is deterministic. Cities with too little data
        join the cluster closest to their province's pooled curve. Refitted at every origin from that origin's
        data only (no leakage).
        """
        with np.errstate(divide="ignore", invalid="ignore"):
            raw = num / den[:, None]
        ok = den >= self._min_searches
        x, w = raw[ok], den[ok]
        mid = x[:, x.shape[1] // 2]
        k = min(self._k, int(ok.sum()))
        centers = np.stack([x[np.argmin(np.abs(mid - q))] for q in np.quantile(mid, (np.arange(k) + 0.5) / k)])
        for _ in range(30):
            labels = np.argmin(((x[:, None, :] - centers[None]) ** 2).sum(-1), axis=1)
            for j in range(k):
                if (labels == j).any():
                    centers[j] = np.average(x[labels == j], axis=0, weights=w[labels == j])
        out = np.empty(len(den), dtype=np.int64)
        out[ok] = labels
        num_p, den_p = np.zeros((self._n_prov, num.shape[1])), np.zeros(self._n_prov)
        np.add.at(num_p, self._prov, num)
        np.add.at(den_p, self._prov, den)
        prov_curve = num_p / np.maximum(den_p, 1.0)[:, None]
        nearest = np.argmin(((prov_curve[:, None, :] - centers[None]) ** 2).sum(-1), axis=1)
        out[~ok] = nearest[self._prov[~ok]]
        return out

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
        parent = self._prov if self._parent == "province" else self.curve_clusters(num, den)
        n_parent = int(parent.max()) + 1
        num_p = np.zeros((n_parent, len(h)))
        den_p = np.zeros(n_parent)
        np.add.at(num_p, parent, num)
        np.add.at(den_p, parent, den)
        # hierarchical shrinkage (empirical Bayes): kappa pseudo-searches of the parent curve
        f_prov = (num_p + self._kappa * f_nat) / (den_p[:, None] + self._kappa)
        f_city = (num + self._kappa * f_prov[parent]) / (den[:, None] + self._kappa)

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
    """Time-invariant metadata: province, coordinates (and optionally the city id).

    ``province`` and ``city_id`` are the data's own codes and LightGBM treats them as categorical: a split sends
    a *set* of codes one way, so their numeric order means nothing. Using the codes (not a row position) keeps
    every id stable when ``cities.csv`` gains or loses a city, so a saved model would still point at the right
    city. A code the model never trained on is not an error: LightGBM sends an unseen category down the "other"
    side of every split, and the city is forecast from its own level, curve and coordinates (E11).
    """

    def __init__(self, cities: pl.DataFrame, use_city_category: bool) -> None:
        self._prov = cities["province_code"].to_numpy().astype(np.float64)
        self._lat = cities["lat"].to_numpy()
        self._lon = cities["long"].to_numpy()
        self._city = cities["city_code"].to_numpy().astype(np.float64)
        self.model_features = ("province", "lat", "lon") + (("city_id",) if use_city_category else ())

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        return {
            "province": _broadcast(self._prov, n_c, n_h),
            "lat": _broadcast(self._lat, n_c, n_h),
            "lon": _broadcast(self._lon, n_c, n_h),
            "city_id": _broadcast(self._city, n_c, n_h),
        }


# ---------------------------------------------------------------------------- candidate groups
# Ideas from the research review (task/research). Each group is switched on by name in
# ``features.extra_groups``; scripts/feature_study.py measures what each one adds on the tuning folds.
class LeadMixFeatures(FeatureBuilder):
    """How the searches already on the books are spread over lead time (lead-bucket split of ``O``)."""

    model_features = ("obs_early_rel", "obs_far_rel", "obs_fresh_share")

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        t, h = grid.t_idx, grid.horizons
        base = grid.base[:, None]
        obs = view.tail(t, h)
        return {
            "obs_early_rel": view.window(t, h + 14, h + 29) / base,
            "obs_far_rel": view.tail(t, h + 30) / base,
            "obs_fresh_share": _ratio(view.window(t, h, h + 6), obs),
        }


class ActivityFeatures(FeatureBuilder):
    """Searches *logged* in the last days for any check-in of the city (log-date momentum).

    Only check-ins up to ``horizon_cap`` days after each log day are counted, so the definition is the
    same at every origin (at the real cutoff the cube ends 30 days ahead).
    """

    model_features = ("city_act7_rel", "city_act_accel", "nat_act_yoy")

    def __init__(self, max_lead: int, horizon_cap: int) -> None:
        self._max_lead = max_lead
        self._cap = horizon_cap

    def logged(self, view: AsOfView, back_lo: int, back_hi: int) -> np.ndarray:
        """Per city: searches logged on days ``origin − back_hi … origin − back_lo`` (NaN if before the data)."""
        o = view.origin_idx
        last_day, first_day = o - back_lo, o - back_hi
        t = np.arange(first_day, last_day + self._cap + 1)
        lo = np.maximum(t - last_day, 0)
        hi = np.minimum(t - first_day, self._max_lead)
        return view.window(t, lo, hi).sum(axis=1)

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        now, prev = self.logged(view, 0, 6), self.logged(view, 7, 13)
        last_year = self.logged(view, YEAR, YEAR + 6)
        nat_yoy = now.sum() / last_year.sum() if np.isfinite(last_year).all() and last_year.sum() > 0 else np.nan
        return {
            "city_act7_rel": _broadcast(now / (7.0 * grid.base), n_c, n_h),
            "city_act_accel": _broadcast((now + 1.0) / (prev + 1.0), n_c, n_h),
            "nat_act_yoy": np.full((n_c, n_h), nat_yoy),
        }


class PaceFeatures(FeatureBuilder):
    """Pace vs last year at the same lead, for the city and its province (shrunk to the parent pace)."""

    model_features = ("pace_city", "pace_prov")

    def __init__(self, province_idx: np.ndarray, kappa_city: float = 50.0, kappa_prov: float = 500.0) -> None:
        self._prov = province_idx
        self._n_prov = int(province_idx.max()) + 1
        self._k_city, self._k_prov = kappa_city, kappa_prov

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        t, h = grid.t_idx, grid.horizons
        obs, obs_ly = view.tail(t, h), view.tail(t - YEAR, h)
        known = np.isfinite(obs_ly).all(axis=0)  # last year inside the data for this horizon
        ly = np.nan_to_num(obs_ly)
        nat = np.where(known, obs.sum(0) / np.maximum(ly.sum(0), 1.0), np.nan)
        prov_obs = np.zeros((self._n_prov, len(h)))
        prov_ly = np.zeros((self._n_prov, len(h)))
        np.add.at(prov_obs, self._prov, obs)
        np.add.at(prov_ly, self._prov, ly)
        pace_prov = (prov_obs + self._k_prov * nat) / (prov_ly + self._k_prov)
        pace_city = (obs + self._k_city * pace_prov[self._prov]) / (ly + self._k_city)
        return {"pace_city": np.where(known, pace_city, np.nan), "pace_prov": pace_prov[self._prov]}


class LongLevelFeatures(FeatureBuilder):
    """Longer memories of the city level: 90/365-day means, sparsity, share of the market, 8-week weekday mean."""

    model_features = (
        "lvl90_rel",
        "lvl365_rel",
        "zero_share90",
        "trend_28_112",
        "lvl_dow8_rel",
        "city_share28",
        "share_trend",
    )

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        h, t = grid.horizons, grid.t_idx
        n_c, n_h = view.n_cities, len(h)
        year = view.demand(view.origin_idx - np.arange(365))  # NaN before the data starts
        lvl28 = np.nanmean(year[:, :28], axis=1)
        lvl90 = np.nanmean(year[:, :90], axis=1)
        lvl365 = np.nanmean(year, axis=1)
        prev84 = np.nanmean(year[:, 28:112], axis=1)
        d90 = year[:, :90]
        zero90 = np.nanmean(np.where(np.isfinite(d90), d90 == 0, np.nan), axis=1)
        share28 = lvl28 / np.nansum(lvl28)
        share365 = lvl365 / np.nansum(lvl365)
        k = np.ceil(h / 7).astype(int)[None, :] + np.arange(8)[:, None]  # 8 completed same-weekday check-ins
        lvl_dow8 = np.nanmean(view.tail(t[None, :] - 7 * k, 0), axis=1)
        base = grid.base
        return {
            "lvl90_rel": _broadcast(lvl90 / base, n_c, n_h),
            "lvl365_rel": _broadcast(lvl365 / base, n_c, n_h),
            "zero_share90": _broadcast(zero90, n_c, n_h),
            "trend_28_112": _broadcast((lvl28 + 1.0) / (np.nan_to_num(prev84) + 1.0), n_c, n_h),
            "lvl_dow8_rel": lvl_dow8 / base[:, None],
            "city_share28": _broadcast(share28, n_c, n_h),
            "share_trend": _broadcast((share28 + 1e-6) / (share365 + 1e-6), n_c, n_h),
        }


class CalendarExtraFeatures(FeatureBuilder):
    """More day-type detail: holiday-as-weekend weekday, length of the off block, religious periods,
    and how many off days fall inside the remaining search window."""

    COLUMNS = ("dow_eff", "off_block_len", "is_ramadan", "is_mourning")
    model_features = (*COLUMNS, "log_off_days")

    def __init__(self, calendar_frame: pl.DataFrame) -> None:
        self._table = {c: calendar_frame[c].to_numpy().astype(np.float64) for c in self.COLUMNS}
        self._off_cum = np.cumsum(calendar_frame["is_off"].to_numpy().astype(np.float64))

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        out = {c: _broadcast(v[grid.t_idx], n_c, n_h) for c, v in self._table.items()}
        # off days among the log days still to come (origin+1 … check-in): when the remaining searches arrive
        out["log_off_days"] = _broadcast(self._off_cum[grid.t_idx] - self._off_cum[grid.origin_idx], n_c, n_h)
        return out


class LastYearAlignFeatures(FeatureBuilder):
    """Last year's demand on the same Jalali date and on the same Hijri date (lunar holidays move ~11 days)."""

    model_features = ("ly_jalali_rel", "ly_hijri_rel")
    LUNAR_YEAR = 354

    def __init__(self, jalali_ly_idx: np.ndarray) -> None:
        self._jalali_ly = jalali_ly_idx  # index of the same Jalali day one year earlier, per cube-axis day

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        t = grid.t_idx
        lvl_ly = np.nanmean(view.tail(view.origin_idx - YEAR - np.arange(28), 0), axis=1) + 1.0
        return {
            "ly_jalali_rel": view.tail(self._jalali_ly[t], 0) / lvl_ly[:, None],
            "ly_hijri_rel": view.tail(t - self.LUNAR_YEAR, 0) / lvl_ly[:, None],
        }


class GeoFeatures(FeatureBuilder):
    """Distances that the coordinates only imply: to Tehran (the main source market), to the nearest
    big city, and how many other cities lie within 50 km (destination clusters)."""

    model_features = ("dist_tehran", "dist_metro", "neighbors_50km")
    METROS: ClassVar[dict[str, tuple[float, float]]] = {  # lat, lon
        "Tehran": (35.6892, 51.3890),
        "Mashhad": (36.2605, 59.6168),
        "Isfahan": (32.6546, 51.6680),
        "Tabriz": (38.0800, 46.2919),
        "Shiraz": (29.5918, 52.5837),
    }

    def __init__(self, cities: pl.DataFrame) -> None:
        lat, lon = cities["lat"].to_numpy(), cities["long"].to_numpy()
        metros = np.array(list(self.METROS.values()))
        to_metro = self.haversine(lat[:, None], lon[:, None], metros[None, :, 0], metros[None, :, 1])
        pairwise = self.haversine(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
        self._values = {
            "dist_tehran": to_metro[:, 0],
            "dist_metro": to_metro.min(axis=1),
            "neighbors_50km": (pairwise <= 50.0).sum(axis=1) - 1.0,
        }

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2) -> np.ndarray:
        """Great-circle distance in km."""
        p1, p2 = np.radians(lat1), np.radians(lat2)
        a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
        return 2 * 6371.0 * np.arcsin(np.sqrt(a))

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        return {k: _broadcast(v, n_c, n_h) for k, v in self._values.items()}


class CurveDriftFeatures(FeatureBuilder):
    """Is the booking window changing? Recent vs 56-day national curve, a chain-ladder curve that also
    uses check-ins still in the future (advanced pickup), and how early the city books (its F at 14 days)."""

    model_features = ("curve_drift", "curve_cl_ratio", "city_f14")

    def __init__(self, province_idx: np.ndarray, window: int, kappa: float, short_window: int = 14) -> None:
        self._prov = province_idx
        self._n_prov = int(province_idx.max()) + 1
        self._window, self._short, self._kappa = window, short_window, kappa

    def _national_curve(self, view: AsOfView, h: np.ndarray, days: int) -> np.ndarray:
        past = view.origin_idx - np.arange(days)
        observed = np.nansum(view.tail(past[:, None], h[None, :]), axis=(0, 1))
        return observed / max(np.nansum(view.demand(past)), 1.0)

    def chain_ladder(self, view: AsOfView, h: np.ndarray, days: int = 28) -> np.ndarray:
        """``F(h) = Π_{l ≤ h} f_l`` with ``f_l = Σ tail(l) / Σ tail(l − 1)`` over the latest ``days`` check-ins
        that have already passed lead ``l − 1`` (they reach into the future: up to ``origin + l − 1``)."""
        o, steps = view.origin_idx, np.arange(1, int(h.max()) + 1)
        t = (o + steps - 1)[None, :] - np.arange(days)[:, None]  # (days, L)
        above = np.nansum(view.tail(t, np.broadcast_to(steps, t.shape)), axis=(0, 1))
        below = np.nansum(view.tail(t, np.broadcast_to(steps - 1, t.shape)), axis=(0, 1))
        curve = np.cumprod(above / np.maximum(below, 1.0))
        return curve[h - 1]

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        h = grid.horizons
        n_c, n_h = view.n_cities, len(h)
        f_long = self._national_curve(view, h, self._window)
        f_short = self._national_curve(view, h, self._short)
        f_cl = self.chain_ladder(view, h)
        # the city's own share observed 14 days ahead, shrunk city → province → national like curve_f
        past = view.origin_idx - np.arange(self._window)
        num = np.nansum(view.tail(past, 14), axis=1)
        den = np.nansum(view.demand(past), axis=1)
        f_nat = num.sum() / max(den.sum(), 1.0)
        num_p, den_p = np.zeros(self._n_prov), np.zeros(self._n_prov)
        np.add.at(num_p, self._prov, num)
        np.add.at(den_p, self._prov, den)
        f_prov = (num_p + self._kappa * f_nat) / (den_p + self._kappa)
        f_city = (num + self._kappa * f_prov[self._prov]) / (den + self._kappa)
        return {
            "curve_drift": _broadcast(_ratio(f_short, f_long), n_c, n_h),
            "curve_cl_ratio": _broadcast(_ratio(f_cl, f_long), n_c, n_h),
            "city_f14": _broadcast(f_city, n_c, n_h),
        }


class CityProfileFeatures(FeatureBuilder):
    """A dense description of how a city behaves, built from its last 365 completed check-ins: a hand-made
    city embedding (E11). Weekend and holiday lift, the level of each season against the year, the share of
    demand searched 14+ days ahead, day-to-day volatility and size.

    Unlike ``city_id`` it means the same thing for every city, so a city the model never trained on still gets
    a meaningful vector as soon as it has some history. Every value is a ratio of the city's own completed
    demand, read through ``AsOfView`` (no future); NaN below ``MIN_SEARCHES`` searches in the year.
    """

    model_features = (
        "prof_weekend",
        "prof_holiday",
        "prof_spring",
        "prof_summer",
        "prof_autumn",
        "prof_winter",
        "prof_early",
        "prof_cv",
        "prof_log_level",
    )
    MIN_SEARCHES = 30.0
    WEEKEND = (5, 6)  # Thursday, Friday (iran_weekday: Saturday = 0)

    def __init__(self, calendar: pl.DataFrame) -> None:
        self._weekend = np.isin(calendar["dow"].to_numpy(), self.WEEKEND)
        self._holiday = calendar["is_holiday"].to_numpy().astype(bool)
        self._season = (calendar["jalali_month"].to_numpy() - 1) // 3  # 0 spring (Farvardin) … 3 winter

    def build(self, view: AsOfView, grid: SnapshotGrid) -> Features:
        n_c, n_h = view.n_cities, len(grid.horizons)
        t = view.origin_idx - np.arange(365)
        t = t[t >= 0]
        dem = view.demand(t)
        mean = dem.mean(axis=1)

        def lift(mask: np.ndarray) -> np.ndarray:
            """Mean demand on the masked days relative to the year's mean (NaN if no such day yet)."""
            return _ratio(dem[:, mask].mean(axis=1), mean) if mask.any() else np.full(n_c, np.nan)

        values = {
            "prof_weekend": lift(self._weekend[t]),
            "prof_holiday": _ratio(dem[:, self._holiday[t]].mean(axis=1), dem[:, ~self._holiday[t]].mean(axis=1))
            if self._holiday[t].any()
            else np.full(n_c, np.nan),
            **{f"prof_{s}": lift(self._season[t] == k) for k, s in enumerate(("spring", "summer", "autumn", "winter"))},
            "prof_early": _ratio(view.tail(t, 14).sum(axis=1), dem.sum(axis=1)),
            "prof_cv": _ratio(dem.std(axis=1), mean),
            "prof_log_level": np.log1p(mean),
        }
        enough = dem.sum(axis=1) >= self.MIN_SEARCHES
        return {k: _broadcast(np.where(enough, v, np.nan), n_c, n_h) for k, v in values.items()}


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
    def builders(self) -> list[FeatureBuilder]:
        return list(self._builders)

    @property
    def max_horizon(self) -> int:
        return int(self._horizons[-1])

    @property
    def base_statistic(self) -> str:
        return self._base_statistic

    @property
    def model_features(self) -> list[str]:
        names: list[str] = []
        for b in self._builders:
            names.extend(n for n in b.model_features if n not in names)
        return names

    def build(self, origin: date, base: np.ndarray | None = None) -> pl.DataFrame:
        """Snapshot rows of ``origin``. ``base`` overrides the city scale (the recursive model study keeps the
        scale of the real origin fixed while it rolls forward)."""
        view = self._cube.as_of(origin)
        horizons = self._horizons[view.origin_idx + self._horizons < self._cube.axis.size]
        grid = SnapshotGrid(view.origin_idx, horizons, city_base(view, self._base_statistic) if base is None else base)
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

    def attach_next_day(self, frame: pl.DataFrame) -> pl.DataFrame:
        """Adds ``next_day``: searches for the row's check-in logged on the day after its origin (lead h − 1).

        The one-step target of the recursive forecaster; null when that day is after the last logged day.
        """
        c_pos = {int(c): i for i, c in enumerate(self._cube.city_codes)}
        c_idx = frame["city_code"].replace_strict(c_pos, return_dtype=pl.Int64).to_numpy()
        t_idx = (frame["checkin"] - self._cube.axis.start).dt.total_days().to_numpy()
        h = frame["h"].to_numpy().astype(np.int64)
        values = self._cube.logged_at(c_idx, t_idx, h - 1)
        return frame.with_columns(next_day=pl.Series(values, dtype=pl.Float64).fill_nan(None))
