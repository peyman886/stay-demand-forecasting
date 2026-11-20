"""Display names for anonymised cities via offline reverse geocoding (presentation only).

The model never uses names. ``reverse_geocoder`` ships GeoNames places (population > 1000), so a
name is the *nearest* town to the given coordinates; several codes can map to the same town
(villas/villages around it), in which case the code is appended to keep labels unique.
"""

from __future__ import annotations

import logging
from pathlib import Path

import polars as pl
import yaml

log = logging.getLogger(__name__)


class CityNamer:
    def __init__(self, names_file: Path) -> None:
        with names_file.open(encoding="utf-8") as fh:
            spec = yaml.safe_load(fh)
        self._provinces = {int(k): v for k, v in spec["provinces"].items()}
        self._places: dict[str, str] = spec["places"]

    def enrich(self, cities: pl.DataFrame, volume: pl.DataFrame) -> pl.DataFrame:
        """Adds ``name_en``, ``name_fa``, ``province_en``, ``province_fa`` (unique labels, by volume rank)."""
        names = self._nearest_places(cities)
        df = (
            cities.with_columns(place=pl.Series(names, dtype=pl.String))
            .join(volume, on="city_code", how="left")
            .with_columns(pl.col("volume").fill_null(0))
            .sort("volume", descending=True)
            .with_columns(rank_in_place=pl.int_range(pl.len()).over("place"))
        )
        dup = pl.col("rank_in_place") > 0
        suffix = pl.lit(" · ") + pl.col("city_code").cast(pl.String)
        return df.with_columns(
            name_en=pl.when(dup).then(pl.col("place") + suffix).otherwise(pl.col("place")),
            name_fa=pl.when(dup)
            .then(pl.col("place").replace_strict(self._places, default=pl.col("place")) + suffix)
            .otherwise(pl.col("place").replace_strict(self._places, default=pl.col("place"))),
            province_en=pl.col("province_code").replace_strict(
                {k: v["en"] for k, v in self._provinces.items()}, default=pl.lit("Other"), return_dtype=pl.String
            ),
            province_fa=pl.col("province_code").replace_strict(
                {k: v["fa"] for k, v in self._provinces.items()}, default=pl.lit("سایر"), return_dtype=pl.String
            ),
        ).drop("rank_in_place")

    @staticmethod
    def _nearest_places(cities: pl.DataFrame) -> list[str]:
        try:
            import reverse_geocoder as rg
        except ImportError:  # optional: fall back to codes
            log.warning("reverse_geocoder not installed; using city codes as names")
            return [str(c) for c in cities["city_code"]]
        coords = list(zip(cities["lat"].to_list(), cities["long"].to_list(), strict=True))
        return [r["name"] for r in rg.search(coords, mode=1, verbose=False)]
