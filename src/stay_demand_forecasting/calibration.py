"""Post-hoc scale calibration of the forecast remaining pickup, fitted on tuning folds only.

The L1 model is slightly conservative on recent folds (the platform grows ~30 % a year, so curves
learned on the past under-shoot). For each tuning fold we find the factor ``k`` that minimises WAPE of
``O + k·R̂`` and keep the **median** over folds, which is robust to shock folds (e.g. the June-2025 war)
without hand-picking which folds to drop. Hold-out folds are never used, so their score stays honest.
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
