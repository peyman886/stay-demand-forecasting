"""Step runner: executes pipeline steps and persists their artifacts.

Steps communicate only through files in ``artifacts/`` so each one can be re-run on its own
(e.g. re-render the report without re-training).
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path

import polars as pl

from .calibration import ConformalIntervals, RemainingScaleCalibrator
from .config import PROJECT_ROOT, Settings
from .eda import EdaAnalyzer
from .geo import CityNamer
from .metrics import horizon_bucket, summarize
from .pipeline import ForecastPipeline
from .quality import DataQualityAuditor

log = logging.getLogger(__name__)
GEO_DIR = PROJECT_ROOT / "assets" / "geo"
STEPS = ("eda", "backtest", "evaluate", "forecast", "export", "report")
FINAL_MODEL = "lightgbm_calibrated"


@dataclass(frozen=True)
class ArtifactPaths:
    root: Path
    outputs: Path

    @property
    def cities(self) -> Path:
        return self.root / "cities.parquet"

    @property
    def eda(self) -> Path:
        return self.root / "eda"

    @property
    def backtest(self) -> Path:
        return self.root / "backtest"

    @property
    def forecast(self) -> Path:
        return self.root / "forecast"

    @property
    def results_csv(self) -> Path:
        return self.outputs / "results.csv"

    def ensure(self) -> None:
        for p in (self.root, self.eda, self.backtest, self.forecast, self.outputs):
            p.mkdir(parents=True, exist_ok=True)


class Runner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.pipeline = ForecastPipeline(settings)
        self.paths = ArtifactPaths(settings.paths.artifacts_dir, settings.paths.output_dir)
        self.paths.ensure()

    def run(self, steps: Iterable[str]) -> None:
        wanted = set(steps)
        for step in STEPS:
            if step in wanted:
                started = time.perf_counter()
                log.info("── step %s", step)
                getattr(self, step)()
                log.info("── step %s done in %.1fs", step, time.perf_counter() - started)

    @property
    def calibration_path(self) -> Path:
        return self.paths.backtest / "calibration.json"

    @property
    def interval_calibration_path(self) -> Path:
        return self.paths.backtest / "interval_calibration.json"

    # ------------------------------------------------------------------ shared inputs
    @cached_property
    def cities(self) -> pl.DataFrame:
        p = self.pipeline
        report = p.validate()
        (self.paths.root / "validation.md").write_text(report.to_markdown(), encoding="utf-8")
        report.raise_on_error()
        last = p.cube.axis.index(p.settings.forecast.cutoff)
        volume = p.cube.as_of(p.settings.forecast.cutoff).demand(range(last - 364, last + 1)).sum(1)
        vol = pl.DataFrame({"city_code": p.cities["city_code"], "volume": volume})
        enriched = CityNamer(PROJECT_ROOT / "configs" / "place_names_fa.yaml", GEO_DIR).enrich(p.cities, vol)
        # keep cube order (sorted by city_code) for every downstream array
        enriched = p.cities.select("city_code").join(enriched, on="city_code", how="left")
        enriched.write_parquet(self.paths.cities)
        return enriched

    # ------------------------------------------------------------------ steps
    def eda(self) -> None:
        p = self.pipeline
        tables = EdaAnalyzer(p.cube, self.cities, p.calendar_frame, p.settings.forecast.cutoff, p.target_month).run()
        for name, frame in tables.as_dict().items():
            frame.write_parquet(self.paths.eda / f"{name}.parquet")
        audit = DataQualityAuditor(p.raw.history, p.raw.evaluation, p.raw.cities, p.settings.forecast.max_lead).run()
        for name, frame in audit.as_dict().items():
            frame.write_parquet(self.paths.eda / f"{name}.parquet")
        log.info("quality audit: %s", [(r["check"], r["value"]) for r in audit.rows if r["status"] != "ok"])

    def backtest(self) -> None:
        result = self.pipeline.backtest()
        store = self.pipeline.store.frame
        stats = {
            "rows": store.height,
            "origins": store["origin"].n_unique(),
            "features": len(self.pipeline.snapshot_builder.model_features),
            "stride": self.settings.backtest.origin_stride_days,
        }
        (self.paths.backtest / "snapshot_stats.json").write_text(json.dumps(stats), encoding="utf-8")
        preds = result.predictions.with_columns(h_bucket=horizon_bucket(pl.col("h")))

        # scale calibration of R̂, fitted on tuning folds only (hold-out folds stay out-of-sample)
        gbm = preds.filter(pl.col("model") == "lightgbm")
        calibrator = RemainingScaleCalibrator().fit(gbm.filter(~pl.col("holdout")))
        calibrator.save(self.calibration_path)
        log.info("calibration factor %.2f (per tuning fold: %s)", calibrator.factor, calibrator.per_fold)
        calibrated = gbm.with_columns(
            model=pl.lit(FINAL_MODEL),
            y_hat=pl.col("obs") + calibrator.factor * (pl.col("y_hat") - pl.col("obs")),
        )
        preds = pl.concat([preds, calibrated], how="vertical")
        preds.write_parquet(self.paths.backtest / "predictions.parquet")

        importance = [
            m.feature_importance().with_columns(fold=pl.lit(fold))
            for (fold, name), m in result.fitted.items()
            if name == "lightgbm"
        ]
        pl.concat(importance).write_parquet(self.paths.backtest / "importance.parquet")
        self.explain(result)

        self.calibrate_intervals(preds)

        summary = summarize(preds, ["model", "holdout"], within=["holdout"]).sort("holdout", "wape")
        (self.paths.backtest / "summary.json").write_text(
            json.dumps(summary.to_dicts(), indent=2, default=str), encoding="utf-8"
        )
        log.info("backtest summary:\n%s", summary.select("model", "holdout", "wape", "bias"))

    def evaluate(self) -> None:
        """Business view of the hold-out folds (evaluation.py, E12): level vs shape error, high-demand nights,
        skill, under/over and growth. Reads the backtest predictions, so it re-runs in seconds without training."""
        from .evaluation import TOP_CITIES, BusinessEvaluator

        preds = pl.read_parquet(self.paths.backtest / "predictions.parquet")
        top = self.cities.sort("volume", descending=True).head(TOP_CITIES)["city_code"].to_list()
        p = self.pipeline
        result = BusinessEvaluator(preds, p.cube, p.folds).run(top)
        for name, frame in result.as_dict().items():
            frame.write_parquet(self.paths.backtest / f"{name}.parquet")
        log.info("business view (hold-out):\n%s", result.summary)

    def explain(self, result) -> None:
        """TreeSHAP of the hold-out fold models on their own (out-of-sample) test rows, per horizon bucket."""
        from .explain import ShapExplainer

        holdout = [f for f in self.pipeline.folds if f.holdout]
        importance, sample = ShapExplainer(seed=self.settings.seed).explain(self.pipeline.store, holdout, result.fitted)
        importance.write_parquet(self.paths.backtest / "shap_importance.parquet")
        sample.write_parquet(self.paths.backtest / "shap_sample.parquet")
        top = importance.filter(pl.col("h_bucket") == "all").head(5)
        log.info("SHAP top features (hold-out): %s", [(r["feature"], round(r["share"], 3)) for r in top.to_dicts()])

    def calibrate_intervals(self, preds: pl.DataFrame) -> ConformalIntervals:
        """Conformal P10–P90 band from the final model's out-of-sample backtest residuals."""
        lo_q, hi_q = self.settings.quantiles
        rows = preds.filter(pl.col("model") == FINAL_MODEL)
        holdout = sorted(rows.filter(pl.col("holdout"))["fold"].unique().to_list())
        intervals = ConformalIntervals(lo_q, hi_q).fit(rows, evaluate=holdout)
        intervals.save(self.interval_calibration_path)
        log.info(
            "conformal band, leave-one-fold-out coverage: %s",
            [(r["fold"], round(r["coverage_cells"], 3), round(r["coverage_volume"], 3)) for r in intervals.report],
        )
        return intervals

    def forecast(self) -> None:
        out, model = self.pipeline.forecast()
        calibrator = RemainingScaleCalibrator.load(self.calibration_path)
        if not self.calibration_path.exists():
            log.warning("no calibration.json (run the backtest step first); using factor 1.0")
        out = out.rename({"y_hat": "y_hat_raw"}).with_columns(
            y_hat=pl.Series(calibrator.apply(out["obs"].to_numpy(), out["y_hat"].to_numpy()))
        )
        band = ConformalIntervals.load(self.interval_calibration_path)
        lo, hi = band.band(*(out[c].to_numpy().astype(float) for c in ("h", "base", "obs", "y_hat")))
        out = out.with_columns(p10=pl.Series(lo), p90=pl.Series(hi))
        log.info("applied calibration factor %.2f and the conformal P10–P90 band", calibrator.factor)
        out.write_parquet(self.paths.forecast / "forecast.parquet")
        self._baseline_forecasts().write_parquet(self.paths.forecast / "baselines.parquet")
        model.feature_importance().write_parquet(self.paths.forecast / "importance.parquet")
        results = out.select(
            pl.col("city_code").alias("cluster_code"),
            pl.col("checkin").dt.strftime("%Y-%m-%d"),
            pl.col("y_hat").round(2).alias("predicted_demand"),
        ).sort("cluster_code", "checkin")
        self._check_results(results)
        results.write_csv(self.paths.results_csv)
        log.info(
            "wrote %s (%d rows, total %.0f)", self.paths.results_csv, results.height, results["predicted_demand"].sum()
        )

    def export(self) -> None:
        from .reporting.dashboard import DashboardExporter
        from .reporting.feature_explainer import FeatureExplainer

        out = self.settings.paths.web_data_dir
        DashboardExporter(self.paths, self.settings).export(out)
        # worked example of the features chapter, recomputed from the cube and checked against the builders
        names = pl.read_parquet(self.paths.cities).select("city_code", "name_fa", "province_fa")
        payload = FeatureExplainer(self.pipeline, names).payload()
        # the model's final answer for the same cell, so the chapter can set it next to the simple estimates
        results = pl.read_csv(self.paths.results_csv, try_parse_dates=True)
        cell = results.filter(
            (pl.col("cluster_code") == payload["city"]["code"])
            & (pl.col("checkin") == date.fromisoformat(payload["checkin"]))
        )
        payload["forecast"] = float(cell["predicted_demand"].item())
        path = out / "features.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        log.info("dashboard: %s (%.0f KB)", path.name, path.stat().st_size / 1024)

    def report(self) -> None:
        """Both technical reports: the first (report.html) and the one rewritten from scratch (report_v2.html)."""
        from .reporting.report import HtmlReportBuilder
        from .reporting.report_v2 import HtmlReportV2Builder

        HtmlReportBuilder(self.paths, self.settings).build(self.paths.outputs / "report.html")
        HtmlReportV2Builder(self.paths, self.settings).build(self.paths.outputs / "report_v2.html")

    def _baseline_forecasts(self) -> pl.DataFrame:
        """National daily forecasts of the (fit-free) benchmark methods at the real cutoff, for triangulation."""
        p = self.pipeline
        rows = p.store.origin_rows(self.settings.forecast.cutoff, p.target_month.end)
        preds = {
            name: pl.Series(name, factory().predict(rows))
            for name, factory in p.model_factories().items()
            if name != "lightgbm"
        }
        return rows.select("checkin").with_columns(**preds).group_by("checkin").agg(pl.all().sum()).sort("checkin")

    # ------------------------------------------------------------------ checks
    def _check_results(self, results: pl.DataFrame) -> None:
        n_cities = self.pipeline.cities.height
        n_days = self.pipeline.target_month.n_days
        if results.height != n_cities * n_days:
            raise ValueError(f"results.csv has {results.height} rows, expected {n_cities * n_days}")
        if results["predicted_demand"].min() < 0 or results["predicted_demand"].null_count():
            raise ValueError("results.csv contains negative or missing predictions")
        dates = sorted(set(results["checkin"].to_list()))
        if dates[0] != str(self.pipeline.target_month.start) or dates[-1] != str(self.pipeline.target_month.end):
            raise ValueError("results.csv check-in range does not match the target month")
