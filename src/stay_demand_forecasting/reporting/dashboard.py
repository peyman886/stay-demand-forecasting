"""Writes the JSON files consumed by the Next.js dashboard (``web/public/data``)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

from ..config import Settings
from .results import MODEL_LABELS, ResultBundle, jalali_label

log = logging.getLogger(__name__)


class DashboardExporter:
    def __init__(self, paths, settings: Settings) -> None:
        self._bundle = ResultBundle(paths, settings)
        self._settings = settings

    def export(self, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        payloads = {
            "overview.json": self._overview(),
            "cities.json": self._cities(),
            "eda.json": self._eda(),
            "model.json": self._model(),
        }
        for name, payload in payloads.items():
            path = out_dir / name
            path.write_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8"
            )
            log.info("dashboard: %s (%.0f KB)", path.name, path.stat().st_size / 1024)

    # ------------------------------------------------------------------ pages
    def _overview(self) -> dict:
        b = self._bundle
        return {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "cutoff": str(self._settings.forecast.cutoff),
            "cutoff_jalali": jalali_label(self._settings.forecast.cutoff),
            "target": {
                "name": b.target.name,
                "name_fa": b.target.name_fa,
                "start": str(b.target.start),
                "end": str(b.target.end),
            },
            "kpis": b.kpis,
            "daily": b.to_records(b.daily_forecast.drop("ly", "h_bucket", "lo", "mid", "hi", strict=False)),
            "provinces": b.to_records(b.province_forecast),
            "top_cities": b.to_records(
                b.city_forecast.head(15).select(
                    "city_code",
                    "name_fa",
                    "name_en",
                    "province_fa",
                    "forecast",
                    "observed",
                    "azar_1403",
                    "yoy",
                    "share",
                )
            ),
        }

    def _cities(self) -> dict:
        b = self._bundle
        f = b.forecast.sort("city_code", "checkin")
        daily_hist = self._city_history(days=120)
        rows = []
        for city in b.city_forecast.iter_rows(named=True):
            code = city["city_code"]
            fc = f.filter(pl.col("city_code") == code)
            hist = daily_hist.get(code, {})
            rows.append(
                {
                    **{
                        k: city[k]
                        for k in (
                            "city_code",
                            "name_fa",
                            "name_en",
                            "province_fa",
                            "province_en",
                            "province_code",
                            "lat",
                            "long",
                        )
                    },
                    **{
                        k: _num(city[k])
                        for k in (
                            "forecast",
                            "observed",
                            "azar_1403",
                            "azar_1402",
                            "aban_1404",
                            "yoy",
                            "pace",
                            "share",
                            "volume_365",
                        )
                    },
                    "daily": {
                        "obs": _arr(fc["obs"]),
                        "y_hat": _arr(fc["y_hat"]),
                        "q_lo": _arr(fc["p10"]),
                        "q_hi": _arr(fc["p90"]),
                    },
                    "history": hist,
                }
            )
        return {
            "dates": [str(d) for d in b.target.dates()],
            "jalali": [jalali_label(d) for d in b.target.dates()],
            "history_start": str(self._settings.forecast.cutoff - timedelta(days=119)),
            "cities": rows,
        }

    def _city_history(self, days: int) -> dict[int, dict[str, list[float]]]:
        """Last ``days`` completed check-ins and the same weekdays one year earlier, per city."""
        cutoff = self._settings.forecast.cutoff
        start = cutoff - timedelta(days=days - 1)
        hist = self._bundle.eda("city_daily")
        recent = hist.filter(pl.col("checkin") >= start)
        ly = hist.filter(pl.col("checkin").is_between(start - timedelta(days=364), cutoff + timedelta(days=30 - 364)))
        out: dict[int, dict[str, list[float]]] = {}
        for (code,), grp in recent.group_by("city_code"):
            out[int(code)] = {"y": _arr(grp.sort("checkin")["y"])}
        for (code,), grp in ly.group_by("city_code"):
            out.setdefault(int(code), {})["y_last_year"] = _arr(grp.sort("checkin")["y"])
        return out

    def _eda(self) -> dict:
        b = self._bundle
        completion = b.eda("completion")
        months = completion["month"].unique(maintain_order=True).to_list()
        return {
            "monthly": b.to_records(b.eda("monthly")),
            "daily": b.to_records(
                b.eda("daily").select("checkin", "jalali", "y", "obs_at_cutoff", "dow", "is_holiday")
            ),
            "lead_profile": b.to_records(b.eda("lead_profile")),
            "completion": {"months": months, "rows": b.to_records(completion)},
            "pace": b.to_records(b.eda("pace")),
            "concentration": b.to_records(b.eda("concentration").head(80)),
            "concentration_summary": {
                str(k): float(b.eda("concentration")["cum_share"][k - 1]) for k in (5, 10, 20, 50, 100)
            },
            "weekday": b.to_records(b.eda("weekday")),
            "log_activity": b.to_records(b.eda("log_activity")),
            "triangle": b.to_records(b.eda("triangle")),
        }

    def _model(self) -> dict:
        b = self._bundle
        return {
            "labels": MODEL_LABELS,
            "leaderboard": b.to_records(b.leaderboard),
            "folds": b.to_records(b.fold_table.select("model", "fold", "fold_start", "holdout", "wape", "bias")),
            "horizon": b.to_records(b.horizon_curve.select("model", "h", "wape", "bias")),
            "horizon_bucket": b.to_records(b.horizon_table.select("model", "h_bucket", "wape", "bias", "error_share")),
            "tiers": b.to_records(b.tier_table.select("model", "tier", "wape", "bias", "volume_share", "error_share")),
            "weekday": b.to_records(b.weekday_table.select("model", "dow", "wape", "bias")),
            "importance": b.to_records(b.importance_summary.head(25)),
            "coverage": b.to_records(b.coverage),
            "aggregation": b.to_records(b.aggregation),
            "settings": self._settings_summary(),
        }

    def _settings_summary(self) -> dict:
        bt, lg = self._settings.backtest, self._settings.lightgbm
        return {
            "folds": [f"{m[0]}/{m[1]}" for m in (bt.first_fold, bt.last_fold)],
            "holdout": list(bt.holdout_folds),
            "origin_stride_days": bt.origin_stride_days,
            "lightgbm": lg.params | {"num_boost_round": lg.num_boost_round},
        }


def _num(v) -> float | None:
    if v is None:
        return None
    v = float(v)
    # 6 decimals (as ResultBundle.to_records): WAPEs are shown to 0.1 %, and rounding twice (to 4 decimals
    # here, then in the browser) can flip the last digit (0.08749… → 0.0875 → "8.8%" instead of "8.7%").
    return round(v, 6) if np.isfinite(v) else None


def _arr(series: pl.Series, digits: int = 2) -> list[float]:
    return [round(float(x), digits) for x in series.to_list()]
