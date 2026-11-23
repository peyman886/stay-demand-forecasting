"""Post-hoc calibration: scale of the remaining pickup (point forecast) and conformal prediction intervals.

**Point forecast.** The model is slightly conservative on recent folds (the platform grows ~30 % a year,
so curves learned on the past under-shoot). For each tuning fold we find the factor ``k`` that minimises WAPE
of ``O + k·R̂`` and keep the **median** over folds, which is robust to shock folds (e.g. the June-2025 war)
without hand-picking which folds to drop. Hold-out folds are never used, so their score stays honest.

**Intervals.** Mondrian split-conformal band: every backtest fold's predictions are out-of-sample (each fold's
model only saw the past), so their relative residuals ``z = (y − ŷ) / max(R̂, 1)`` are honest calibration data.
We take volume-weighted 10th/90th percentiles of ``z`` per (horizon bucket × city-size tier) and set
``[ŷ + z₁₀·R̂, ŷ + z₉₀·R̂]`` (never below O). Coverage is checked leave-one-fold-out on the hold-out folds.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import polars as pl

GRID = np.round(np.arange(0.80, 1.301, 0.01), 2)


@dataclass
class RemainingScaleCalibrator:
    factor: float = 1.0
    per_fold: dict[str, float] = field(default_factory=dict)

    def fit(self, predictions: pl.DataFrame) -> RemainingScaleCalibrator:
        """``predictions``: one model's backtest rows (fold, obs, y, y_hat) on tuning folds."""
        for (fold,), rows in predictions.group_by("fold"):
            obs, y, remaining = (rows[c].to_numpy() for c in ("obs", "y", "y_hat"))
            remaining = remaining - obs
            errors = [np.abs(obs + k * remaining - y).sum() for k in GRID]
            self.per_fold[str(fold)] = float(GRID[int(np.argmin(errors))])
        self.factor = float(np.median(list(self.per_fold.values()))) if self.per_fold else 1.0
        return self

    def apply(self, obs: np.ndarray, y_hat: np.ndarray) -> np.ndarray:
        return obs + self.factor * (y_hat - obs)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps({"factor": self.factor, "per_fold": self.per_fold}, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> RemainingScaleCalibrator:
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(float(data["factor"]), dict(data["per_fold"]))


@dataclass
class HorizonScaleCalibrator:
    """One scale ``k`` per horizon bucket (model study): the median over tuning folds of each fold's WAPE-optimal
    ``k`` within the bucket. Compared with the single global ``k`` leave-one-fold-out in scripts/model_study.py."""

    factors: dict[str, float] = field(default_factory=dict)

    def fit(self, predictions: pl.DataFrame) -> HorizonScaleCalibrator:
        """``predictions``: rows with fold, h_bucket, obs, y, y_hat (uncalibrated)."""
        for (bucket,), rows in predictions.group_by("h_bucket"):
            self.factors[str(bucket)] = RemainingScaleCalibrator().fit(rows).factor
        return self

    def apply(self, obs: np.ndarray, y_hat: np.ndarray, h_bucket: np.ndarray) -> np.ndarray:
        k = np.array([self.factors.get(str(b), 1.0) for b in h_bucket])
        return obs + k * (y_hat - obs)


H_EDGES = (7, 14, 21)  # horizon buckets 1–7, 8–14, 15–21, 22–31
TIER_EDGES = (100.0, 1000.0)  # city scale (base): small < 100 ≤ medium < 1000 ≤ large


def _groups(h: np.ndarray, base: np.ndarray) -> np.ndarray:
    hb = np.searchsorted(np.array(H_EDGES), h, side="left")
    tier = np.searchsorted(np.array(TIER_EDGES), base, side="right")
    return hb * 10 + tier


def _weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values)
    cum = np.cumsum(weights[order])
    return float(np.interp(q * cum[-1], cum, values[order]))


@dataclass
class ConformalIntervals:
    """Mondrian split-conformal P10–P90 band (see module docstring)."""

    lo_q: float = 0.1
    hi_q: float = 0.9
    table: dict[int, tuple[float, float]] = field(default_factory=dict)
    report: list[dict] = field(default_factory=list)

    @staticmethod
    def _arrays(rows: pl.DataFrame) -> tuple[np.ndarray, ...]:
        return tuple(rows[c].to_numpy().astype(np.float64) for c in ("h", "base", "obs", "y_hat"))

    def _fit_table(self, rows: pl.DataFrame) -> dict[int, tuple[float, float]]:
        h, base, obs, y_hat = self._arrays(rows)
        scale = np.maximum(y_hat - obs, 1.0)
        z = (rows["y"].to_numpy() - y_hat) / scale
        groups = _groups(h, base)
        weights = np.maximum(y_hat, 1.0)
        return {
            int(g): (
                _weighted_quantile(z[groups == g], weights[groups == g], self.lo_q),
                _weighted_quantile(z[groups == g], weights[groups == g], self.hi_q),
            )
            for g in np.unique(groups)
        }

    def band(
        self,
        h: np.ndarray,
        base: np.ndarray,
        obs: np.ndarray,
        y_hat: np.ndarray,
        table: dict[int, tuple[float, float]] | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        table = table or self.table
        groups = _groups(h, base)
        z_lo = np.array([table.get(int(g), (0.0, 0.0))[0] for g in groups])
        z_hi = np.array([table.get(int(g), (0.0, 0.0))[1] for g in groups])
        scale = np.maximum(y_hat - obs, 1.0)
        return np.maximum(y_hat + z_lo * scale, obs), np.maximum(y_hat + z_hi * scale, y_hat)

    def fit(self, rows: pl.DataFrame, evaluate: list[str]) -> ConformalIntervals:
        """``rows``: out-of-sample backtest rows (fold, h, base, obs, y, y_hat) of the final model."""
        for fold in evaluate:
            table = self._fit_table(rows.filter(pl.col("fold") != fold))
            test = rows.filter(pl.col("fold") == fold)
            lo, hi = self.band(*self._arrays(test), table=table)
            y = test["y"].to_numpy()
            inside = (y >= lo) & (y <= hi)
            self.report.append(
                {
                    "fold": fold,
                    "coverage_cells": float(inside.mean()),
                    "coverage_volume": float((inside * y).sum() / y.sum()),
                }
            )
        self.table = self._fit_table(rows)
        return self

    def save(self, path: Path) -> None:
        payload = {
            "quantiles": [self.lo_q, self.hi_q],
            "table": {str(k): v for k, v in self.table.items()},
            "leave_one_fold_out": self.report,
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> ConformalIntervals:
        data = json.loads(path.read_text(encoding="utf-8"))
        table = {int(k): tuple(v) for k, v in data["table"].items()}
        return cls(data["quantiles"][0], data["quantiles"][1], table, list(data["leave_one_fold_out"]))
