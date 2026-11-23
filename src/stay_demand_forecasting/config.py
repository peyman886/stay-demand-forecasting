"""Typed, immutable project configuration loaded from YAML."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "default.yaml"


@dataclass(frozen=True)
class PathsConfig:
    raw_dir: Path
    output_dir: Path
    artifacts_dir: Path
    web_data_dir: Path


@dataclass(frozen=True)
class FilesConfig:
    searches: str
    evaluation: str
    cities: str


@dataclass(frozen=True)
class ForecastConfig:
    cutoff: date
    target_month: tuple[int, int]
    max_lead: int
    max_horizon: int


@dataclass(frozen=True)
class FeatureConfig:
    curve_window_days: int
    curve_shrinkage: float
    growth_shrinkage: float
    use_city_category: bool
    base_statistic: str
    extra_groups: tuple[str, ...] = ()  # optional feature groups (pipeline.EXTRA_GROUPS) switched on by name
    curve_parent: str = "province"  # shrinkage parent of city curves: province | cluster (curve-shape k-means)
    curve_clusters: int = 6


@dataclass(frozen=True)
class BacktestConfig:
    first_fold: tuple[int, int]
    last_fold: tuple[int, int]
    holdout_folds: tuple[str, ...]
    first_train_origin: date
    origin_stride_days: int
    train_window_days: int | None
    min_train_base: float
    exclude_windows: tuple[tuple[date, date], ...]


@dataclass(frozen=True)
class LightGBMConfig:
    num_boost_round: int
    params: dict[str, Any] = field(default_factory=dict)
    objectives: tuple[str, ...] = ("l1",)  # one model per objective, averaged
    objective_params: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True)
class DataConfig:
    clean_spikes: bool = False  # replace bot-like city-days by a typical day before building the cube (quality.py)


@dataclass(frozen=True)
class Settings:
    seed: int
    paths: PathsConfig
    files: FilesConfig
    forecast: ForecastConfig
    features: FeatureConfig
    backtest: BacktestConfig
    lightgbm: LightGBMConfig
    quantiles: tuple[float, ...]
    data: DataConfig = field(default_factory=DataConfig)

    @classmethod
    def load(cls, path: Path | str = DEFAULT_CONFIG, root: Path = PROJECT_ROOT) -> Settings:
        with Path(path).open(encoding="utf-8") as fh:
            raw = yaml.safe_load(fh)
        return cls._from_dict(raw, root)

    @classmethod
    def _from_dict(cls, raw: dict[str, Any], root: Path) -> Settings:
        p, fc, ft, bt, lg = raw["paths"], raw["forecast"], raw["features"], raw["backtest"], raw["lightgbm"]
        return cls(
            seed=int(raw["seed"]),
            paths=PathsConfig(**{k: (root / v).resolve() for k, v in p.items()}),
            files=FilesConfig(**raw["files"]),
            forecast=ForecastConfig(
                cutoff=_as_date(fc["cutoff"]),
                target_month=tuple(fc["target_month"]),
                max_lead=int(fc["max_lead"]),
                max_horizon=int(fc["max_horizon"]),
            ),
            features=FeatureConfig(
                curve_window_days=int(ft["curve_window_days"]),
                curve_shrinkage=float(ft["curve_shrinkage"]),
                growth_shrinkage=float(ft["growth_shrinkage"]),
                use_city_category=bool(ft["use_city_category"]),
                base_statistic=str(ft.get("base_statistic", "mean")),
                extra_groups=tuple(ft.get("extra_groups") or ()),
                curve_parent=str(ft.get("curve_parent", "province")),
                curve_clusters=int(ft.get("curve_clusters", 6)),
            ),
            backtest=BacktestConfig(
                first_fold=tuple(bt["first_fold"]),
                last_fold=tuple(bt["last_fold"]),
                holdout_folds=tuple(bt["holdout_folds"]),
                first_train_origin=_as_date(bt["first_train_origin"]),
                origin_stride_days=int(bt["origin_stride_days"]),
                train_window_days=bt["train_window_days"],
                min_train_base=float(bt.get("min_train_base", 0.0)),
                exclude_windows=tuple((_as_date(a), _as_date(b)) for a, b in (bt.get("exclude_windows") or [])),
            ),
            lightgbm=LightGBMConfig(
                num_boost_round=int(lg["num_boost_round"]),
                params=dict(lg["params"]),
                objectives=tuple(lg.get("objectives", [lg["params"].get("objective", "l1")])),
                objective_params={k: dict(v) for k, v in (lg.get("objective_params") or {}).items()},
            ),
            quantiles=tuple(raw["intervals"]["quantiles"]),
            data=DataConfig(clean_spikes=bool((raw.get("data") or {}).get("clean_spikes", False))),
        )

    def with_raw_dir(self, raw_dir: Path | None) -> Settings:
        """Return a copy pointing to another data directory (CLI override)."""
        if raw_dir is None:
            return self
        return replace(self, paths=replace(self.paths, raw_dir=Path(raw_dir).resolve()))


def _as_date(value: date | str) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))
