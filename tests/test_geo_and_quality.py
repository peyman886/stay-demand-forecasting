"""Geography (point-in-polygon mapping) and the data-quality audit, on toy inputs.

The last test uses the committed boundary files in ``assets/geo/`` (no dataset needed) to check a few known places.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from stay_demand_forecasting.geo import (
    BOUNDARY_FIXES,
    KM_PER_DEG_LAT,
    AdminBoundaries,
    GeoMapper,
    _contains,
    _distance_km,
    _edges,
    simplify,
)
from stay_demand_forecasting.quality import DataQualityAuditor, SpikeCleaner, find_spikes

GEO_DIR = Path(__file__).resolve().parents[1] / "assets" / "geo"


# ------------------------------------------------------------------------------------------------ geometry
def box(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def test_contains_uses_even_odd_rule():
    outer, hole = np.array(box(0, 0, 4, 4)), np.array(box(1, 1, 3, 3))
    edges = _edges([outer, hole])
    lon = np.array([0.5, 2.0, 3.5, 5.0])
    lat = np.array([0.5, 2.0, 3.5, 2.0])
    # inside the ring, inside the hole (out), inside the ring, outside everything
    assert _contains(edges, lon, lat).tolist() == [True, False, True, False]


def test_distance_to_nearest_edge_in_km():
    edges = _edges([np.array(box(0, -0.5, 1, 0.5))])
    d = _distance_km(edges, np.array([0.5, 0.5]), np.array([0.0, 0.4]))
    # from the centre the nearest edges are the horizontal ones (0.5° of latitude); 0.1° from the top edge
    assert d[0] == pytest.approx(0.5 * KM_PER_DEG_LAT, rel=1e-6)
    assert d[1] == pytest.approx(0.1 * KM_PER_DEG_LAT, rel=1e-6)


def test_simplify_drops_small_wiggles_and_keeps_corners():
    line = np.array([[0, 0], [1, 0.001], [2, -0.001], [3, 0], [3, 1], [3, 2]], dtype=float)
    out = simplify(line, tolerance=0.01)
    assert out.tolist() == [[0, 0], [3, 0], [3, 2]]


# ------------------------------------------------------------------------------------------------ boundaries
def feature(shape_id: str, name: str, ring: list[list[float]]) -> dict:
    return {
        "type": "Feature",
        "properties": {"shapeID": shape_id, "shapeName": name},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def write_layer(path: Path, features: list[dict]) -> Path:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path


@pytest.fixture
def toy_geo(tmp_path: Path) -> GeoMapper:
    """Two provinces side by side (West 0–1°, East 1–2°); West has two counties, its first split in two features."""
    provinces = write_layer(
        tmp_path / "adm1.geojson",
        [
            feature("p1", "West", box(0, 0, 1, 0.5)),
            feature("p2", "West", box(0, 0.5, 1, 1)),  # same name: merged into one province
            feature("p3", "East", box(1, 0, 2, 1)),
        ],
    )
    counties = write_layer(
        tmp_path / "adm2.geojson",
        [
            feature("c1", "W1", box(0, 0, 0.5, 1)),
            feature("c2", "W2", box(0.5, 0, 1, 1)),
            feature("c3", "E1", box(1, 0, 2, 1)),
        ],
    )
    towns = pl.DataFrame(
        {"lat": [0.5, 0.5, 0.5], "lon": [0.25, 0.55, 1.5], "name": ["Alpha", "Beta", "Gamma"], "admin1": ["", "", ""]}
    )
    return GeoMapper(
        AdminBoundaries(provinces, merge_by_name=True), AdminBoundaries(counties, merge_by_name=False), towns
    )


def test_boundaries_merge_by_name_and_apply_fixes(tmp_path: Path):
    fixed_id = next(iter(BOUNDARY_FIXES))
    layer = write_layer(
        tmp_path / "layer.geojson",
        [
            feature("a", "North", box(0, 1, 1, 2)),
            feature("b", "North", box(1, 1, 2, 2)),
            feature(fixed_id, "Paveh", box(0, 0, 1, 1)),
        ],
    )
    merged = AdminBoundaries(layer, merge_by_name=True)
    assert [a.name for a in merged.areas] == ["North", BOUNDARY_FIXES[fixed_id]]
    assert len(AdminBoundaries(layer, merge_by_name=False).areas) == 3
    # a point in the sea (outside every area) gets the nearest area and a negative distance
    idx, dist = merged.locate(np.array([0.5, 1.5, 0.5]), np.array([0.5, 1.5, -0.1]))
    assert merged.names(idx) == ["Pardis", "North", "Pardis"]
    assert dist[0] > 0 and dist[1] > 0
    assert dist[2] == pytest.approx(-0.1 * KM_PER_DEG_LAT, rel=1e-3)


def test_mapper_flags_points_and_never_names_across_a_county_border(toy_geo: GeoMapper):
    cities = pl.DataFrame(
        {
            "city_code": [1, 2, 3, 4, 5],
            "province_code": [10, 10, 10, 20, 20],
            "lat": [0.5, 0.5, 0.5, 0.5, 0.5],
            "long": [0.3, 0.45, 1.05, 1.5, 0.25],
        }
    )
    volume = pl.DataFrame({"city_code": [1, 2, 3, 4, 5], "volume": [1000.0, 500.0, 10.0, 1000.0, 5.0]})
    out = toy_geo.place(cities, volume).sort("city_code")
    # each province code is named after where most of its volume lies
    assert out["province_of_code"].to_list() == ["West", "West", "West", "East", "East"]
    # 3 is 0.05° (≈ 5.6 km) into East: near the border; 5 lies deep inside West: another province
    assert out["geo_status"].to_list() == ["ok", "ok", "near_border", "ok", "other_province"]
    # 2 is nearest to Beta (in W2, 11 km) but lies in W1, whose only town is 22 km away: the county names it;
    # 3 is in Gamma's county but 50 km from it, so the county names it too
    assert out["place"].to_list() == ["Alpha", "county:W1", "county:E1", "Gamma", "Alpha"]


@pytest.mark.skipif(not GEO_DIR.exists(), reason="boundary files not present")
def test_real_boundaries_place_known_towns():
    prov = AdminBoundaries(GEO_DIR / "geoBoundaries-IRN-ADM1_simplified.geojson", merge_by_name=True)
    county = AdminBoundaries(GEO_DIR / "geoBoundaries-IRN-ADM2_simplified.geojson", merge_by_name=False)
    # Tehran, Azarshahr (East Azerbaijan, not Isfahan), Pardis (the polygon the file calls "Paveh"), Kish (island)
    lon = np.array([51.389, 45.978, 51.77, 53.98])
    lat = np.array([35.689, 37.759, 35.74, 26.53])
    p_idx, _ = prov.locate(lon, lat)
    c_idx, _ = county.locate(lon, lat)
    assert prov.names(p_idx) == ["Tehran", "East Azerbaijan", "Tehran", "Hormozgan"]
    assert county.names(c_idx)[:3] == ["City of Tehran", "Azarshahr", "Pardis"]


# ------------------------------------------------------------------------------------------------ quality audit
START = date(2025, 1, 1)


def daily_searches(days: int = 60, cities: int = 5) -> pl.DataFrame:
    """Every city: two rows a day of 500 searches each (check-in one and two days ahead)."""
    rows = [
        (c, START + timedelta(days=d), START + timedelta(days=d + lead), 500)
        for c in range(1, cities + 1)
        for d in range(days)
        for lead in (1, 2)
    ]
    return pl.DataFrame(rows, schema=["city_code", "log_date", "checkin", "search_count"], orient="row")


def with_spikes(s: pl.DataFrame) -> pl.DataFrame:
    """City 1 gets a bot-like day (one row of 19,500) on day 20; cities 2–4 jump eightfold together on day 40."""
    bot = (
        (pl.col("city_code") == 1)
        & (pl.col("log_date") == START + timedelta(days=20))
        & (pl.col("checkin") == START + timedelta(days=21))
    )
    event = pl.col("city_code").is_in([2, 3, 4]) & (pl.col("log_date") == START + timedelta(days=40))
    return s.with_columns(
        search_count=pl.when(bot).then(19_500).when(event).then(4_000).otherwise(pl.col("search_count"))
    )


def test_spikes_are_told_apart_bot_or_event():
    spikes = find_spikes(with_spikes(daily_searches()))
    single = spikes.filter(pl.col("kind") == "single_city")
    event = spikes.filter(pl.col("kind") == "event")
    assert single.select("city_code", "log_date").rows() == [(1, START + timedelta(days=20))]
    assert single["concentration"][0] == pytest.approx(1.0)
    assert single["excess"][0] == pytest.approx(20_000 - 1_000)
    assert sorted(event["city_code"].to_list()) == [2, 3, 4]


def test_spike_cleaner_scales_bot_days_only():
    raw = with_spikes(daily_searches())
    clean = SpikeCleaner(raw).apply(raw)
    day = clean.group_by("city_code", "log_date").agg(pl.col("search_count").sum())

    def total(city: int, offset: int) -> int:
        return day.filter((pl.col("city_code") == city) & (pl.col("log_date") == START + timedelta(days=offset)))[
            "search_count"
        ].item()

    assert total(1, 20) == 1_000  # the bot day is brought back to the city's median
    assert total(2, 40) == 8_000  # events are real demand and stay
    assert total(5, 20) == 1_000
    assert clean.height == raw.height


def test_audit_sizes_the_lead_truncation_from_a_geometric_tail():
    max_lead, r = 29, 0.9
    rows = [
        (c, START + timedelta(days=d), START + timedelta(days=d + lead), round(100_000 * r**lead))
        for c in (1, 2)
        for d in range(40)
        for lead in range(max_lead + 1)
    ]
    s = pl.DataFrame(rows, schema=["city_code", "log_date", "checkin", "search_count"], orient="row")
    cities = pl.DataFrame({"city_code": [1, 2], "lat": [36.0, 36.5], "long": [51.0, 52.0]})
    result = DataQualityAuditor(s, s, cities, max_lead).run()
    summary = {row["id"]: row for row in result.summary.iter_rows(named=True)}
    # beyond / total = r^(M+1) / (1 − r^(M+1)) for a geometric series cut after lead M
    expected = r ** (max_lead + 1) / (1 - r ** (max_lead + 1))
    assert summary["lead_truncation"]["value"] == f"≈ {expected:.1%}"
    assert f"×{r:.3f}" in summary["lead_truncation"]["detail"]
    tail = result.lead_tail.filter(pl.col("lead") == max_lead + 1)
    assert tail["search_count"][0] is None  # no data past the cut-off …
    assert tail["fit"][0] == pytest.approx(2 * 40 * 100_000 * r ** (max_lead + 1), rel=0.01)  # … the fit goes on
    assert summary["log_gaps"]["status"] == "ok"
    assert summary["coords_bbox"]["value"] == "2 / 2"
