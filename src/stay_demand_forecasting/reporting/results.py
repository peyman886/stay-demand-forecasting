"""Loads the pipeline artifacts once and derives the presentation tables used by both the
dashboard export and the HTML report (single source of truth for every published number)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

import numpy as np
import polars as pl

from ..calendar import JalaliMonth, to_jalali
from ..config import Settings
from ..metrics import summarize

MODEL_LABELS = {
    "observed_only": "Observed only (O)",
    "seasonal_naive": "Seasonal naive",
    "yoy_seasonal": "Same week last year × growth",
    "additive_pickup": "Additive pickup",
    "multiplicative_pickup": "Multiplicative pickup",
    "lightgbm": "LightGBM ensemble (L1 + Tweedie)",
    "lightgbm_calibrated": "Ensemble + calibration (final)",
}
FINAL = "lightgbm_calibrated"
WEEKDAYS_FA = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")


def jalali_label(d: date) -> str:
    y, m, day = to_jalali(d)
    return f"{y}/{m:02d}/{day:02d}"


@dataclass
class ResultBundle:
    """Read-only view over ``artifacts/`` with derived, presentation-ready tables."""

    paths: object  # runner.ArtifactPaths (avoid import cycle)
    settings: Settings

    # ------------------------------------------------------------------ raw artifacts
    def _eda(self, name: str) -> pl.DataFrame:
        return pl.read_parquet(self.paths.eda / f"{name}.parquet")

    @cached_property
    def cities(self) -> pl.DataFrame:
        return pl.read_parquet(self.paths.cities)

    @cached_property
    def predictions(self) -> pl.DataFrame:
        return pl.read_parquet(self.paths.backtest / "predictions.parquet")

    @cached_property
    def holdout(self) -> pl.DataFrame:
        """Breakdowns are reported on the untouched hold-out folds, like the headline metric."""
        return self.predictions.filter(pl.col("holdout"))

    @cached_property
    def forecast(self) -> pl.DataFrame:
        return pl.read_parquet(self.paths.forecast / "forecast.parquet")

    @cached_property
    def importance(self) -> pl.DataFrame:
        return pl.read_parquet(self.paths.backtest / "importance.parquet")

    @cached_property
    def business(self) -> dict[str, pl.DataFrame]:
        """The business view of the hold-out folds (`sdf evaluate`, evaluation.py); empty frames if not run."""
        out = {}
        for name in ("business_summary", "business_high_demand", "business_growth"):
            path = self.paths.backtest / f"{name}.parquet"
            out[name.removeprefix("business_")] = pl.read_parquet(path) if path.exists() else pl.DataFrame()
        return out

    def eda(self, name: str) -> pl.DataFrame:
        return self._eda(name)

    @property
    def target(self) -> JalaliMonth:
        return JalaliMonth(*self.settings.forecast.target_month)

    # ------------------------------------------------------------------ backtest tables
    @cached_property
    def leaderboard(self) -> pl.DataFrame:
        """Model × {tuning, hold-out} WAPE and bias, sorted by hold-out WAPE."""
        tab = summarize(self.predictions, ["model", "holdout"], within=["holdout"])
        wide = tab.select("model", "holdout", "wape", "bias").pivot(
            on="holdout", index="model", values=["wape", "bias"]
        )
        wide = wide.rename({c: c.replace("true", "holdout").replace("false", "tuning") for c in wide.columns})
        return wide.with_columns(label=pl.col("model").replace_strict(MODEL_LABELS, default=pl.col("model"))).sort(
            "wape_holdout"
        )

    @cached_property
    def fold_table(self) -> pl.DataFrame:
        return summarize(self.predictions, ["model", "fold", "fold_start", "holdout"], within=["model"]).sort(
            "fold_start", "model"
        )

    @cached_property
    def horizon_table(self) -> pl.DataFrame:
        return summarize(self.holdout, ["model", "h_bucket"], within=["model"])

    @cached_property
    def horizon_curve(self) -> pl.DataFrame:
        return summarize(self.holdout, ["model", "h"], within=["model"])

    @cached_property
    def tier_table(self) -> pl.DataFrame:
        """Hold-out error by city size: rank 1–10, 11–50 and the long tail (rows in that order)."""
        labels = ("۱۰ شهر اول", "رتبه‌ی ۱۱ تا ۵۰", "رتبه‌ی ۵۱ به بعد")
        rank = pl.int_range(pl.len())
        tiers = (
            self.cities.sort("volume", descending=True)
            .with_columns(tier_order=pl.when(rank < 10).then(0).when(rank < 50).then(1).otherwise(2))
            .with_columns(tier=pl.col("tier_order").replace_strict(dict(enumerate(labels)), return_dtype=pl.String))
            .select("city_code", "tier", "tier_order")
        )
        frame = self.holdout.join(tiers, on="city_code")
        return summarize(frame, ["model", "tier_order", "tier"], within=["model"]).sort("model", "tier_order")

    @cached_property
    def weekday_table(self) -> pl.DataFrame:
        frame = self.holdout.with_columns(dow=(pl.col("checkin").dt.weekday() + 1) % 7)  # Sat=0
        return summarize(frame, ["model", "dow"], within=["model"])

    @cached_property
    def province_table(self) -> pl.DataFrame:
        """Hold-out error per province, final model and the best baseline."""
        frame = self.holdout.filter(pl.col("model").is_in([FINAL, "multiplicative_pickup"])).join(
            self.cities.select("city_code", "province_code", "province_fa", "province_en"), on="city_code"
        )
        return summarize(frame, ["model", "province_code", "province_fa", "province_en"], within=["model"]).sort(
            "model", "actual", descending=[False, True]
        )

    @cached_property
    def size_table(self) -> pl.DataFrame:
        """Hold-out error by finer city-size tiers (rank by last-365-day volume)."""
        edges = ((10, "۱ تا ۱۰"), (25, "۱۱ تا ۲۵"), (50, "۲۶ تا ۵۰"), (100, "۵۱ تا ۱۰۰"), (10_000, "۱۰۱ به بعد"))
        rank = pl.int_range(pl.len())
        order = pl.lit(len(edges) - 1)
        for i, (edge, _) in reversed(list(enumerate(edges))):
            order = pl.when(rank < edge).then(pl.lit(i)).otherwise(order)
        tiers = (
            self.cities.sort("volume", descending=True)
            .with_columns(size_order=order)
            .with_columns(size=pl.col("size_order").replace_strict(dict(enumerate(e[1] for e in edges))))
            .select("city_code", "size_order", "size")
        )
        frame = self.holdout.filter(pl.col("model").is_in([FINAL, "multiplicative_pickup"])).join(tiers, on="city_code")
        out = summarize(frame, ["model", "size_order", "size"], within=["model"])
        n = tiers.group_by("size_order").agg(n_cities=pl.len())
        return out.join(n, on="size_order").sort("model", "size_order")

    @cached_property
    def day_types(self) -> pl.DataFrame:
        """Day type of every completed check-in date (official calendar, as in the features)."""
        cal = self.eda("daily").select("checkin", "dow", "is_holiday", "is_off").sort("checkin")
        nxt_off = pl.col("is_off").shift(-1).fill_null(0)
        nxt_hol = pl.col("is_holiday").shift(-1).fill_null(0)
        kind = (
            pl.when(pl.col("is_holiday") == 1)
            .then(pl.lit("holiday"))
            .when(pl.col("dow") == 6)
            .then(pl.lit("friday"))
            .when((nxt_hol == 1) & (pl.col("is_off") == 0))
            .then(pl.lit("holiday_eve"))
            .when((nxt_off == 1) & (pl.col("is_off") == 0))
            .then(pl.lit("thursday"))
            .otherwise(pl.lit("workday"))
        )
        return cal.with_columns(day_type=kind).select("checkin", "day_type")

    @cached_property
    def daytype_table(self) -> pl.DataFrame:
        """Error by check-in day type over *all* folds (official holidays are rare inside the 3 hold-out months)."""
        frame = self.predictions.filter(pl.col("model").is_in([FINAL, "multiplicative_pickup"])).join(
            self.day_types, on="checkin"
        )
        out = summarize(frame, ["model", "day_type"], within=["model"])
        days = frame.filter(pl.col("model") == FINAL).group_by("day_type").agg(n_days=pl.col("checkin").n_unique())
        hold = summarize(frame.filter(pl.col("holdout")), ["model", "day_type"], within=["model"]).select(
            "model", "day_type", wape_holdout="wape", bias_holdout="bias"
        )
        order = {"holiday": 0, "holiday_eve": 1, "thursday": 2, "friday": 3, "workday": 4}
        return (
            out.join(days, on="day_type")
            .join(hold, on=["model", "day_type"], how="left")
            .with_columns(order=pl.col("day_type").replace_strict(order))
            .sort("model", "order")
        )

    @cached_property
    def city_errors(self) -> pl.DataFrame:
        """Every city's share of the hold-out absolute error, largest first, with the running total."""
        frame = self.holdout.filter(pl.col("model") == FINAL)
        tab = summarize(frame, ["city_code"]).sort("abs_err", descending=True)
        tab = tab.with_columns(
            rank=pl.int_range(1, pl.len() + 1),
            cum_error_share=pl.col("error_share").cum_sum(),
            cum_volume_share=pl.col("volume_share").cum_sum(),
        )
        names = self.cities.select("city_code", "name_fa", "name_en", "province_fa", "volume")
        vol_rank = names.sort("volume", descending=True).with_columns(volume_rank=pl.int_range(1, pl.len() + 1))
        return tab.join(
            vol_rank.select("city_code", "name_fa", "name_en", "province_fa", "volume_rank"), on="city_code"
        ).sort("rank")

    @cached_property
    def shap_importance(self) -> pl.DataFrame:
        """Mean base-weighted share of |SHAP| per feature, overall (``all``) and per horizon bucket."""
        return pl.read_parquet(self.paths.backtest / "shap_importance.parquet")

    @cached_property
    def shap_sample(self) -> pl.DataFrame:
        return pl.read_parquet(self.paths.backtest / "shap_sample.parquet")

    @cached_property
    def importance_summary(self) -> pl.DataFrame:
        return (
            self.importance.group_by("feature")
            .agg(share=pl.col("share").mean(), sd=pl.col("share").std())
            .sort("share", descending=True)
        )

    @cached_property
    def coverage(self) -> pl.DataFrame:
        """Leave-one-fold-out coverage of the conformal P10–P90 band on the hold-out folds."""
        data = json.loads((self.paths.backtest / "interval_calibration.json").read_text(encoding="utf-8"))
        starts = self.fold_table.select("fold", "fold_start").unique()
        return (  # chronological, not alphabetical ("Aban 1404" < "Azar 1403")
            pl.DataFrame(data["leave_one_fold_out"])
            .join(starts, on="fold", how="left")
            .sort("fold_start")
            .drop("fold_start")
        )

    @cached_property
    def aggregation(self) -> pl.DataFrame:
        """What WAPE would look like if the tail were pooled into province clusters (hold-out folds).

        Keeps the top-K cities as their own cluster and merges the rest per province, for several K.
        The drop in WAPE is mostly mechanical error cancellation, which is why we submit at city level.
        """
        preds = self.predictions.filter((pl.col("model") == FINAL) & pl.col("holdout"))
        ranked = self.cities.sort("volume", descending=True).with_columns(rank=pl.int_range(pl.len()))
        n = ranked.height
        rows = []
        for keep in (n, 100, 50, 20, 0):
            mapping = ranked.with_columns(
                cluster=pl.when(pl.col("rank") < keep)
                .then(pl.col("city_code").cast(pl.String))
                .otherwise(pl.lit("prov-") + pl.col("province_code").cast(pl.String))
            ).select("city_code", "cluster")
            agg = (
                preds.join(mapping, on="city_code")
                .group_by("fold", "cluster", "checkin")
                .agg(pl.col("y").sum(), pl.col("y_hat").sum())
            )
            wape = float((agg["y_hat"] - agg["y"]).abs().sum() / agg["y"].sum())
            rows.append({"keep_top": keep, "n_clusters": int(mapping["cluster"].n_unique()), "wape": wape})
        return pl.DataFrame(rows)

    # ------------------------------------------------------------------ forecast tables
    @cached_property
    def national_ratio_quantiles(self) -> pl.DataFrame:
        """Spread of national daily actual / forecast in the backtest, by horizon bucket → honest band."""
        nat = (
            self.predictions.filter(pl.col("model") == FINAL)
            .group_by("fold", "checkin", "h_bucket")
            .agg(y=pl.col("y").sum(), y_hat=pl.col("y_hat").sum())
            .with_columns(ratio=pl.col("y") / pl.col("y_hat"))
        )
        return nat.group_by("h_bucket").agg(
            lo=pl.col("ratio").quantile(0.1), mid=pl.col("ratio").median(), hi=pl.col("ratio").quantile(0.9)
        )

    @cached_property
    def daily_forecast(self) -> pl.DataFrame:
        """National forecast per Azar day with last year's (same weekday) actuals and a backtest-based band."""
        from ..metrics import horizon_bucket

        f = self.forecast
        nat = f.group_by("checkin", "h").agg(obs=pl.col("obs").sum(), y_hat=pl.col("y_hat").sum()).sort("checkin")
        nat = (
            nat.with_columns(h_bucket=horizon_bucket(pl.col("h")))
            .join(self.national_ratio_quantiles, on="h_bucket", how="left")
            .with_columns(
                band_lo=pl.max_horizontal(pl.col("obs"), pl.col("y_hat") * pl.col("lo")),
                band_hi=pl.col("y_hat") * pl.col("hi"),
            )
        )
        daily = self.eda("daily").select("checkin", "y")
        last_year = daily.rename({"y": "y_last_year", "checkin": "ly"}).with_columns(
            checkin=pl.col("ly") + timedelta(days=364)
        )
        cal = self.eda("daily").select("checkin", "dow", "is_holiday", "is_off")
        out = nat.join(last_year.select("checkin", "y_last_year", "ly"), on="checkin", how="left")
        out = out.drop("dow", "is_holiday", "is_off", strict=False).join(cal, on="checkin", how="left")
        return out.with_columns(
            jalali=pl.col("checkin").map_elements(jalali_label, return_dtype=pl.String),
            weekday_fa=pl.col("dow").map_elements(lambda d: WEEKDAYS_FA[int(d)], return_dtype=pl.String),
        )

    @cached_property
    def pace_by_h(self) -> pl.DataFrame:
        """National O at the cutoff per Azar day: 1404 (real cutoff) vs 1403 (its own cutoff, same horizon)."""
        now = self.forecast.group_by("h").agg(obs_1404=pl.col("obs").sum())
        last = (
            self.predictions.filter((pl.col("fold") == "Azar 1403") & (pl.col("model") == "observed_only"))
            .group_by("h")
            .agg(obs_1403=pl.col("obs").sum(), y_1403=pl.col("y").sum())
        )
        return now.join(last, on="h", how="left").with_columns(ratio=pl.col("obs_1404") / pl.col("obs_1403")).sort("h")

    @cached_property
    def triangulation(self) -> pl.DataFrame:
        """Azar-1404 total by method at the real cutoff, next to each method's hold-out WAPE and bias."""
        base = pl.read_parquet(self.paths.forecast / "baselines.parquet").drop("checkin").sum()
        totals = {"lightgbm_calibrated": float(self.forecast["y_hat"].sum()), **base.row(0, named=True)}
        frame = pl.DataFrame({"model": list(totals), "total": list(totals.values())})
        return frame.join(self.leaderboard.select("model", "label", "wape_holdout", "bias_holdout"), on="model").sort(
            "wape_holdout"
        )

    @cached_property
    def city_forecast(self) -> pl.DataFrame:
        f = self.forecast
        totals = f.group_by("city_code").agg(forecast=pl.col("y_hat").sum(), observed=pl.col("obs").sum())
        summary = self.eda("cities").select(
            "city_code", "azar_1403", "azar_1402", "aban_1404", "obs_azar_1403_at_cutoff", "volume_365"
        )
        return (
            self.cities.join(totals, on="city_code")
            .join(summary, on="city_code", how="left")
            .with_columns(
                yoy=pl.when(pl.col("azar_1403") >= 200).then(pl.col("forecast") / pl.col("azar_1403") - 1.0),
                pace=pl.when(pl.col("obs_azar_1403_at_cutoff") >= 50).then(
                    pl.col("observed") / pl.col("obs_azar_1403_at_cutoff") - 1.0
                ),
                share=pl.col("forecast") / pl.col("forecast").sum(),
            )
            .sort("forecast", descending=True)
        )

    @cached_property
    def province_forecast(self) -> pl.DataFrame:
        return (
            self.city_forecast.group_by("province_code", "province_en", "province_fa")
            .agg(
                forecast=pl.col("forecast").sum(),
                azar_1403=pl.col("azar_1403").sum(),
                observed=pl.col("observed").sum(),
                n=pl.len(),
            )
            .with_columns(
                yoy=pl.col("forecast") / pl.col("azar_1403") - 1.0, share=pl.col("forecast") / pl.col("forecast").sum()
            )
            .sort("forecast", descending=True)
        )

    @cached_property
    def kpis(self) -> dict[str, float]:
        lb = self.leaderboard
        gbm = lb.filter(pl.col("model") == FINAL).row(0, named=True)
        baselines = lb.filter(~pl.col("model").str.starts_with("lightgbm"))
        best_base = baselines.sort("wape_holdout").row(0, named=True)
        azar_folds = self.fold_table.filter(pl.col("fold") == "Azar 1403")
        azar_gbm = azar_folds.filter(pl.col("model") == FINAL)["wape"].item()
        total = float(self.forecast["y_hat"].sum())
        observed = float(self.forecast["obs"].sum())
        last_year = float(self.eda("cities")["azar_1403"].sum())
        return {
            "forecast_total": total,
            "observed_total": observed,
            "observed_share": observed / total,
            "azar_1403_total": last_year,
            "yoy": total / last_year - 1.0,
            "wape_holdout": float(gbm["wape_holdout"]),
            "wape_tuning": float(gbm["wape_tuning"]),
            "bias_holdout": float(gbm["bias_holdout"]),
            "wape_azar_1403": float(azar_gbm),
            "best_baseline": str(best_base["label"]),
            "best_baseline_wape_holdout": float(best_base["wape_holdout"]),
            "improvement_vs_best_baseline": 1.0 - float(gbm["wape_holdout"]) / float(best_base["wape_holdout"]),
            "n_cities": int(self.cities.height),
            "n_days": int(self.target.n_days),
        }

    @staticmethod
    def to_records(frame: pl.DataFrame, digits: int = 6) -> list[dict]:
        out = frame.with_columns(
            [pl.col(c).round(digits) for c, t in frame.schema.items() if t in (pl.Float64, pl.Float32)]
        ).with_columns([pl.col(c).cast(pl.String) for c, t in frame.schema.items() if t == pl.Date])
        records = out.to_dicts()
        for r in records:
            for k, v in r.items():
                if isinstance(v, float) and not np.isfinite(v):
                    r[k] = None
        return records
