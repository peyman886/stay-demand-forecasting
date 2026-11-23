"""Worked example for the feature-engineering chapter of the docs (``web/public/data/features.json``).

One real snapshot row — a city and a check-in seen from the real cutoff — is recomputed here from the
cube with plain arithmetic, step by step, and every recomputed value is **asserted equal** to what the
feature builders produce. So the explanation on the site cannot silently drift from the code: change a
feature's formula and the export fails until the worked example (and the chapter) is updated too.
"""

from __future__ import annotations

import math
from datetime import timedelta

import numpy as np
import polars as pl

from ..calendar import iran_weekday
from ..features import YEAR, CalendarFeatures, CompletionCurveFeatures, SnapshotGrid, city_base
from ..pipeline import ForecastPipeline
from .results import jalali_label

EXAMPLE_CITY = 8978  # Ramsar (Mazandaran): a large, typical northern destination
EXAMPLE_H = 6  # Thursday 6 Azar 1404, the first big weekend night after the cutoff
CURVE_CITIES = (8978, 4820, 7432)  # Ramsar (huge), Kashmar (~1k searches), a village in Kashan county (~100)
TOLERANCE = 1e-3  # snapshot features are stored as float32


class FeatureExplainer:
    def __init__(self, pipeline: ForecastPipeline, names: pl.DataFrame) -> None:
        self._p = pipeline
        self._names = {r["city_code"]: r for r in names.iter_rows(named=True)}

    # ------------------------------------------------------------------ helpers
    def _city(self, code: int) -> int:
        return int(np.flatnonzero(self._p.cube.city_codes == code)[0])

    def _label(self, code: int) -> dict:
        n = self._names.get(code, {})
        return {"code": code, "name_fa": n.get("name_fa", str(code)), "province_fa": n.get("province_fa", "")}

    @staticmethod
    def _check(name: str, expected: float, actual: float) -> None:
        if not (
            math.isclose(expected, actual, rel_tol=TOLERANCE, abs_tol=TOLERANCE)
            or (math.isnan(expected) and math.isnan(actual))
        ):
            raise AssertionError(
                f"worked example drifted from the code: {name} = {actual}, explanation says {expected}"
            )

    # ------------------------------------------------------------------ payload
    def payload(self) -> dict:
        p = self._p
        cube, cutoff = p.cube, p.settings.forecast.cutoff
        view = cube.as_of(cutoff)
        o = view.origin_idx
        c = self._city(EXAMPLE_CITY)
        h = EXAMPLE_H
        t = o + h
        checkin = cutoff + timedelta(days=h)
        builder = p.snapshot_builder
        row = (
            builder.build(cutoff)
            .filter((pl.col("city_code") == EXAMPLE_CITY) & (pl.col("checkin") == checkin))
            .row(0, named=True)
        )
        feat = {k: float(v) for k, v in row.items() if k not in ("origin", "city_code", "checkin")}
        checked: set[str] = set()

        def check(name: str, value: float) -> None:
            checked.add(name)
            self._check(name, value, feat[name])

        # ---- base: mean final demand of the last 28 completed check-ins (+1)
        last28 = view.demand(o - np.arange(28))[c]
        base = float(np.mean(last28)) + 1.0
        check("base", base)
        self._check("city_base", base, float(city_base(view)[c]))

        # ---- what is on the books (lead windows)
        tail = lambda lead: float(view.tail(t, lead)[c])  # noqa: E731
        obs = tail(h)
        windows = {
            "obs": obs,
            "obs1": tail(h) - tail(h + 1),
            "obs3": tail(h) - tail(h + 3),
            "obs7": tail(h) - tail(h + 7),
            "prev7": tail(h + 7) - tail(h + 14),
        }
        check("obs", obs)
        check("obs_rel", obs / base)
        check("obs1_rel", windows["obs1"] / base)
        check("obs3_rel", windows["obs3"] / base)
        check("obs7_rel", windows["obs7"] / base)
        check("obs_prev7_rel", windows["prev7"] / base)
        check("obs_accel", (windows["obs7"] + 1) / (windows["prev7"] + 1))
        check("log_base", math.log(base))
        check("h", h)

        # ---- booking curves: this check-in (leads ≥ h visible) and the same weekday a week earlier (complete)
        leads = np.arange(cube.max_lead + 1)
        per_lead = lambda tt, ls: [float(view.window(tt, l, l)[c]) for l in ls]  # noqa: E731,E741
        booking = {
            "target": {
                "checkin": str(checkin),
                "leads": leads[leads >= h].tolist(),
                "counts": per_lead(t, leads[leads >= h]),
            },
            "previous": {
                "checkin": str(checkin - timedelta(days=7)),
                "leads": leads.tolist(),
                "counts": per_lead(t - 7, leads),
            },
        }

        # ---- completion curve, hierarchical shrinkage and weekday adjustment
        curve_builder = next(b for b in builder._builders if isinstance(b, CompletionCurveFeatures))
        horizons = np.arange(1, p.settings.forecast.max_horizon + 1)
        horizons = horizons[o + horizons < cube.axis.size]  # same limit as SnapshotBuilder (Azar has 30 days)
        grid = SnapshotGrid(o, horizons, city_base(view))
        parts = curve_builder.components(view, grid)
        kappa = p.settings.features.curve_shrinkage
        prov = int(p.province_idx[c])
        j = h - 1
        f_city = (parts["num"][c, j] + kappa * parts["f_prov"][prov, j]) / (parts["den"][c] + kappa)
        self._check("f_city", f_city, float(parts["f_city"][c, j]))
        f_dow = float(parts["f_by_dow"][iran_weekday(checkin), j])
        adj = f_dow / float(parts["f_nat"][j])
        curve_f = min(max(f_city * adj, 1e-3), 1.0)
        check("curve_f", curve_f)
        check("curve_nat", f_dow)
        check("pickup_mult_rel", obs / curve_f / base)
        check("pickup_rem_rel", (obs / curve_f - obs) / base)
        names = self._names
        curves = {
            "h": horizons.tolist(),
            "nat": _arr(parts["f_nat"]),
            "prov": _arr(parts["f_prov"][prov]),
            "cities": [
                {
                    **self._label(code),
                    "searches": float(parts["den"][self._city(code)]),
                    "weight": float(parts["den"][self._city(code)] / (parts["den"][self._city(code)] + kappa)),
                    "raw": _arr(parts["f_city_raw"][self._city(code)]),
                    "shrunk": _arr(parts["f_city"][self._city(code)]),
                    "prov": _arr(parts["f_prov"][int(p.province_idx[self._city(code)])]),
                    "prov_searches": float(parts["den_prov"][int(p.province_idx[self._city(code)])]),
                }
                for code in CURVE_CITIES
            ],
        }
        shrinkage = [
            {
                **self._label(int(code)),
                "searches": float(parts["den"][i]),
                "weight": float(parts["den"][i] / (parts["den"][i] + kappa)),
            }
            for i, code in enumerate(cube.city_codes)
            if int(code) in names
        ]
        weekday = {"h": horizons.tolist(), "ratio": [_arr(parts["f_by_dow"][d] / parts["f_nat"]) for d in range(7)]}

        # ---- additive pickup: the last four same-weekday check-ins complete at the origin
        k = math.ceil(h / 7) + np.arange(4)
        past = t - 7 * k
        finals = [float(view.tail(int(pt), 0)[c]) for pt in past]
        rems = [f - float(view.tail(int(pt), h)[c]) for pt, f in zip(past, finals, strict=True)]
        check("add_rem_rel", float(np.mean(rems)) / base)
        check("lvl_dow_rel", float(np.mean(finals)) / base)
        same_weekday = [
            {
                "checkin": str(cube.axis.date(int(pt))),
                "jalali": jalali_label(cube.axis.date(int(pt))),
                "final": f,
                "remaining": r,
            }
            for pt, f, r in zip(past, finals, rems, strict=True)
        ]

        # ---- level, trend, sparsity
        lvl7 = float(np.mean(view.demand(o - np.arange(7))[c]))
        prev28 = float(np.mean(view.demand(o - 28 - np.arange(28))[c]))
        lvl28 = float(np.mean(last28))
        check("lvl7_rel", lvl7 / base)
        check("trend_28_56", (lvl28 + 1) / (prev28 + 1))
        check("zero_share28", float(np.mean(last28 == 0)))
        level = {"lvl7": lvl7, "lvl28": lvl28, "prev28": prev28, "zero_days": int(np.sum(last28 == 0))}

        # ---- last year and growth (same weekday = 364 days back)
        t_ly = t - YEAR
        ly_days = [t_ly - 7, t_ly, t_ly + 7]
        ly_values = [float(view.tail(d, 0)[c]) for d in ly_days]
        y_ly = float(np.mean(ly_values))
        days = np.arange(28)
        now = view.demand(o - days)
        ly = view.tail(o - YEAR - days, 0)
        g_kappa = p.settings.features.growth_shrinkage
        sum_now, sum_ly = float(now[c].sum()), float(ly[c].sum())
        g_nat = float(now.sum() / ly.sum())
        g_city = (sum_now + g_kappa * g_nat) / (sum_ly + g_kappa)
        lvl_ly = sum_ly / 28 + 1.0
        obs_ly = float(view.tail(t_ly, h)[c])
        check("season_ratio", y_ly / lvl_ly)
        check("obs_ly_rel", obs_ly / lvl_ly)
        check("growth_city", g_city)
        check("growth_nat", g_nat)
        check("yoy_fc_rel", y_ly * g_city / base)
        nat_obs, nat_obs_ly = float(view.tail(t, h).sum()), float(view.tail(t_ly, h).sum())
        check("pace_nat", nat_obs / nat_obs_ly)
        season = {
            "ly_days": [
                {"checkin": str(cube.axis.date(int(d))), "jalali": jalali_label(cube.axis.date(int(d))), "y": v}
                for d, v in zip(ly_days, ly_values, strict=True)
            ],
            "y_ly": y_ly,
            "lvl_ly": lvl_ly,
            "obs_ly": obs_ly,
            "sum_now": sum_now,
            "sum_ly": sum_ly,
            "growth_raw": sum_now / sum_ly,
            "g_nat": g_nat,
            "g_city": g_city,
            "kappa": g_kappa,
            "nat_obs": nat_obs,
            "nat_obs_ly": nat_obs_ly,
        }

        # ---- market: the same check-in date across the province and the country
        base_all = city_base(view)
        obs_all = view.tail(t, h)
        in_prov = p.province_idx == prov
        prov_obs, prov_base = float(obs_all[in_prov].sum()), float(base_all[in_prov].sum())
        check("nat_obs_rel", float(obs_all.sum() / base_all.sum()))
        check("prov_obs_rel", prov_obs / prov_base)
        check("city_vs_prov", (obs / base + 0.01) / (prov_obs / prov_base + 0.01))
        market = {
            "nat_obs": float(obs_all.sum()),
            "nat_base": float(base_all.sum()),
            "prov_obs": prov_obs,
            "prov_base": prov_base,
        }

        # ---- calendar: the published calendar of the check-in night, plus the weekday of the origin
        night = self._p.calendar.features([checkin]).row(0, named=True)
        for name in CalendarFeatures.COLUMNS:
            check(name, float(night[name]))
        check("origin_dow", float(iran_weekday(cutoff)))

        # ---- static: the province and city codes (categorical) and the coordinates
        meta = p.cities.row(c, named=True)
        check("province", float(meta["province_code"]))
        check("lat", float(meta["lat"]))
        check("lon", float(meta["long"]))
        if "city_id" in feat:
            check("city_id", float(meta["city_code"]))

        # ---- optional groups from the research review (only those switched on in features.extra_groups)
        extra = self._extra_groups(view, c, t, h, base, obs, prov, checkin, check)

        # every model feature must be recomputed above, so a new feature cannot reach the site unexplained
        missing = [n for n in builder.model_features if n not in checked]
        if missing:
            raise AssertionError(f"worked example does not explain these model features yet: {missing}")

        # ---- calendar features of the target month
        cal = p.calendar_frame.filter(pl.col("date").is_between(p.target_month.start, p.target_month.end))
        calendar = [
            {**{k: (int(v) if k != "date" else str(v)) for k, v in r.items()}, "jalali": jalali_label(r["date"])}
            for r in cal.iter_rows(named=True)
        ]

        return {
            "origin": str(cutoff),
            "origin_jalali": jalali_label(cutoff),
            "checkin": str(checkin),
            "checkin_jalali": jalali_label(checkin),
            "h": h,
            "city": self._label(EXAMPLE_CITY),
            "province_cities": int(in_prov.sum()),
            "base": base,
            "curve_window": p.settings.features.curve_window_days,
            "kappa": kappa,
            "windows": windows,
            "booking": booking,
            "curve": {
                "f_nat": float(parts["f_nat"][j]),
                "f_prov": float(parts["f_prov"][prov, j]),
                "f_city_raw": float(parts["f_city_raw"][c, j]),
                "f_city": f_city,
                "num": float(parts["num"][c, j]),
                "den": float(parts["den"][c]),
                "den_prov": float(parts["den_prov"][prov]),
                "f_dow": f_dow,
                "adj": adj,
                "curve_f": curve_f,
            },
            "curves": curves,
            "shrinkage": shrinkage,
            "weekday": weekday,
            "same_weekday": same_weekday,
            "level": level,
            "season": season,
            "market": market,
            "calendar": calendar,
            "extra": extra,
            "features": [{"name": n, "value": feat[n]} for n in builder.model_features],
        }

    def _extra_groups(self, view, c, t, h, base, obs, prov, checkin, check) -> dict:
        """Recomputes the enabled candidate groups for the example row; returns the inputs the chapter quotes."""
        p = self._p
        groups = set(p.settings.features.extra_groups)
        o, cube, out = view.origin_idx, p.cube, {}
        tail = lambda tt, lead: float(view.tail(tt, lead)[c])  # noqa: E731
        if "lead_mix" in groups:
            early, far = tail(t, h + 14) - tail(t, h + 30), tail(t, h + 30)
            fresh = tail(t, h) - tail(t, h + 7)
            check("obs_early_rel", early / base)
            check("obs_far_rel", far / base)
            check("obs_fresh_share", fresh / obs)
            out["lead_mix"] = {"early": early, "far": far, "fresh": fresh}
        if "activity" in groups:
            cap = cube.axis.size - 1 - cube.axis.index(p.settings.forecast.cutoff)

            def logged(back_lo: int, back_hi: int) -> np.ndarray:
                """Per city: searches logged on days origin − back_hi … origin − back_lo, for check-ins up to
                ``cap`` days after the window's last day (same rule at every origin)."""
                last_day, total = o - back_lo, np.zeros(cube.n_cities)
                for d in range(o - back_hi, last_day + 1):
                    for tt in range(d, min(d + cube.max_lead, last_day + cap) + 1):
                        total += view.window(tt, tt - d, tt - d)  # logged on day d for check-in tt
                return total

            now, prev, ly = logged(0, 6), logged(7, 13), logged(YEAR, YEAR + 6)
            check("city_act7_rel", now[c] / (7 * base))
            check("city_act_accel", (now[c] + 1) / (prev[c] + 1))
            check("nat_act_yoy", now.sum() / ly.sum())
            out["activity"] = {"now": now[c], "prev": prev[c], "nat_now": now.sum(), "nat_ly": ly.sum()}
        if "pace" in groups:
            obs_all, ly_all = view.tail(t, h), view.tail(t - YEAR, h)
            in_prov = p.province_idx == prov
            nat = obs_all.sum() / ly_all.sum()
            pace_prov = (obs_all[in_prov].sum() + 500 * nat) / (ly_all[in_prov].sum() + 500)
            pace_city = (obs + 50 * pace_prov) / (float(ly_all[c]) + 50)
            check("pace_prov", pace_prov)
            check("pace_city", pace_city)
            out["pace"] = {"obs_ly": float(ly_all[c]), "nat": nat, "prov": pace_prov, "city": pace_city}
        if "long_level" in groups:
            year = view.demand(o - np.arange(365))
            lvl28, lvl90, lvl365 = (float(np.nanmean(year[c, :n])) for n in (28, 90, 365))
            prev84 = float(np.nanmean(year[c, 28:112]))
            check("lvl90_rel", lvl90 / base)
            check("lvl365_rel", lvl365 / base)
            check("zero_share90", float(np.mean(year[c, :90] == 0)))
            check("trend_28_112", (lvl28 + 1) / (prev84 + 1))
            k = math.ceil(h / 7) + np.arange(8)
            check("lvl_dow8_rel", float(np.mean([tail(int(t - 7 * kk), 0) for kk in k])) / base)
            all28, all365 = np.nanmean(year[:, :28], axis=1), np.nanmean(year, axis=1)
            share28, share365 = lvl28 / all28.sum(), lvl365 / all365.sum()
            check("city_share28", share28)
            check("share_trend", (share28 + 1e-6) / (share365 + 1e-6))
            out["long_level"] = {"lvl90": lvl90, "lvl365": lvl365, "prev84": prev84, "share28": share28}
        if "calendar_extra" in groups:
            night = p.calendar.features([checkin]).row(0, named=True)
            for name in ("dow_eff", "off_block_len", "is_ramadan", "is_mourning"):
                check(name, float(night[name]))
            ahead = [p.settings.forecast.cutoff + timedelta(days=k) for k in range(1, h + 1)]
            check("log_off_days", float(sum(p.calendar.is_off(d) for d in ahead)))
        if "last_year_align" in groups:
            lvl_ly = float(np.mean(view.tail(o - YEAR - np.arange(28), 0)[c])) + 1.0
            t_j = int(p.jalali_last_year_idx[t])
            y_j, y_h = tail(t_j, 0), tail(t - 354, 0)
            check("ly_jalali_rel", y_j / lvl_ly)
            check("ly_hijri_rel", y_h / lvl_ly)
            out["last_year_align"] = {
                "jalali_date": str(cube.axis.date(t_j)),
                "hijri_date": str(cube.axis.date(t - 354)),
                "y_jalali": y_j,
                "y_hijri": y_h,
                "lvl_ly": lvl_ly,
            }
        if "geo" in groups:
            meta = p.cities.row(c, named=True)
            lat, lon = math.radians(meta["lat"]), math.radians(meta["long"])

            def km(lat2: float, lon2: float) -> float:
                a = (
                    math.sin((math.radians(lat2) - lat) / 2) ** 2
                    + math.cos(lat) * math.cos(math.radians(lat2)) * math.sin((math.radians(lon2) - lon) / 2) ** 2
                )
                return 2 * 6371.0 * math.asin(math.sqrt(a))

            metros = {"Tehran": (35.6892, 51.3890), "Mashhad": (36.2605, 59.6168), "Isfahan": (32.6546, 51.6680)}
            metros |= {"Tabriz": (38.0800, 46.2919), "Shiraz": (29.5918, 52.5837)}
            dist = {k: km(*v) for k, v in metros.items()}
            others = [km(r["lat"], r["long"]) for i, r in enumerate(p.cities.iter_rows(named=True)) if i != c]
            check("dist_tehran", dist["Tehran"])
            check("dist_metro", min(dist.values()))
            check("neighbors_50km", float(sum(d <= 50 for d in others)))
            out["geo"] = dist
        if "curve_drift" in groups:
            kappa = p.settings.features.curve_shrinkage

            def nat_curve(days: int) -> float:
                past = o - np.arange(days)
                return float(np.nansum(view.tail(past, h)) / np.nansum(view.demand(past)))

            f56, f14 = nat_curve(p.settings.features.curve_window_days), nat_curve(14)
            steps, ratio = range(1, h + 1), 1.0
            for step in steps:  # chain ladder over the latest 28 check-ins that passed lead step − 1
                tt = o + step - 1 - np.arange(28)
                ratio *= float(np.nansum(view.tail(tt, step)) / np.nansum(view.tail(tt, step - 1)))
            check("curve_drift", f14 / f56)
            check("curve_cl_ratio", ratio / f56)
            past = o - np.arange(p.settings.features.curve_window_days)
            num, den = np.nansum(view.tail(past, 14), axis=1), np.nansum(view.demand(past), axis=1)
            f_nat = num.sum() / den.sum()
            in_prov = p.province_idx == prov
            f_prov = (num[in_prov].sum() + kappa * f_nat) / (den[in_prov].sum() + kappa)
            check("city_f14", (num[c] + kappa * f_prov) / (den[c] + kappa))
            out["curve_drift"] = {"f56": f56, "f14": f14, "chain_ladder": ratio}
        if "city_profile" in groups:
            days = o - np.arange(365)
            days = days[days >= 0]
            dem = np.array([tail(int(d), 0) for d in days])
            cal = p.calendar_frame
            dow, month = cal["dow"].to_numpy()[days], cal["jalali_month"].to_numpy()[days]
            holiday = cal["is_holiday"].to_numpy().astype(bool)[days]
            mean = float(dem.mean())
            check("prof_weekend", float(dem[(dow == 5) | (dow == 6)].mean()) / mean)
            check("prof_holiday", float(dem[holiday].mean() / dem[~holiday].mean()))
            for k, season in enumerate(("spring", "summer", "autumn", "winter")):
                check(f"prof_{season}", float(dem[(month - 1) // 3 == k].mean()) / mean)
            check("prof_early", sum(tail(int(d), 14) for d in days) / float(dem.sum()))
            check("prof_cv", float(dem.std()) / mean)
            check("prof_log_level", math.log1p(mean))
            out["city_profile"] = {"days": len(days), "mean": mean}
        return out


def _arr(values: np.ndarray) -> list[float | None]:
    return [None if not np.isfinite(v) else round(float(v), 6) for v in np.asarray(values, dtype=np.float64)]
