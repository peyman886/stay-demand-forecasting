"""Feature study: what does each candidate feature group from the research review add?

One snapshot store is built with *every* candidate group switched on (pipeline.EXTRA_GROUPS); each
variant then trains the production model (L1 + Tweedie LightGBM) on the core features plus some groups
and is scored with the rolling-origin backtest on *tuning* folds only (hold-out folds are never used
here). Results go to artifacts/feature_study.csv and are summarised in docs/process/EXPERIMENTS.md (E8).

    uv run python scripts/feature_study.py                       # core, core + each group, core + all
    uv run python scripts/feature_study.py --folds tuning core +activity+pace
    uv run python scripts/feature_study.py core+lead_mix         # one variant

A variant name is ``core`` followed by ``+group`` parts, or ``all`` (= core + every group).
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace

import polars as pl

from stay_demand_forecasting.backtest import Backtester
from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.metrics import summarize
from stay_demand_forecasting.pipeline import EXTRA_GROUPS, ForecastPipeline

log = logging.getLogger("feature_study")
# the five tuning folds of the earlier ablation (E3/E4), spread over the year, ~10 min per variant
SCREEN_FOLDS = ("Dey 1403", "Esfand 1403", "Ordibehesht 1404", "Tir 1404", "Shahrivar 1404")
WAR_FOLD = "Tir 1404"


def groups_of(variant: str) -> list[str]:
    if variant == "all":
        return list(EXTRA_GROUPS)
    head, *parts = variant.split("+")
    if head != "core" or any(p not in EXTRA_GROUPS for p in parts):
        raise ValueError(f"bad variant {variant!r}: use core[+group…] or all; groups: {EXTRA_GROUPS}")
    return parts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("variants", nargs="*", help="default: core, core+<each group>, all")
    parser.add_argument("--folds", choices=("screen", "tuning"), default="screen")
    parser.add_argument("--seed", type=int, default=None, help="LightGBM seed (noise check); default from config")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")

    base = Settings.load()
    if args.seed is not None:
        base = replace(base, seed=args.seed)
    suffix = f"@seed{args.seed}" if args.seed is not None else ""
    pipe = ForecastPipeline(replace(base, features=replace(base.features, extra_groups=EXTRA_GROUPS)))
    extra = pipe.extra_builders()
    candidate = {f for g in EXTRA_GROUPS for f in extra[g].model_features}
    core = [f for f in pipe.snapshot_builder.model_features if f not in candidate]
    variants = args.variants or ["core", *[f"core+{g}" for g in EXTRA_GROUPS], "all"]

    folds = [f for f in pipe.folds if not f.holdout and (args.folds == "tuning" or f.name in SCREEN_FOLDS)]
    bt = base.backtest
    path = base.paths.artifacts_dir / "feature_study.csv"
    for variant in variants:
        features = core + [f for g in groups_of(variant) for f in extra[g].model_features]
        factory = {"lightgbm": lambda feats=features: pipe.main_model(feats)}
        result = Backtester(pipe.store, folds, factory, bt.train_window_days, bt.min_train_base).run()
        preds = result.predictions
        table = summarize(preds, ["fold"]).select("fold", "wape", "bias")
        overall = summarize(preds, ["model"]).row(0, named=True)
        normal = summarize(preds.filter(pl.col("fold") != WAR_FOLD), ["model"]).row(0, named=True)
        variant_name = variant + suffix
        log.info(
            "%-28s %2d features  WAPE %.4f (w/o war fold %.4f)  bias %+.4f",
            variant_name,
            len(features),
            overall["wape"],
            normal["wape"],
            overall["bias"],
        )
        out = table.with_columns(
            variant=pl.lit(variant_name),
            fold_set=pl.lit(args.folds),
            n_features=pl.lit(len(features)),
            overall_wape=pl.lit(overall["wape"]),
            overall_bias=pl.lit(overall["bias"]),
            wape_no_war=pl.lit(normal["wape"]),
        )
        if path.exists():  # keep earlier variants; replace this one
            old = pl.read_csv(path)
            old = old.filter(~((pl.col("variant") == variant_name) & (pl.col("fold_set") == args.folds)))
            out = pl.concat([old, out], how="diagonal_relaxed")
        out.write_csv(path)
    summary = (
        pl.read_csv(path)
        .group_by("fold_set", "variant")
        .agg(pl.col("n_features", "overall_wape", "wape_no_war", "overall_bias").first())
        .sort("fold_set", "wape_no_war")
    )
    with pl.Config(tbl_rows=40):
        print(summary)


if __name__ == "__main__":
    main()
