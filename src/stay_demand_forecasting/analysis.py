"""Exploratory analysis tables (shared by the HTML report and the dashboard export).

Everything is derived from the search cube so the numbers are consistent with the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import polars as pl

from .calendar import JalaliMonth, to_jalali
from .cube import SearchCube


@dataclass(frozen=True)
class EdaTables:
    daily: pl.DataFrame  # national demand per check-in date
    monthly: pl.DataFrame  # demand per Jalali check-in month
    lead_profile: pl.DataFrame  # share of searches per lead time
    completion: pl.DataFrame  # Jalali month × horizon → share already observed
    pace: pl.DataFrame  # cumulative observed demand of Azar 1402/1403/1404 before month start
    concentration: pl.DataFrame  # city ranking with cumulative share
    weekday: pl.DataFrame  # check-in weekday uplift by province
    log_activity: pl.DataFrame  # searches per log date with anomaly ratio
    triangle: pl.DataFrame  # check-in × lead matrix (recent window, national)
    cities: pl.DataFrame  # per-city summary
    city_daily: pl.DataFrame  # final demand per city and check-in (last 500 days)

    def as_dict(self) -> dict[str, pl.DataFrame]:
        return dict(self.__dict__)


class EdaAnalyzer:
    def __init__(
        self, cube: SearchCube, cities: pl.DataFrame, calendar: pl.DataFrame, cutoff: date, target: JalaliMonth
    ) -> None:
        self._cube = cube
        self._cities = cities  # enriched (names, provinces), ordered like the cube
        self._calendar = calendar
        self._cutoff = cutoff
        self._target = target
        self._view = cube.as_of(cutoff)
        last = cube.axis.index(cutoff)
        self._final = self._view.demand(np.arange(last + 1))  # (C, T_complete)
        self._dates = [cube.axis.date(i) for i in range(last + 1)]

    def run(self) -> EdaTables:
        return EdaTables(
            daily=self.daily(),
            monthly=self.monthly(),
            lead_profile=self.lead_profile(),
            completion=self.completion(),
            pace=self.pace(),
            concentration=self.concentration(),
            weekday=self.weekday(),
            log_activity=self.log_activity(),
            triangle=self.triangle(),
            cities=self.city_summary(),
            city_daily=self.city_daily(),
        )

    def city_daily(self, days: int = 500) -> pl.DataFrame:
        final = self._final[:, -days:]
        dates = self._dates[-days:]
        return pl.DataFrame(
            {
                "city_code": np.repeat(self._cities["city_code"].to_numpy(), len(dates)),
                "checkin": dates * final.shape[0],
                "y": final.reshape(-1),
            }
        ).with_columns(pl.col("checkin").cast(pl.Date))

    # ------------------------------------------------------------------ helpers
    def _month_label(self, d: date) -> str:
        return JalaliMonth.of(d).name

    def _jalali_cols(self, frame: pl.DataFrame, col: str = "checkin") -> pl.DataFrame:
        jal = [to_jalali(d) for d in frame[col].to_list()]
        return frame.with_columns(
            jalali=pl.Series([f"{y}/{m:02d}/{d:02d}" for y, m, d in jal]),
            jalali_month=pl.Series([JalaliMonth(y, m).name for y, m, _ in jal]),
        )

    # ------------------------------------------------------------------ tables
    def daily(self) -> pl.DataFrame:
        frame = pl.DataFrame({"checkin": self._dates, "y": self._final.sum(0)})
        target_dates = self._target.dates()
        t_idx = np.array([self._cube.axis.index(d) for d in target_dates])
        obs = self._view.observed(t_idx).sum(0)
        azar = pl.DataFrame({"checkin": target_dates, "obs_at_cutoff": obs})
        frame = pl.concat([frame, azar], how="diagonal").with_columns(pl.col("checkin").cast(pl.Date))
        return self._jalali_cols(frame).join(
            self._calendar.select(pl.col("date").alias("checkin"), "dow", "is_holiday", "is_off"),
            on="checkin",
            how="left",
        )

    def monthly(self) -> pl.DataFrame:
        frame = pl.DataFrame({"checkin": self._dates, "y": self._final.sum(0)})
        frame = self._jalali_cols(frame)
        return (
            frame.group_by("jalali_month")
            .agg(start=pl.col("checkin").min(), y=pl.col("y").sum(), days=pl.len())
            .sort("start")
            .with_columns(y_per_day=pl.col("y") / pl.col("days"))
        )

    def lead_profile(self) -> pl.DataFrame:
        last = self._cube.axis.index(self._cutoff)
        counts = np.diff(
            -self._view.tail(np.arange(last + 1)[:, None], np.arange(self._cube.max_lead + 2)[None, :]), axis=2
        )  # (C, T, L+1) recovered from tail sums
        by_lead = counts.sum(axis=(0, 1))
        recent = counts[:, -365:, :].sum(axis=(0, 1))
        return pl.DataFrame(
            {
                "lead": np.arange(self._cube.max_lead + 1),
                "share_all": by_lead / by_lead.sum(),
                "share_last_365": recent / recent.sum(),
            }
        ).with_columns(cum_all=pl.col("share_all").cum_sum(), cum_last_365=pl.col("share_last_365").cum_sum())

    def completion(self, horizons: int = 30) -> pl.DataFrame:
        last = self._cube.axis.index(self._cutoff)
        t = np.arange(last + 1)
        h = np.arange(1, horizons + 1)
        observed = self._view.tail(t[:, None], h[None, :]).sum(0)  # (T, H)
        final = self._final.sum(0)
        months = [self._month_label(d) for d in self._dates]
        frame = pl.DataFrame({"month": months, "final": final}).with_columns(
            [pl.Series(f"h{k}", observed[:, k - 1]) for k in h]
        )
        agg = frame.group_by("month", maintain_order=True).agg(pl.all().sum())
        return (
            agg.unpivot(index=["month", "final"], variable_name="h", value_name="observed")
            .with_columns(
                h=pl.col("h").str.slice(1).cast(pl.Int32),
                share_observed=pl.col("observed") / pl.col("final"),
            )
            .select("month", "h", "share_observed")
        )

    def pace(self) -> pl.DataFrame:
        """Cumulative observed demand for each Azar (whole month) as a function of days before its start."""
        rows = []
        for year in (1402, 1403, 1404):
            month = JalaliMonth(year, 9)
            t_idx = np.array([self._cube.axis.index(d) for d in month.dates()])
            for k in range(0, 60):
                origin = month.start - timedelta(days=1 + k)
                if origin > self._cutoff or self._cube.axis.index(origin) < 0:
                    continue
                observed = self._cube.as_of(origin).observed(t_idx).sum()
                rows.append({"year": year, "days_before": k + 1, "observed": float(observed)})
        df = pl.DataFrame(rows)
        final = {
            y: float(self._final[:, [self._cube.axis.index(d) for d in JalaliMonth(y, 9).dates()]].sum())
            for y in (1402, 1403)
        }
        return df.with_columns(final=pl.col("year").replace_strict(final, default=None, return_dtype=pl.Float64))

    def concentration(self) -> pl.DataFrame:
        vol = self._final[:, -365:].sum(1)
        return (
            self._cities.select("city_code", "name_en", "name_fa", "province_en")
            .with_columns(volume=pl.Series(vol))
            .sort("volume", descending=True)
            .with_columns(rank=pl.int_range(1, pl.len() + 1), share=pl.col("volume") / pl.col("volume").sum())
            .with_columns(cum_share=pl.col("share").cum_sum())
        )

    def weekday(self) -> pl.DataFrame:
        last365 = self._final[:, -364:]
        dows = self._calendar.filter(pl.col("date").is_in(self._dates[-364:]))["dow"].to_numpy()
        prov = self._cities["province_en"].to_numpy()
        rows = []
        for p in [*sorted(set(prov)), "All"]:
            mask = np.ones(len(prov), bool) if p == "All" else prov == p
            series = last365[mask].sum(0)
            mean = series.mean()
            for d in range(7):
                rows.append({"province": p, "dow": d, "ratio": float(series[dows == d].mean() / mean)})
        return pl.DataFrame(rows)

    def log_activity(self) -> pl.DataFrame:
        last = self._cube.axis.index(self._cutoff)
        counts = np.diff(
            -self._view.tail(np.arange(last + 1)[:, None], np.arange(self._cube.max_lead + 2)[None, :]), axis=2
        ).sum(0)  # (T, L+1)
        start = self._cube.axis.start
        acc: dict[date, float] = {}
        for t in range(counts.shape[0]):
            for lead in range(counts.shape[1]):
                d = start + timedelta(days=t - lead)
                acc[d] = acc.get(d, 0.0) + counts[t, lead]
        frame = pl.DataFrame({"log_date": list(acc), "searches": list(acc.values())}).sort("log_date")
        # a log day is complete only if every check-in it can target (lead 0…max) is in the data
        last_complete = self._cutoff - timedelta(days=self._cube.max_lead)
        frame = frame.filter(pl.col("log_date").is_between(start, last_complete))
        return frame.with_columns(
            ratio=pl.col("searches") / pl.col("searches").rolling_median(29, center=True, min_samples=10)
        ).with_columns(anomaly=(pl.col("ratio") > 1.8) | (pl.col("ratio") < 0.55))

    def triangle(self, days: int = 120) -> pl.DataFrame:
        last = self._cube.axis.index(self._cutoff)
        t = np.arange(last - days + 1, last + 1)
        lead = np.arange(self._cube.max_lead + 2)
        counts = np.diff(-self._view.tail(t[:, None], lead[None, :]), axis=2).sum(0)
        return pl.DataFrame(
            {
                "checkin": [self._cube.axis.date(i) for i in t for _ in range(self._cube.max_lead + 1)],
                "lead": np.tile(np.arange(self._cube.max_lead + 1), len(t)),
                "searches": counts.reshape(-1),
            }
        ).with_columns(pl.col("checkin").cast(pl.Date))

    def city_summary(self) -> pl.DataFrame:
        def month_sum(year: int) -> np.ndarray:
            idx = [self._cube.axis.index(d) for d in JalaliMonth(year, 9).dates()]
            return self._final[:, idx].sum(1)

        azar_idx = np.array([self._cube.axis.index(d) for d in self._target.dates()])
        obs_1404 = self._view.observed(azar_idx).sum(1)
        prev = JalaliMonth(1403, 9)
        prev_idx = np.array([self._cube.axis.index(d) for d in prev.dates()])
        obs_1403 = self._cube.as_of(prev.start - timedelta(days=1)).observed(prev_idx).sum(1)
        return self._cities.with_columns(
            volume_365=pl.Series(self._final[:, -365:].sum(1)),
            azar_1402=pl.Series(month_sum(1402)),
            azar_1403=pl.Series(month_sum(1403)),
            obs_azar_1403_at_cutoff=pl.Series(obs_1403),
            obs_azar_1404_at_cutoff=pl.Series(obs_1404),
            aban_1404=pl.Series(
                self._final[:, [self._cube.axis.index(d) for d in JalaliMonth(1404, 8).dates()]].sum(1)
            ),
        ).with_columns(volume_share=pl.col("volume_365") / pl.col("volume_365").sum())
