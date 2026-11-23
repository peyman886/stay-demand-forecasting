"""Global LightGBM model on as-of snapshots.

Target and weights are chosen so that the training loss equals the WAPE numerator:

    r = R / base,  weight = base,  L1 loss  ⇒  Σ base·|r − r̂| = Σ |R − R̂|

``base`` (recent city level) makes the target scale-free, so a single model can learn
pickup dynamics shared by Tehran (~40k searches/day) and a village with a handful.

Variants used by the model study (scripts/model_study.py) — the defaults are the production model:

* ``target="total"`` learns ``y / base`` instead of ``R / base`` (direct total forecasting; ``ŷ ≥ O`` is
  still enforced by :class:`Forecaster`);
* ``target="next_day"`` learns the searches logged on the day after the origin (``R`` of a single day),
  the one-step model of the recursive forecaster (``recursive.py``);
* ``weight_fn`` multiplies the ``base`` weights (e.g. more weight on month-end or recent origins);
* ``log_target`` fits ``log1p(target)`` (with an L2 objective this estimates a geometric mean ≈ median);
* ``scaled=False`` learns the raw count (e.g. ``R`` in searches) with unit weights instead of ``R / base`` weighted
  by ``base``: the same L1 loss, but leaves hold counts instead of shares of a normal day (E13).

Categorical features (``province``, ``city_id``) arrive as the data's own codes. The model keeps the vocabulary it
was trained on and hands LightGBM positions ``0 … n−1`` in it (what LightGBM expects); a code outside the
vocabulary — a city it never trained on — becomes missing, which LightGBM sends down the same "other" side of
every split as any unseen category (E11).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import lightgbm as lgb
import numpy as np
import polars as pl

from .base import Forecaster

TARGETS = {"remaining": "remaining", "total": "y", "next_day": "next_day"}
WeightFn = Callable[[pl.DataFrame], np.ndarray]


class LightGBMForecaster(Forecaster):
    def __init__(
        self,
        features: Sequence[str],
        categorical: Sequence[str],
        params: dict[str, Any],
        num_boost_round: int,
        seed: int,
        name: str = "lightgbm",
        target: str = "remaining",
        weight_fn: WeightFn | None = None,
        log_target: bool = False,
        scaled: bool = True,
    ) -> None:
        if target not in TARGETS:
            raise ValueError(f"unknown target {target!r}; one of {sorted(TARGETS)}")
        self.name = name
        self._features = list(features)
        self._categorical = [c for c in categorical if c in self._features]
        self._params = {**params, "seed": seed, "deterministic": True, "force_row_wise": True}
        self._rounds = num_boost_round
        self._target = target
        self._weight_fn = weight_fn
        self._log = log_target
        self._scaled = scaled
        self._booster: lgb.Booster | None = None
        self._vocab: dict[int, np.ndarray] = {}  # column index → sorted category codes seen in training

    @property
    def features(self) -> list[str]:
        return list(self._features)

    @property
    def target(self) -> str:
        return self._target

    def fit(self, train: pl.DataFrame) -> LightGBMForecaster:
        base = self._scale(train)
        target = train[TARGETS[self._target]].to_numpy() / base
        if self._log:
            target = np.log1p(np.maximum(target, 0.0))
        weight = base * (self._weight_fn(train) if self._weight_fn is not None else 1.0)
        raw = self._raw_matrix(train)
        self._vocab = {}
        for name in self._categorical:
            j = self._features.index(name)
            self._vocab[j] = np.unique(raw[np.isfinite(raw[:, j]), j])
        dataset = lgb.Dataset(
            self._encode(raw),
            label=target,
            weight=weight,
            feature_name=self._features,
            categorical_feature=self._categorical,
            free_raw_data=True,
        )
        self._booster = lgb.train(self._params, dataset, num_boost_round=self._rounds)
        return self

    def _scale(self, frame: pl.DataFrame) -> np.ndarray:
        """``base`` of every row (the target's divisor and the row weight), or ones when ``scaled=False``."""
        return frame["base"].to_numpy().astype(np.float64) if self._scaled else np.ones(frame.height)

    def predict_rel(self, frame: pl.DataFrame) -> np.ndarray:
        """The learned quantity (``R``, ``y`` or next-day searches) divided by ``base`` (by 1 when ``scaled=False``),
        never negative."""
        if self._booster is None:
            raise RuntimeError(f"{self.name} is not fitted")
        raw = self._booster.predict(self._matrix(frame))
        return np.maximum(np.expm1(raw) if self._log else raw, 0.0)

    def _predict_total(self, frame: pl.DataFrame) -> np.ndarray:
        scaled = self.predict_rel(frame) * self._scale(frame)
        if self._target == "remaining":
            return frame["obs"].to_numpy() + scaled
        if self._target == "total":
            return scaled  # Forecaster.predict floors it at O
        raise ValueError("a next-day model predicts one day of searches; roll it with RecursiveForecaster")

    def contributions(self, frame: pl.DataFrame) -> np.ndarray:
        """TreeSHAP values ``(n_rows, n_features)`` of the raw score (``R/base`` for L1, log scale for Tweedie);
        each row plus the expected value (dropped here) sums to the raw prediction."""
        if self._booster is None:
            raise RuntimeError(f"{self.name} is not fitted")
        return self._booster.predict(self._matrix(frame), pred_contrib=True)[:, :-1]

    def feature_importance(self) -> pl.DataFrame:
        if self._booster is None:
            raise RuntimeError(f"{self.name} is not fitted")
        gain = self._booster.feature_importance(importance_type="gain")
        return (
            pl.DataFrame({"feature": self._features, "gain": gain.astype(np.float64)})
            .with_columns(share=pl.col("gain") / pl.col("gain").sum())
            .sort("gain", descending=True)
        )

    def _raw_matrix(self, frame: pl.DataFrame) -> np.ndarray:
        return frame.select(self._features).to_numpy().astype(np.float32)

    def _encode(self, x: np.ndarray) -> np.ndarray:
        """Categorical codes → their position in the training vocabulary; unknown codes → NaN (missing)."""
        for j, vocab in self._vocab.items():
            col = x[:, j]
            pos = np.searchsorted(vocab, col)
            known = (pos < len(vocab)) & (vocab[np.minimum(pos, len(vocab) - 1)] == col)
            x[:, j] = np.where(known, pos, np.nan)
        return x

    def _matrix(self, frame: pl.DataFrame) -> np.ndarray:
        return self._encode(self._raw_matrix(frame))
