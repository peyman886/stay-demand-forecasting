"""Forecaster interface shared by baselines and ML models."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
import polars as pl


class Forecaster(ABC):
    """Predicts total demand ``ŷ = O + R̂`` for snapshot rows.

    Template method: subclasses implement :meth:`_predict_total`; :meth:`predict` enforces the
    domain constraint ``ŷ ≥ O`` (demand cannot be lower than what is already logged) and falls
    back to ``O`` where a model has no opinion (NaN).
    """

    name: str = "forecaster"

    def fit(self, train: pl.DataFrame) -> Forecaster:
        return self

    def predict(self, frame: pl.DataFrame) -> np.ndarray:
        obs = frame["obs"].to_numpy().astype(np.float64)
        raw = np.asarray(self._predict_total(frame), dtype=np.float64)
        return np.maximum(np.where(np.isfinite(raw), raw, obs), obs)

    @abstractmethod
    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray: ...
