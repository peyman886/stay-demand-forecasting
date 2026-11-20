"""Evaluation metrics (WAPE is the assignment's official metric)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import polars as pl


def wape(y: np.ndarray, y_hat: np.ndarray) -> float:
    """Σ|ŷ − y| / Σy."""
    y, y_hat = np.asarray(y, dtype=np.float64), np.asarray(y_hat, dtype=np.float64)
    return float(np.abs(y_hat - y).sum() / y.sum())


def bias(y: np.ndarray, y_hat: np.ndarray) -> float:
    """Σŷ / Σy − 1 (positive = over-forecast)."""
    return float(np.asarray(y_hat).sum() / np.asarray(y).sum() - 1.0)


def summarize(
    frame: pl.DataFrame,
    by: Sequence[str],
    within: Sequence[str] = (),
    y: str = "y",
    y_hat: str = "y_hat",
) -> pl.DataFrame:
    """WAPE, bias, volume share and error share per group.

    ``within`` names the columns that define the population for the shares
    (e.g. ``("model", "fold")`` when ``by`` also splits by horizon bucket).
    """
    over = list(within) or None

    def share(col: str) -> pl.Expr:
        total = pl.col(col).sum().over(over) if over else pl.col(col).sum()
        return pl.col(col) / total

    return (
        frame.group_by(list(by))
        .agg(
            abs_err=(pl.col(y_hat) - pl.col(y)).abs().sum(),
            actual=pl.col(y).sum(),
            predicted=pl.col(y_hat).sum(),
            n=pl.len(),
        )
        .with_columns(
            wape=pl.col("abs_err") / pl.col("actual"),
            bias=pl.col("predicted") / pl.col("actual") - 1.0,
            volume_share=share("actual"),
            error_share=share("abs_err"),
        )
        .sort(list(by))
    )


def horizon_bucket(h: pl.Expr) -> pl.Expr:
    """Lead-time buckets used in every breakdown."""
    return (
        pl.when(h <= 7)
        .then(pl.lit("01-07"))
        .when(h <= 14)
        .then(pl.lit("08-14"))
        .when(h <= 21)
        .then(pl.lit("15-21"))
        .otherwise(pl.lit("22-31"))
    )
