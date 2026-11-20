"""Transparent benchmark forecasters.

They read pre-computed as-of columns from the snapshot frame, so they are fit-free and share
exactly the same leakage guarantees as the ML model's features.
"""

from __future__ import annotations

import numpy as np
import polars as pl

from .base import Forecaster


def _col(frame: pl.DataFrame, name: str) -> np.ndarray:
    return frame[name].to_numpy().astype(np.float64)


class ObservedOnly(Forecaster):
    """ŷ = O. Lower bound: what is already on the books."""

    name = "observed_only"

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        return _col(frame, "obs")


class SeasonalNaive(Forecaster):
    """Mean final demand of the last four completed check-ins on the same weekday."""

    name = "seasonal_naive"

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        return _col(frame, "lvl_dow")


class YoYSeasonal(Forecaster):
    """Same weekday last year (±1 week smoothed) × shrunk city YoY growth."""

    name = "yoy_seasonal"

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        yoy = _col(frame, "yoy_fc")
        return np.where(np.isfinite(yoy), yoy, _col(frame, "lvl_dow"))


class AdditivePickup(Forecaster):
    """O + mean remaining pickup observed at the same horizon for recent same-weekday check-ins."""

    name = "additive_pickup"

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        return _col(frame, "obs") + np.nan_to_num(_col(frame, "add_rem"))


class MultiplicativePickup(Forecaster):
    """O / F̂(h) with city→province→national shrinkage of the completion curve."""

    name = "multiplicative_pickup"

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        return _col(frame, "pickup_mult")
