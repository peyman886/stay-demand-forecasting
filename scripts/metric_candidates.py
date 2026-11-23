"""Checks behind the business-metric choice (E12): why NDCG@K, Capture@K and Peak Hit Rate@3 were dropped and why
the high-demand threshold is relative to the month itself. Reads the backtest predictions; hold-out folds only.

    uv run python scripts/metric_candidates.py

Prints, per model: NDCG@10 and Capture@10 of the city ranking by monthly totals; Peak Hit Rate@3 on the 50 largest
cities (next to a weekday profile: each city's mean by weekday over the 8 weeks before the origin); and how many
nights a threshold anchored before the origin (1.3 × the city's 8-week median) calls "high" in each of the 12 folds.
The metrics that were kept live in src/stay_demand_forecasting/evaluation.py (`sdf evaluate`).
"""

from __future__ import annotations

import numpy as np
import polars as pl

from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.pipeline import ForecastPipeline

MODELS = ["lightgbm_calibrated", "multiplicative_pickup", "yoy_seasonal", "additive_pickup", "seasonal_naive"]
K = 10


def weekday_profile(p: ForecastPipeline, base: pl.DataFrame) -> pl.DataFrame:
    """Each night gets the city's mean final demand on that weekday over the 56 completed nights before the origin."""
    cube, dow = p.cube, p.calendar_frame["dow"].to_numpy()
    rows = []
    for fold in p.folds:
        view = cube.as_of(fold.origin)
        past = view.origin_idx - np.arange(56)
        demand = view.demand(past)
        profile = np.stack([demand[:, dow[past] == d].mean(axis=1) for d in range(7)], axis=1)
        t = np.arange(cube.axis.index(fold.month.start), cube.axis.index(fold.last_checkin) + 1)
        for ci, c in enumerate(cube.city_codes):
            rows += [(fold.name, int(c), cube.axis.date(int(tt)), float(profile[ci, dow[tt]])) for tt in t]
    frame = pl.DataFrame(rows, schema=["fold", "city_code", "checkin", "y_hat"], orient="row")
    return base.join(frame, on=["fold", "city_code", "checkin"]).with_columns(model=pl.lit("weekday_profile_8w"))


def ranking(d: pl.DataFrame) -> pl.DataFrame:
    out, disc = [], 1 / np.log2(np.arange(2, K + 2))
    for (model, _fold), g in d.group_by("model", "fold"):
        m = g.group_by("city_code").agg(y=pl.col("y").sum(), yh=pl.col("y_hat").sum())
        top_pred, top_true = m.sort("yh", descending=True).head(K), m.sort("y", descending=True).head(K)
        ndcg = float((top_pred["y"].to_numpy() * disc).sum() / (top_true["y"].to_numpy() * disc).sum())
        out.append({"model": model, "ndcg": ndcg, "capture": float(top_pred["y"].sum() / top_true["y"].sum())})
    return pl.DataFrame(out).group_by("model").agg(pl.col("ndcg", "capture").mean()).sort("ndcg", descending=True)


def peak_hit(d: pl.DataFrame) -> pl.DataFrame:
    key = ("model", "fold", "city_code")
    r = d.with_columns(
        true_rank=pl.col("y").rank("ordinal", descending=True).over(key),
        pred_rank=pl.col("y_hat").rank("ordinal", descending=True).over(key),
    )
    hits = r.group_by(key).agg(hit=((pl.col("true_rank") <= 3) & (pl.col("pred_rank") <= 3)).sum() / 3)
    return hits.group_by("model").agg(pl.col("hit").mean()).sort("hit", descending=True)


def main() -> None:
    p = ForecastPipeline(Settings.load())
    pred = pl.read_parquet(p.settings.paths.artifacts_dir / "backtest" / "predictions.parquet")
    pred = pred.filter(pl.col("model").is_in(MODELS)).select(
        "fold", "holdout", "model", "city_code", "checkin", "y", "y_hat"
    )
    base = pred.filter(pl.col("model") == MODELS[0]).select("fold", "holdout", "city_code", "checkin", "y")
    both = pl.concat([pred, weekday_profile(p, base).select(pred.columns)], how="vertical_relaxed")
    holdout = both.filter(pl.col("holdout"))
    volume = holdout.filter(pl.col("model") == MODELS[0]).group_by("city_code").agg(v=pl.col("y").sum())
    top50 = volume.sort("v", descending=True).head(50)["city_code"].to_list()
    with pl.Config(tbl_rows=20):
        print(f"NDCG@{K} / Capture@{K} of the city ranking (hold-out, mean of 3 folds)")
        print(ranking(holdout))
        print("Peak Hit Rate@3, 50 largest cities (hold-out)")
        print(peak_hit(holdout.filter(pl.col("city_code").is_in(top50))))
        # a threshold anchored before the origin measures the season, not the peak nights
        medians = []
        for fold in p.folds:
            view = p.cube.as_of(fold.origin)
            med = np.median(view.demand(view.origin_idx - np.arange(56)), axis=1)
            medians += [(fold.name, int(c), float(v)) for c, v in zip(p.cube.city_codes, med, strict=True)]
        med = pl.DataFrame(medians, schema=["fold", "city_code", "b"], orient="row")
        share = (
            base.filter(pl.col("city_code").is_in(top50))
            .join(med, on=["fold", "city_code"])
            .group_by("fold")
            .agg(high=(pl.col("y") >= 1.3 * pl.col("b")).mean())
            .sort("high")
        )
        print("share of nights ≥ 1.3 × the 8-week median before the origin, per fold (50 largest cities)")
        print(share)


if __name__ == "__main__":
    main()
