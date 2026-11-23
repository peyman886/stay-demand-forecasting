"""New-city test (E11): forecast cities the model has never trained on (leave-cities-out), tuning folds only.

    uv run python scripts/cold_start_study.py                     # direct (production), no_city_id, city_profile
    uv run python scripts/cold_start_study.py no_city_id

Cities are split into four groups of similar volume (round-robin over the volume ranking). For each group and fold
the model is trained without that group's cities and then forecasts them, so every city is forecast once per fold
as a stranger: its ``city_id`` was never seen (LightGBM sends it down the "other" side of every split), while its
own level, curve and coordinates are known. The error of the same cells when the model *did* train on the city
comes from the model-study runs (``artifacts/model_study/<variant>__screen.parquet``; production from the
backtest). Results: ``artifacts/cold_start.csv`` and ``artifacts/cold_start/<variant>.parquet``.

A city with *no* history at all is a different case: every feature is empty and the forecast is what is already on
the books (``tests/test_cube_and_leakage.py::test_city_without_history_is_forecast_without_errors``).
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

import polars as pl

from stay_demand_forecasting.backtest import Backtester, SnapshotStore
from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.metrics import wape
from stay_demand_forecasting.pipeline import ForecastPipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_study import VARIANTS

log = logging.getLogger("cold_start")
COLD_FOLDS = ("Dey 1403", "Ordibehesht 1404", "Shahrivar 1404")  # three seasons, outside the war
N_GROUPS = 4
TIERS = ((1, 10, "top 10"), (11, 50, "11-50"), (51, 10_000, "51+"))


class ColdStore(SnapshotStore):
    """The full snapshot store, except that training never sees the held-out cities."""

    def __init__(self, frame: pl.DataFrame, exclude_windows, held_out: list[int]) -> None:
        super().__init__(frame, exclude_windows)
        self._held = held_out

    def training_rows(self, cutoff: date, window_days: int | None = None, min_base: float = 0.0) -> pl.DataFrame:
        return super().training_rows(cutoff, window_days, min_base).filter(~pl.col("city_code").is_in(self._held))


def city_groups(p: ForecastPipeline) -> pl.DataFrame:
    """city_code, volume rank (1 = largest) and group (round-robin over the ranking, so groups are alike)."""
    volume = p.raw.history.group_by("city_code").agg(volume=pl.col("search_count").sum())
    ranked = (
        p.cities.select("city_code")
        .join(volume, on="city_code", how="left")
        .with_columns(pl.col("volume").fill_null(0))
        .sort(["volume", "city_code"], descending=[True, False])
        .with_row_index("rank", offset=1)
    )
    return ranked.with_columns(group=((pl.col("rank") - 1) % N_GROUPS).cast(pl.Int64))


def seen_predictions(name: str, base: Settings) -> pl.DataFrame:
    """The same variant's forecasts when every city was in training (screening run or the v1.0 backtest)."""
    if VARIANTS[name].from_backtest:
        path = base.paths.artifacts_dir / "backtest" / "predictions.parquet"
        frame = pl.read_parquet(path).filter(pl.col("model") == "lightgbm")
    else:
        path = base.paths.artifacts_dir / "model_study" / f"{name}__screen.parquet"
        if not path.exists():
            raise SystemExit(f"{name}: run `scripts/model_study.py {name}` first (the seen-city baseline)")
        frame = pl.read_parquet(path)
    return frame.filter(pl.col("fold").is_in(COLD_FOLDS)).select("fold", "city_code", "checkin", y_seen="y_hat")


def run(name: str, base: Settings, groups: pl.DataFrame) -> pl.DataFrame:
    variant = VARIANTS[name]
    p = ForecastPipeline(variant.settings(base))
    bt = p.settings.backtest
    folds = [f for f in p.folds if f.name in COLD_FOLDS]
    factory = (lambda: variant.model(p)) if variant.model else p.main_model
    parts = []
    for g in range(N_GROUPS):
        held = groups.filter(pl.col("group") == g)["city_code"].to_list()
        log.info("── %s: group %d/%d (%d cities held out)", name, g + 1, N_GROUPS, len(held))
        store = ColdStore(p.store.frame, bt.exclude_windows, held)
        result = Backtester(store, folds, {"lightgbm": factory}, bt.train_window_days, bt.min_train_base).run()
        parts.append(result.predictions.filter(pl.col("city_code").is_in(held)))
    cold = pl.concat(parts).select("fold", "city_code", "checkin", "h", "obs", "y", y_cold="y_hat")
    return cold.join(seen_predictions(name, base), on=["fold", "city_code", "checkin"], how="left")


def summarise(name: str, rows: pl.DataFrame, groups: pl.DataFrame) -> pl.DataFrame:
    rows = rows.join(groups.select("city_code", "rank"), on="city_code")
    out = []
    scopes = [("all", rows)] + [(label, rows.filter(pl.col("rank").is_between(lo, hi))) for lo, hi, label in TIERS]
    scopes += [(f"fold {f}", rows.filter(pl.col("fold") == f)) for f in COLD_FOLDS]
    for scope, r in scopes:
        y = r["y"]
        out.append(
            {
                "variant": name,
                "scope": scope,
                "wape_seen": wape(y, r["y_seen"]),
                "wape_cold": wape(y, r["y_cold"]),
                "bias_seen": float(r["y_seen"].sum() / y.sum() - 1),
                "bias_cold": float(r["y_cold"].sum() / y.sum() - 1),
                "volume_share": float(y.sum() / rows["y"].sum()) if scope != "all" else 1.0,
            }
        )
    return pl.DataFrame(out)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("variants", nargs="*", default=["direct", "no_city_id", "city_profile"])
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    base = Settings.load()
    out_dir = base.paths.artifacts_dir / "cold_start"
    out_dir.mkdir(parents=True, exist_ok=True)
    groups = city_groups(ForecastPipeline(base))
    path = base.paths.artifacts_dir / "cold_start.csv"
    for name in args.variants:
        rows = run(name, base, groups)
        rows.write_parquet(out_dir / f"{name}.parquet")
        table = summarise(name, rows, groups)
        if path.exists():
            table = pl.concat([pl.read_csv(path).filter(pl.col("variant") != name), table], how="diagonal_relaxed")
        table.write_csv(path)
        log.info("%s: seen %.4f → cold %.4f", name, *table.filter(pl.col("scope") == "all").row(0)[2:4])
    with pl.Config(tbl_rows=60, tbl_width_chars=160):
        print(pl.read_csv(path))


if __name__ == "__main__":
    main()
