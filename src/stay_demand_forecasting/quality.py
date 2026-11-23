"""Data-quality audit beyond schema checks (``data.DataValidator`` covers nulls, duplicates and ranges).

Looks for the things that break a demand model quietly: bot-like bursts of searches, platform-wide drops in
logging, truncated lead times, cities whose activity starts late (a level shift), and the one-night sweep.
Every check returns a row of the summary table plus a detail table the EDA can show.

``SpikeCleaner`` (optional, ``data.clean_spikes``) replaces the bot-like city-days by a typical day of the same
city before the cube is built. It is measured in the model study; the raw data stays the source of truth for
evaluation either way.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import polars as pl

SPIKE_RATIO = 5.0  # a city-day is a spike if its searches exceed 5× the city's centred 29-day median …
SPIKE_MIN = 500  # … and it has at least 500 searches
EVENT_CITIES = 3  # spikes shared by ≥ 3 cities on the same day are events (e.g. the June-2025 exodus), not bots


@dataclass
class AuditResult:
    summary: pl.DataFrame  # check, status (ok / note / warn), value, detail
    spikes: pl.DataFrame  # city-day spikes with their kind (single_city / event)
    drops: pl.DataFrame  # platform-wide log days below 0.6× of the rolling median
    late_cities: pl.DataFrame  # cities that reach 20 % of their peak month only from mid-2024
    lead_tail: pl.DataFrame  # searches per lead 40 … 59 and the geometric fit (extended to 79) sizing the truncation
    rows: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict[str, pl.DataFrame]:
        return {
            "quality_summary": self.summary,
            "quality_spikes": self.spikes,
            "quality_drops": self.drops,
            "quality_late_cities": self.late_cities,
            "quality_lead_tail": self.lead_tail,
        }


def city_day_totals(searches: pl.DataFrame) -> pl.DataFrame:
    """Searches per city and log day on a dense grid (missing = 0), with a centred 29-day median and the share
    of the day carried by its two largest rows (bots hit one or two check-in dates)."""
    cd = searches.group_by("city_code", "log_date").agg(
        n=pl.col("search_count").sum(), top2=pl.col("search_count").top_k(2).sum()
    )
    days = pl.DataFrame({"log_date": pl.date_range(searches["log_date"].min(), searches["log_date"].max(), eager=True)})
    grid = cd.select("city_code").unique().join(days, how="cross")
    cd = (
        grid.join(cd, on=["city_code", "log_date"], how="left")
        .with_columns(pl.col("n", "top2").fill_null(0))
        .sort("city_code", "log_date")
    )
    return cd.with_columns(
        med=pl.col("n").rolling_median(29, center=True, min_samples=10).over("city_code")
    ).with_columns(ratio=(pl.col("n") + 1) / (pl.col("med") + 1), concentration=pl.col("top2") / pl.col("n"))


def find_spikes(searches: pl.DataFrame) -> pl.DataFrame:
    cd = city_day_totals(searches)
    spikes = cd.filter((pl.col("ratio") > SPIKE_RATIO) & (pl.col("n") >= SPIKE_MIN))
    per_day = spikes.group_by("log_date").agg(cities_that_day=pl.len())
    return (
        spikes.join(per_day, on="log_date")
        .with_columns(
            kind=pl.when(pl.col("cities_that_day") >= EVENT_CITIES)
            .then(pl.lit("event"))
            .otherwise(pl.lit("single_city")),
            excess=pl.col("n") - pl.col("med"),
        )
        .sort("n", descending=True)
    )


class DataQualityAuditor:
    def __init__(self, searches: pl.DataFrame, evaluation: pl.DataFrame, cities: pl.DataFrame, max_lead: int) -> None:
        self._s = searches
        self._e = evaluation
        self._c = cities
        self._max_lead = max_lead

    def run(self) -> AuditResult:
        s = self._s
        total = float(s["search_count"].sum())
        rows: list[dict] = []

        ids = iter(
            (
                "log_gaps",
                "lead_truncation",
                "row_outliers",
                "bot_spikes",
                "event_spikes",
                "platform_drops",
                "late_cities",
                "no_search",
                "no_eval",
                "coords_bbox",
                "coords_dup",
            )
        )

        def add(check: str, status: str, value: str, detail: str) -> None:
            rows.append({"id": next(ids), "check": check, "status": status, "value": value, "detail": detail})

        # 1. every log day present
        days = pl.date_range(s["log_date"].min(), s["log_date"].max(), eager=True)
        missing = sorted(set(days.to_list()) - set(s["log_date"].unique().to_list()))
        add(
            "log days without any search",
            "ok" if not missing else "warn",
            str(len(missing)),
            f"{s['log_date'].min()} … {s['log_date'].max()}",
        )

        # 2. lead truncation: fit the geometric decay of the last 10 leads and size what lies beyond max_lead
        by_lead = (
            s.with_columns(lead=(pl.col("checkin") - pl.col("log_date")).dt.total_days())
            .group_by("lead")
            .agg(pl.col("search_count").sum())
            .sort("lead")
        )
        tail = by_lead.filter(pl.col("lead") >= self._max_lead - 19)
        last10 = tail.filter(pl.col("lead") >= self._max_lead - 9)
        slope, intercept = np.polyfit(last10["lead"].to_numpy(), np.log(last10["search_count"].to_numpy()), 1)
        ratio = float(np.exp(slope))
        beyond = float(last10["search_count"][-1]) * ratio / (1 - ratio)
        add(
            "searches more than 59 days ahead",
            "note",
            f"≈ {beyond / total:.1%}",
            f"none in the data; leads decay by ×{ratio:.3f} per day up to 59, so the cut-off hides"
            f" ≈ {beyond:,.0f} searches (same definition in history and evaluation)",
        )
        leads = np.arange(self._max_lead - 19, self._max_lead + 21)
        lead_tail = pl.DataFrame({"lead": leads, "fit": np.exp(intercept + slope * leads)}).join(
            tail.select(pl.col("lead").cast(pl.Int64), pl.col("search_count").cast(pl.Float64)), on="lead", how="left"
        )

        # 3. single rows far above normal
        p9999 = float(s["search_count"].quantile(0.9999))
        big = s.filter(pl.col("search_count") > 5 * p9999)
        add(
            "single rows above 5× the 99.99th percentile",
            "warn" if big.height else "ok",
            str(big.height),
            f"99.99th percentile = {p9999:,.0f}; largest row = {s['search_count'].max():,}",
        )

        # 4. city-day spikes
        spikes = find_spikes(s)
        single = spikes.filter(pl.col("kind") == "single_city")
        event = spikes.filter(pl.col("kind") == "event")
        add(
            "bot-like city-day spikes (one city only)",
            "warn" if single.height else "ok",
            str(single.height),
            f"> {SPIKE_RATIO:g}× the city's 29-day median and ≥ {SPIKE_MIN} searches; excess "
            f"{single['excess'].sum():,.0f} searches ({single['excess'].sum() / total:.2%} of all)",
        )
        add(
            "event spikes (≥ 3 cities the same day)",
            "note",
            str(event.height),
            f"days: {', '.join(str(d) for d in sorted(event['log_date'].unique().to_list()))}",
        )

        # 5. platform-wide drops, on complete log days only: a log day sees every check-in it can target (lead
        # 0 … max_lead) only if those check-ins are inside the data (first check-in … last log day)
        first_checkin = s["checkin"].min()
        last_complete = s["log_date"].max() - timedelta(days=self._max_lead)
        nat = (
            s.group_by("log_date")
            .agg(n=pl.col("search_count").sum())
            .sort("log_date")
            .filter(pl.col("log_date").is_between(first_checkin, last_complete))
        )
        nat = nat.with_columns(ratio=pl.col("n") / pl.col("n").rolling_median(29, center=True, min_samples=10))
        drops = nat.filter(pl.col("ratio") < 0.6)
        add(
            "platform-wide drops (< 0.6× of normal)",
            "note",
            str(drops.height),
            ", ".join(f"{d} ({r:.2f}×)" for d, r in zip(drops["log_date"], drops["ratio"], strict=True)),
        )

        # 6. late-starting cities (level shifts): first month with ≥ 20 % of the city's peak month
        mo = (
            s.with_columns(mo=pl.col("log_date").dt.truncate("1mo"))
            .group_by("city_code", "mo")
            .agg(pl.col("search_count").sum())
        )
        peak = mo.group_by("city_code").agg(peak=pl.col("search_count").max())
        start = (
            mo.join(peak, on="city_code")
            .filter(pl.col("search_count") >= 0.2 * pl.col("peak"))
            .group_by("city_code")
            .agg(active_from=pl.col("mo").min(), peak=pl.col("peak").first())
        )
        late = start.filter((pl.col("active_from") >= date(2024, 6, 1)) & (pl.col("peak") > 3000)).sort(
            "peak", descending=True
        )
        add(
            "cities active only from mid-2024 (peak month > 3000)",
            "note",
            str(late.height),
            "a level shift the model sees as a jump in its 28-day base; mostly new listings around Tehran",
        )

        # 7. cities with metadata but no searches, and without any Azar-1404 search by the cutoff
        searched = set(s["city_code"].unique().to_list())
        no_search = self._c.filter(~pl.col("city_code").is_in(list(searched))).height
        add("cities in cities.csv without any search", "ok" if no_search == 0 else "warn", str(no_search), "")
        no_eval = self._c.height - self._e["city_code"].n_unique()
        add(
            "cities without any Azar 1404 search by the cutoff",
            "note",
            str(no_eval),
            "they are still forecast (often 0); together they are a tiny share of volume",
        )

        # 8. coordinates
        c = self._c
        dup = c.group_by("lat", "long").agg(pl.len()).filter(pl.col("len") > 1).height
        inside = c.filter(pl.col("lat").is_between(25.0, 39.8) & pl.col("long").is_between(44.0, 63.4)).height
        add(
            "city coordinates inside Iran's bounding box",
            "ok" if inside == c.height else "warn",
            f"{inside} / {c.height}",
            "",
        )
        add("cities sharing identical coordinates", "ok" if dup == 0 else "warn", str(dup), "")

        summary = pl.DataFrame(rows)
        return AuditResult(
            summary=summary,
            spikes=spikes.select(
                "city_code", "log_date", "n", "med", "ratio", "concentration", "cities_that_day", "kind", "excess"
            ),
            drops=drops,
            late_cities=late,
            lead_tail=lead_tail,
            rows=rows,
        )


class SpikeCleaner:
    """Replaces bot-like city-days (single-city spikes) by a typical day: every row of that city and log day is
    scaled so the day's total equals the city's 29-day median. Event spikes (shared by several cities) are kept."""

    def __init__(self, searches: pl.DataFrame) -> None:
        spikes = find_spikes(searches).filter(pl.col("kind") == "single_city")
        self.days = spikes.select("city_code", "log_date", scale=(pl.col("med") / pl.col("n")).clip(0.0, 1.0))

    def apply(self, searches: pl.DataFrame) -> pl.DataFrame:
        out = searches.join(self.days, on=["city_code", "log_date"], how="left").with_columns(
            search_count=(pl.col("search_count") * pl.col("scale").fill_null(1.0))
            .round(0)
            .cast(searches["search_count"].dtype)
        )
        return out.drop("scale").filter(pl.col("search_count") > 0)
