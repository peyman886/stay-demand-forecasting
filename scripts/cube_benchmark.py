"""How much the search cube and its tail sums save, measured on the real data.

The same three as-of quantities are computed for a sample of origins in two ways and checked to be equal:

* **direct**: filter the long search table (one row per city × check-in × log day) with Polars at every origin and
  aggregate: searches logged so far for the next 31 check-ins (``O``), the last seven days of them (``obs7``), and the
  completion-curve numerator ``Σ_t Σ_{lead ≥ h}`` over the last 56 completed check-ins (``num``);
* **cube**: the same numbers as ``AsOfView`` lookups on ``tail[c, t, l] = Σ_{L ≥ l} counts[c, t, L]``.

It also times building the cube and the full snapshot table (every feature, every origin) the way the pipeline does.

    uv run python scripts/cube_benchmark.py            # prints a table; writes artifacts/cube_benchmark.json
"""

from __future__ import annotations

import json
import time
from datetime import timedelta

import numpy as np
import polars as pl

from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.cube import SearchCube
from stay_demand_forecasting.pipeline import ForecastPipeline

H, W, SAMPLE = 31, 56, 24  # horizons, curve window, origins timed with the direct method


def direct(df: pl.DataFrame, origin, codes: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The three quantities straight from the long table (one filter + group-by pass per quantity)."""
    seen = df.filter(pl.col("log_date") <= origin)
    ahead = seen.filter(pl.col("checkin").is_between(origin + timedelta(days=1), origin + timedelta(days=H)))
    grid = pl.DataFrame({"city_code": codes}).join(
        pl.DataFrame({"h": np.arange(1, H + 1)}), how="cross"
    )  # (city, h) in the cube's order

    def to_grid(frame: pl.DataFrame) -> np.ndarray:
        agg = frame.with_columns(h=(pl.col("checkin") - pl.lit(origin)).dt.total_days()).group_by("city_code", "h")
        out = grid.join(agg.agg(pl.col("search_count").sum()), on=["city_code", "h"], how="left")
        return out["search_count"].fill_null(0).to_numpy().reshape(len(codes), H)

    obs = to_grid(ahead)
    obs7 = to_grid(ahead.filter(pl.col("log_date") > origin - timedelta(days=7)))
    past = seen.filter(pl.col("checkin").is_between(origin - timedelta(days=W - 1), origin))
    by_lead = past.group_by("city_code", "lead").agg(pl.col("search_count").sum())
    cities = pl.DataFrame({"city_code": codes})

    def at_least(h: int) -> np.ndarray:  # Σ over check-ins and leads ≥ h, per city
        sums = by_lead.filter(pl.col("lead") >= h).group_by("city_code").agg(pl.col("search_count").sum())
        return cities.join(sums, on="city_code", how="left")["search_count"].fill_null(0).to_numpy()

    num = np.stack([at_least(h) for h in range(1, H + 1)], axis=1)
    return obs, obs7, num


def via_cube(cube: SearchCube, origin) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    view = cube.as_of(origin)
    h = np.arange(1, H + 1)
    t = view.origin_idx + h
    past = view.origin_idx - np.arange(W)
    num = np.nansum(view.tail(past[:, None], h[None, :]), axis=1)
    return view.tail(t, h), view.window(t, h, h + 6), num


def timed(fn, *args):
    started = time.perf_counter()
    out = fn(*args)
    return out, time.perf_counter() - started


def main() -> None:
    p = ForecastPipeline(Settings.load())
    raw, load_s = timed(lambda: p.raw.searches)  # reads the three CSV files (Polars, typed columns)
    codes = p.cities["city_code"].to_numpy()
    searches = raw.filter(pl.col("city_code").is_in(codes.tolist()))
    long = searches.with_columns(lead=(pl.col("checkin") - pl.col("log_date")).dt.total_days())

    cube, cube_s = timed(
        SearchCube.from_searches,
        searches,
        codes,
        p.raw.history["checkin"].min(),
        p.target_month.end,
        p.settings.forecast.max_lead,
    )
    origins = p.origins()
    last = cube.axis.date(cube.axis.size - 1)
    sample = [o for o in origins if o - timedelta(days=W) >= cube.axis.start and o + timedelta(days=H) <= last]
    sample = sample[:: max(1, len(sample) // SAMPLE)][:SAMPLE]

    direct_s = cube_lookup_s = 0.0
    for o in sample:
        d, s1 = timed(direct, long, o, codes)
        c, s2 = timed(via_cube, cube, o)
        direct_s, cube_lookup_s = direct_s + s1, cube_lookup_s + s2
        for a, b in zip(d, c, strict=True):
            np.testing.assert_allclose(a, np.nan_to_num(b), rtol=0, atol=0)

    _, snapshot_s = timed(p.snapshot_builder.build_many, origins)
    tail_bytes = cube.n_cities * cube.axis.size * (cube.max_lead + 2) * 4  # int32 tail sums, one extra lead slot
    result = {
        "rows_long_table": searches.height,
        "cube_shape": [cube.n_cities, cube.axis.size, cube.max_lead + 1],
        "tail_megabytes": round(tail_bytes / 2**20, 1),
        "csv_load_seconds": round(load_s, 2),
        "cube_build_seconds": round(cube_s, 2),
        "origins_timed": len(sample),
        "direct_ms_per_origin": round(1000 * direct_s / len(sample), 1),
        "cube_ms_per_origin": round(1000 * cube_lookup_s / len(sample), 2),
        "speedup": round(direct_s / cube_lookup_s),
        "snapshot_origins": len(origins),
        "snapshot_features": len(p.snapshot_builder.model_features),
        "snapshot_seconds": round(snapshot_s, 1),
        "snapshot_ms_per_origin": round(1000 * snapshot_s / len(origins), 1),
    }
    out = p.settings.paths.artifacts_dir / "cube_benchmark.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for k, v in result.items():
        print(f"{k:24s} {v}")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
