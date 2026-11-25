"""Candidate feature groups from the research review, off by default.

Each group is switched on by name in ``features.extra_groups`` (``configs/default.yaml``) and wired up in
:meth:`~.pipeline.ForecastPipeline.extra_builders`. ``scripts/feature_study.py`` measured what each adds on the tuning
folds (E8, E11): none is used by the production model, so they live apart from the production builders in
:mod:`.features`. They read only an :class:`~.cube.AsOfView`, so the leakage-invariance test covers them too.
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np
import polars as pl

from .cube import AsOfView
from .features import YEAR, FeatureBuilder, Features, SnapshotGrid, broadcast, safe_ratio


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
            "obs_fresh_share": safe_ratio(view.window(t, h, h + 6), obs),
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
            "city_act7_rel": broadcast(now / (7.0 * grid.base), n_c, n_h),
            "city_act_accel": broadcast((now + 1.0) / (prev + 1.0), n_c, n_h),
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
            "lvl90_rel": broadcast(lvl90 / base, n_c, n_h),
            "lvl365_rel": broadcast(lvl365 / base, n_c, n_h),
            "zero_share90": broadcast(zero90, n_c, n_h),
            "trend_28_112": broadcast((lvl28 + 1.0) / (np.nan_to_num(prev84) + 1.0), n_c, n_h),
            "lvl_dow8_rel": lvl_dow8 / base[:, None],
            "city_share28": broadcast(share28, n_c, n_h),
            "share_trend": broadcast((share28 + 1e-6) / (share365 + 1e-6), n_c, n_h),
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
        out = {c: broadcast(v[grid.t_idx], n_c, n_h) for c, v in self._table.items()}
        # off days among the log days still to come (origin+1 … check-in): when the remaining searches arrive
        out["log_off_days"] = broadcast(self._off_cum[grid.t_idx] - self._off_cum[grid.origin_idx], n_c, n_h)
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
        return {k: broadcast(v, n_c, n_h) for k, v in self._values.items()}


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
            "curve_drift": broadcast(safe_ratio(f_short, f_long), n_c, n_h),
            "curve_cl_ratio": broadcast(safe_ratio(f_cl, f_long), n_c, n_h),
            "city_f14": broadcast(f_city, n_c, n_h),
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
            return safe_ratio(dem[:, mask].mean(axis=1), mean) if mask.any() else np.full(n_c, np.nan)

        values = {
            "prof_weekend": lift(self._weekend[t]),
            "prof_holiday": safe_ratio(dem[:, self._holiday[t]].mean(axis=1), dem[:, ~self._holiday[t]].mean(axis=1))
            if self._holiday[t].any()
            else np.full(n_c, np.nan),
            **{f"prof_{s}": lift(self._season[t] == k) for k, s in enumerate(("spring", "summer", "autumn", "winter"))},
            "prof_early": safe_ratio(view.tail(t, 14).sum(axis=1), dem.sum(axis=1)),
            "prof_cv": safe_ratio(dem.std(axis=1), mean),
            "prof_log_level": np.log1p(mean),
        }
        enough = dem.sum(axis=1) >= self.MIN_SEARCHES
        return {k: broadcast(np.where(enough, v, np.nan), n_c, n_h) for k, v in values.items()}
