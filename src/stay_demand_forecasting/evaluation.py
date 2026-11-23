"""Business-oriented evaluation of the backtest (E12): what WAPE alone does not tell the pricing team.

* **Level and shape.** WAPE mixes two different mistakes: how much demand a city gets in the month (which sets its
  base price) and how that demand is spread over the nights (the nightly multipliers: weekend, holiday, event).
  Rescaling each city's forecast to its true monthly total removes the first; what is left is the *shape error*.
  The *level error* is ``Σ_c |Σ_t ŷ − Σ_t y| / Σy``, and ``WAPE ≤ level + shape``.
* **High-demand nights.** A night is "high" when its demand is at least ``λ`` times the city's mean night of that
  month: from ``y`` for the truth and from ``ŷ`` (against ``ŷ``'s own mean) for the forecast, so a level error is
  not counted twice. Recall = the share of high-demand volume the forecast flagged (missed surges risk underpricing),
  precision = the share of flagged volume that was high (false alarms risk overpricing). Weighted by demand, on the
  50 largest cities. The "seasonal naive" baseline is the weekday-profile benchmark: it is the mean of the last four
  completed nights on the same weekday, a forecast that only knows "Thursdays are busy".
* **Identities, reported as diagnostics:** skill against a benchmark ``1 − WAPE/WAPE_bench``; the under/over split
  ``(WAPE ∓ bias)/2``; forecast vs actual growth over the same Jalali month a year earlier, ``ĝ − g = bias·(1 + g)``.

Every number is computed after the fact from the backtest predictions; nothing here feeds back into the model.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import polars as pl

from .backtest import Fold
from .calendar import JalaliMonth
from .cube import SearchCube

LAMBDAS = (1.2, 1.3, 1.5)  # 1.3 is the headline threshold, fixed before looking at any result
HEADLINE_LAMBDA = 1.3
TOP_CITIES = 50  # ≈ 94 % of volume; below that, a "high night" is a handful of searches
BENCHMARK = "multiplicative_pickup"  # the strongest simple method: the reference for skill
MODELS = (
    "lightgbm_calibrated",
    "multiplicative_pickup",
    "yoy_seasonal",
    "additive_pickup",
    "seasonal_naive",
)


def level_shape(pred: pl.DataFrame) -> pl.DataFrame:
    """Per model: WAPE, level error and shape error (see the module docstring)."""
    month = pred.group_by("model", "fold", "city_code").agg(sy=pl.col("y").sum(), sh=pl.col("y_hat").sum())
    scaled = pred.join(month, on=["model", "fold", "city_code"]).with_columns(
        y_scaled=pl.when(pl.col("sh") > 0)
        .then(pl.col("y_hat") * pl.col("sy") / pl.col("sh"))
        .otherwise(pl.col("sy") / pl.len().over("model", "fold", "city_code"))
    )
    cells = scaled.group_by("model").agg(
        wape=(pl.col("y_hat") - pl.col("y")).abs().sum() / pl.col("y").sum(),
        shape=(pl.col("y_scaled") - pl.col("y")).abs().sum() / pl.col("y").sum(),
    )
    level = month.group_by("model").agg(level=(pl.col("sh") - pl.col("sy")).abs().sum() / pl.col("sy").sum())
    return cells.join(level, on="model")


def high_demand(pred: pl.DataFrame, lam: float) -> pl.DataFrame:
    """Per model: demand-weighted recall and precision of the high-demand nights at threshold ``lam``."""
    group = ("model", "fold", "city_code")
    flagged = pred.with_columns(
        actual=pl.col("y") >= lam * pl.col("y").mean().over(group),
        flagged=pl.col("y_hat") >= lam * pl.col("y_hat").mean().over(group),
    )
    hit = pl.col("y") * (pl.col("actual") & pl.col("flagged"))
    return flagged.group_by("model").agg(
        recall=hit.sum() / (pl.col("y") * pl.col("actual")).sum(),
        precision=hit.sum() / (pl.col("y") * pl.col("flagged")).sum(),
        high_share=pl.col("actual").mean(),
    )


def growth(pred: pl.DataFrame, cube: SearchCube, folds: Sequence[Fold]) -> pl.DataFrame:
    """National forecast vs actual growth over the same Jalali month a year earlier, per fold and model."""
    last_year = {}
    for f in folds:
        ly = JalaliMonth(f.month.year - 1, f.month.month)
        t = np.arange(cube.axis.index(ly.start), cube.axis.index(ly.end) + 1)
        last_year[f.name] = float(cube.final_demand(t).sum()) if t.min() >= 0 else float("nan")
    starts = {f.name: f.month.start for f in folds}
    totals = pred.group_by("model", "fold").agg(y=pl.col("y").sum(), y_hat=pl.col("y_hat").sum())
    return (
        totals.with_columns(
            fold_start=pl.col("fold").replace_strict(starts, return_dtype=pl.Date),
            y_last_year=pl.col("fold").replace_strict(last_year, return_dtype=pl.Float64),
        )
        .with_columns(
            growth_actual=pl.col("y") / pl.col("y_last_year") - 1,
            growth_forecast=pl.col("y_hat") / pl.col("y_last_year") - 1,
        )
        .sort("fold_start", "model")
    )


@dataclass(frozen=True)
class BusinessEvaluation:
    summary: pl.DataFrame  # one row per model: WAPE, bias, skill, under, over, level, shape, recall, precision
    high_demand: pl.DataFrame  # model × λ: recall, precision, share of high nights
    growth: pl.DataFrame  # fold × model: forecast vs actual growth over last year

    def as_dict(self) -> dict[str, pl.DataFrame]:
        return {
            "business_summary": self.summary,
            "business_high_demand": self.high_demand,
            "business_growth": self.growth,
        }


class BusinessEvaluator:
    """The business view of the hold-out folds (out of sample), for the final model and the simple methods."""

    def __init__(self, predictions: pl.DataFrame, cube: SearchCube, folds: Sequence[Fold]) -> None:
        self._folds = [f for f in folds if f.holdout]
        self._pred = predictions.filter(pl.col("holdout") & pl.col("model").is_in(MODELS))
        self._cube = cube

    def run(self, top_cities: Sequence[int]) -> BusinessEvaluation:
        pred = self._pred
        top = pred.filter(pl.col("city_code").is_in(list(top_cities)))
        cells = pred.group_by("model").agg(
            wape=(pl.col("y_hat") - pl.col("y")).abs().sum() / pl.col("y").sum(),
            bias=pl.col("y_hat").sum() / pl.col("y").sum() - 1,
            under=(pl.col("y") - pl.col("y_hat")).clip(lower_bound=0).sum() / pl.col("y").sum(),
            over=(pl.col("y_hat") - pl.col("y")).clip(lower_bound=0).sum() / pl.col("y").sum(),
        )
        bench = cells.filter(pl.col("model") == BENCHMARK)["wape"].item()
        sweep = pl.concat([high_demand(top, lam).with_columns(lam=pl.lit(lam)) for lam in LAMBDAS])
        headline = sweep.filter(pl.col("lam") == HEADLINE_LAMBDA).select("model", "recall", "precision")
        summary = (
            cells.with_columns(skill=1 - pl.col("wape") / bench)
            .join(level_shape(pred).select("model", "level", "shape"), on="model")
            .join(headline, on="model")
            .with_columns(
                order=pl.col("model").replace_strict({m: i for i, m in enumerate(MODELS)}, return_dtype=pl.Int64)
            )
            .sort("order")
            .drop("order")
        )
        return BusinessEvaluation(summary, sweep.sort("lam", "model"), growth(pred, self._cube, self._folds))
