"""Global LightGBM model on as-of snapshots.

Target and weights are chosen so that the training loss equals the WAPE numerator:

    r = R / base,  weight = base,  L1 loss  ⇒  Σ base·|r − r̂| = Σ |R − R̂|

``base`` (recent city level) makes the target scale-free, so a single model can learn
pickup dynamics shared by Tehran (~40k searches/day) and a village with a handful.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import lightgbm as lgb
import numpy as np
import polars as pl

from .base import Forecaster


class LightGBMForecaster(Forecaster):
    def __init__(
        self,
        features: Sequence[str],
        categorical: Sequence[str],
        params: dict[str, Any],
        num_boost_round: int,
        seed: int,
        name: str = "lightgbm",
    ) -> None:
        self.name = name
        self._features = list(features)
        self._categorical = [c for c in categorical if c in self._features]
        self._params = {**params, "seed": seed, "deterministic": True, "force_row_wise": True}
        self._rounds = num_boost_round
        self._booster: lgb.Booster | None = None

    @property
    def features(self) -> list[str]:
        return list(self._features)

    def fit(self, train: pl.DataFrame) -> LightGBMForecaster:
        base = train["base"].to_numpy().astype(np.float64)
        target = train["remaining"].to_numpy() / base
        dataset = lgb.Dataset(
            self._matrix(train),
            label=target,
            weight=base,
            feature_name=self._features,
            categorical_feature=self._categorical,
            free_raw_data=True,
        )
        self._booster = lgb.train(self._params, dataset, num_boost_round=self._rounds)
        return self

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        if self._booster is None:
            raise RuntimeError(f"{self.name} is not fitted")
        r_hat = np.maximum(self._booster.predict(self._matrix(frame)), 0.0)
        return frame["obs"].to_numpy() + r_hat * frame["base"].to_numpy()

    def feature_importance(self) -> pl.DataFrame:
        if self._booster is None:
            raise RuntimeError(f"{self.name} is not fitted")
        gain = self._booster.feature_importance(importance_type="gain")
        return (
            pl.DataFrame({"feature": self._features, "gain": gain.astype(np.float64)})
            .with_columns(share=pl.col("gain") / pl.col("gain").sum())
            .sort("gain", descending=True)
        )

    def _matrix(self, frame: pl.DataFrame) -> np.ndarray:
        return frame.select(self._features).to_numpy().astype(np.float32)
