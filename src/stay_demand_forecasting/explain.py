"""Model explanations on out-of-sample rows: TreeSHAP importance overall and per horizon bucket.

Gain importance (``feature_importance``) says how often a feature was useful *while training*; SHAP
says how much it moved the forecasts that were actually scored. Rows are weighted by ``base`` (the
city scale), so a feature that matters for Tehran counts more than one that matters for a village,
like in WAPE. Each LightGBM member is explained in its own units (``R/base`` for L1, log scale for
Tweedie); shares are computed per member and then averaged, so the units never mix.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import numpy as np
import polars as pl

from .backtest import Fold, SnapshotStore
from .metrics import horizon_bucket
from .models import Forecaster, LightGBMForecaster, MeanEnsemble


def members(model: Forecaster) -> list[LightGBMForecaster]:
    if isinstance(model, LightGBMForecaster):
        return [model]
    if isinstance(model, MeanEnsemble):
        return [m for m in model.members if isinstance(m, LightGBMForecaster)]
    return []


class ShapExplainer:
    def __init__(self, sample_per_fold: int = 500, min_base: float = 20.0, seed: int = 42) -> None:
        self._sample = sample_per_fold
        self._min_base = min_base
        self._seed = seed

    def explain(
        self, store: SnapshotStore, folds: Iterable[Fold], fitted: Mapping[tuple[str, str], Forecaster]
    ) -> tuple[pl.DataFrame, pl.DataFrame]:
        """Returns (importance, sample).

        importance: feature × h_bucket (``all`` included) → mean base-weighted share of |SHAP|.
        sample: rows of the L1 member for dependence plots (feature value and SHAP of the top features).
        """
        shares: list[pl.DataFrame] = []
        samples: list[pl.DataFrame] = []
        rng = np.random.default_rng(self._seed)
        for fold in folds:
            model = fitted.get((fold.name, "lightgbm"))
            if model is None:
                continue
            rows = store.origin_rows(fold.origin, fold.last_checkin)
            weight = rows["base"].to_numpy().astype(np.float64)
            bucket = rows.select(horizon_bucket(pl.col("h"))).to_series().to_numpy()
            for member in members(model):
                shap = np.abs(member.contributions(rows)) * weight[:, None]
                for name, mask in [("all", np.ones(len(rows), bool))] + [(b, bucket == b) for b in np.unique(bucket)]:
                    total = shap[mask].sum(axis=0)
                    shares.append(
                        pl.DataFrame(
                            {
                                "feature": member.features,
                                "h_bucket": name,
                                "share": total / total.sum(),
                                "fold": fold.name,
                                "member": member.name,
                            }
                        )
                    )
            l1 = next((m for m in members(model) if m.name.endswith("l1")), None)
            if l1 is not None:
                eligible = np.flatnonzero(weight >= self._min_base)
                pick = rng.choice(eligible, size=min(self._sample, eligible.size), replace=False)
                sub = rows[np.sort(pick)]
                values = l1.contributions(sub)
                samples.append(
                    sub.select(list(dict.fromkeys(["city_code", "checkin", "h", "base", *l1.features])))
                    .with_columns(fold=pl.lit(fold.name))
                    .with_columns(pl.Series(f"shap__{f}", values[:, j]) for j, f in enumerate(l1.features))
                )
        importance = (
            pl.concat(shares)
            .group_by("feature", "h_bucket")
            .agg(share=pl.col("share").mean(), sd=pl.col("share").std())
            .sort("h_bucket", "share", descending=[False, True])
        )
        return importance, pl.concat(samples) if samples else pl.DataFrame()
