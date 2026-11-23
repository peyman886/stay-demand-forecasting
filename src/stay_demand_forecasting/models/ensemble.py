"""Equal-weight average of several forecasters (each already enforces ŷ ≥ O)."""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
import polars as pl

from .base import Forecaster
from .gbm import LightGBMForecaster


class MeanEnsemble(Forecaster):
    """Averages members' total-demand forecasts. Simple averages are hard to beat (M4/M5 lesson)
    and need no extra weights to tune, so nothing is fitted on the validation folds."""

    def __init__(self, members: Sequence[Forecaster], name: str = "ensemble") -> None:
        if not members:
            raise ValueError("an ensemble needs at least one member")
        self.name = name
        self._members = list(members)

    @property
    def members(self) -> list[Forecaster]:
        return list(self._members)

    def fit(self, train: pl.DataFrame) -> MeanEnsemble:
        for member in self._members:
            member.fit(train)
        return self

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        return np.mean([m.predict(frame) for m in self._members], axis=0)

    def feature_importance(self) -> pl.DataFrame:
        """Mean gain share over LightGBM members."""
        tables = [m.feature_importance() for m in self._members if isinstance(m, LightGBMForecaster)]
        return (
            pl.concat(tables)
            .group_by("feature")
            .agg(pl.col("gain").mean(), pl.col("share").mean())
            .sort("gain", descending=True)
        )


class HorizonBucketForecaster(Forecaster):
    """One model per horizon bucket (1–7, 8–14, 15–21, 22–31), as some Favorita/Recruit winners did.

    The production model is a single model with ``h`` as a feature; this variant lets the model study test
    whether separate models for short and long horizons do better."""

    def __init__(self, factory: Callable[[], Forecaster], edges: Sequence[int] = (7, 14, 21), name: str = "lightgbm"):
        self.name = name
        self._edges = np.asarray(edges)
        self._models = [factory() for _ in range(len(edges) + 1)]

    def _bucket(self, frame: pl.DataFrame) -> np.ndarray:
        return np.searchsorted(self._edges, frame["h"].to_numpy(), side="left")

    def fit(self, train: pl.DataFrame) -> HorizonBucketForecaster:
        bucket = self._bucket(train)
        for b, model in enumerate(self._models):
            model.fit(train.filter(pl.Series(bucket == b)))
        return self

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        bucket = self._bucket(frame)
        out = frame["obs"].to_numpy().astype(np.float64)
        for b, model in enumerate(self._models):
            idx = np.flatnonzero(bucket == b)
            if idx.size:
                out[idx] = model.predict(frame[idx])
        return out
