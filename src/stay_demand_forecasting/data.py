"""Loading and validating the raw CSV files."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import polars as pl

from .config import FilesConfig

SEARCH_SCHEMA = {"log_date": pl.Date, "city_code": pl.Int32, "checkin": pl.Date, "search_count": pl.Int64}
CITY_SCHEMA = {"city_code": pl.Int32, "province_code": pl.Int32, "lat": pl.Float64, "long": pl.Float64}
KEY = ("log_date", "city_code", "checkin")
# Searches of cities missing from cities.csv (a city added to the site before its metadata): up to this share of
# all searches they are dropped with a warning and every known city is still forecast; more points at a broken
# metadata file and stops the run.
UNKNOWN_CITY_MAX_SHARE = 0.01


@dataclass(frozen=True)
class RawData:
    """Search logs (history ∪ partial evaluation logs) and static city metadata."""

    history: pl.DataFrame
    evaluation: pl.DataFrame
    cities: pl.DataFrame

    @property
    def searches(self) -> pl.DataFrame:
        """All logs known at the cutoff. The two files are disjoint (validated)."""
        return pl.concat([self.history, self.evaluation], how="vertical")


class CsvDataLoader:
    """Reads the three assignment files with explicit schemas."""

    def __init__(self, raw_dir: Path, files: FilesConfig) -> None:
        self._raw_dir = raw_dir
        self._files = files

    def load(self) -> RawData:
        return RawData(
            history=self._read(self._files.searches, SEARCH_SCHEMA),
            evaluation=self._read(self._files.evaluation, SEARCH_SCHEMA),
            cities=self._read(self._files.cities, CITY_SCHEMA).sort("city_code"),
        )

    def _read(self, name: str, schema: dict[str, pl.DataType]) -> pl.DataFrame:
        path = self._raw_dir / name
        if not path.exists():
            raise FileNotFoundError(f"missing input file: {path}")
        return pl.read_csv(path, schema=schema)


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


@dataclass
class ValidationReport:
    checks: list[CheckResult] = field(default_factory=list)

    def add(self, name: str, passed: bool, detail: str) -> None:
        self.checks.append(CheckResult(name, bool(passed), detail))

    @property
    def ok(self) -> bool:
        return all(c.passed for c in self.checks)

    def raise_on_error(self) -> None:
        failed = [c for c in self.checks if not c.passed]
        if failed:
            lines = "\n".join(f"  - {c.name}: {c.detail}" for c in failed)
            raise ValueError(f"data validation failed:\n{lines}")

    def to_markdown(self) -> str:
        rows = "\n".join(f"| {'✅' if c.passed else '❌'} | {c.name} | {c.detail} |" for c in self.checks)
        return "| | check | detail |\n|---|---|---|\n" + rows


class DataValidator:
    """Assumption checks the rest of the pipeline relies on (fail fast, report everything)."""

    def __init__(self, cutoff: date, max_lead: int, target_start: date, target_end: date) -> None:
        self._cutoff = cutoff
        self._max_lead = max_lead
        self._target = (target_start, target_end)

    def validate(self, raw: RawData) -> ValidationReport:
        report = ValidationReport()
        for name, df in (("history", raw.history), ("evaluation", raw.evaluation)):
            report.add(f"{name}: no null values", df.null_count().sum_horizontal().item() == 0, f"{df.height:,} rows")
            dups = df.height - df.unique(KEY).height
            report.add(f"{name}: unique (log_date, city, checkin)", dups == 0, f"{dups} duplicates")
            report.add(
                f"{name}: positive counts",
                df["search_count"].min() > 0,
                f"min={df['search_count'].min()}",
            )
            lead = (df["checkin"] - df["log_date"]).dt.total_days()
            report.add(
                f"{name}: 0 ≤ lead ≤ {self._max_lead}",
                lead.min() >= 0 and lead.max() <= self._max_lead,
                f"lead ∈ [{lead.min()}, {lead.max()}]",
            )
            report.add(
                f"{name}: log_date ≤ cutoff",
                df["log_date"].max() <= self._cutoff,
                f"max log_date = {df['log_date'].max()}",
            )
        overlap = raw.history.join(raw.evaluation, on=list(KEY), how="inner").height
        report.add("history ∩ evaluation is empty", overlap == 0, f"{overlap} overlapping keys")
        ev = raw.evaluation["checkin"]
        report.add(
            "evaluation check-ins inside target month",
            ev.min() >= self._target[0] and ev.max() <= self._target[1],
            f"{ev.min()} … {ev.max()}",
        )
        report.add(
            "history check-ins end at cutoff (all complete)",
            raw.history["checkin"].max() <= self._cutoff,
            f"max checkin = {raw.history['checkin'].max()}",
        )
        unknown = raw.searches.filter(~pl.col("city_code").is_in(raw.cities["city_code"].to_list()))
        share = unknown["search_count"].sum() / max(raw.searches["search_count"].sum(), 1)
        report.add(
            f"searches of cities missing from cities.csv ≤ {UNKNOWN_CITY_MAX_SHARE:.0%} (dropped)",
            share <= UNKNOWN_CITY_MAX_SHARE,
            f"{unknown['city_code'].n_unique()} unknown cities, {share:.2%} of searches",
        )
        report.add(
            "city metadata unique",
            raw.cities["city_code"].n_unique() == raw.cities.height,
            f"{raw.cities.height} cities",
        )
        return report
