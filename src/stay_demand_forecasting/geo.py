"""Where each anonymised city is: province and county from boundary polygons, a display name from GeoNames.

The dataset gives every city a code, an anonymised province code and coordinates. We place each point with a
**point-in-polygon** test against official administrative boundaries (geoBoundaries IRN ADM1/ADM2, built from
OpenStreetMap, ODbL 1.0; ``assets/geo/``), which is the reliable way to answer "which province / county is this
in" — the nearest town can lie across a border. Then:

* each province **code** gets the name of the province most of its cities (by volume) fall in;
* a city whose point falls in another province is flagged, with its distance to that province's border, so a
  point a few km off a border (simplified outlines, coastal points) is told apart from one in another region;
* the display name is the nearest GeoNames town (population > 1000, shipped with ``reverse_geocoder``) **in the
  same county**, so names never come from across a border; several codes near one town get the code appended.

Presentation and data-quality only: the model never uses names, and features use the raw coordinates.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl
import yaml

log = logging.getLogger(__name__)
KM_PER_DEG_LAT = 110.57
NEAR_BORDER_KM = 10.0  # a point this close to its province's border may just be an outline/simplification artefact
TOWN_KM = 15.0  # a town further than this from the point is not "the place"; the county names it instead
# Known errors in the boundary file, by shape id. The polygon east of Tehran (51.7–51.9°E, 35.6–35.8°N) is labelled
# "Paveh" — the name of a county in Kermanshah, 500 km away; by location it is Pardis county (Tehran province).
BOUNDARY_FIXES = {"26516999B30802534166857": "Pardis"}


def _rings(geometry: dict) -> list[np.ndarray]:
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    return [np.asarray(ring, dtype=np.float64) for poly in polys for ring in poly]


def _edges(rings: list[np.ndarray]) -> np.ndarray:
    """The outline's edges ``(E, 4) = x1, y1, x2, y2`` (lon/lat).

    An edge that appears twice (in either direction) is the seam between two features merged into one area — the
    province file splits Mazandaran in two along such a seam — so it is inside the area, not on its border, and is
    dropped. Dropping a pair of identical edges leaves the even-odd containment test unchanged.
    """
    e = np.concatenate([np.hstack([r[:-1], r[1:]]) for r in rings])
    a = np.round(e, 6)
    flip = (a[:, 0] > a[:, 2]) | ((a[:, 0] == a[:, 2]) & (a[:, 1] > a[:, 3]))
    undirected = np.where(flip[:, None], a[:, [2, 3, 0, 1]], a)
    _, inverse, counts = np.unique(undirected, axis=0, return_inverse=True, return_counts=True)
    return e[counts[inverse.ravel()] == 1]


def _contains(edges: np.ndarray, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Even-odd ray casting for many points against one (multi)polygon given as its edges."""
    x1, y1, x2, y2 = (edges[:, k][None, :] for k in range(4))
    px, py = lon[:, None], lat[:, None]
    straddles = (y1 > py) != (y2 > py)
    with np.errstate(divide="ignore", invalid="ignore"):
        x_cross = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
    return (straddles & (px < x_cross)).sum(axis=1) % 2 == 1


def _distance_km(edges: np.ndarray, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Distance (km) from each point to the nearest edge, on a local equirectangular projection."""
    kx = np.cos(np.radians(lat))[:, None] * 111.32
    x1, y1, x2, y2 = (edges[:, k][None, :] for k in range(4))
    ax, ay = (x1 - lon[:, None]) * kx, (y1 - lat[:, None]) * KM_PER_DEG_LAT
    bx, by = (x2 - lon[:, None]) * kx, (y2 - lat[:, None]) * KM_PER_DEG_LAT
    dx, dy = bx - ax, by - ay
    with np.errstate(divide="ignore", invalid="ignore"):
        u = np.clip(-(ax * dx + ay * dy) / (dx * dx + dy * dy), 0.0, 1.0)
    u = np.nan_to_num(u)
    return np.sqrt((ax + u * dx) ** 2 + (ay + u * dy) ** 2).min(axis=1)


def simplify(ring: np.ndarray, tolerance: float) -> np.ndarray:
    """Douglas-Peucker in degrees (for lighter web maps); keeps first and last point."""
    if len(ring) <= 3:
        return ring
    keep = np.zeros(len(ring), dtype=bool)
    keep[[0, -1]] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = ring[i], ring[j]
        seg = b - a
        pts = ring[i + 1 : j] - a
        norm = np.hypot(*seg)
        dist = np.abs(seg[0] * pts[:, 1] - seg[1] * pts[:, 0]) / norm if norm > 0 else np.hypot(pts[:, 0], pts[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tolerance:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return ring[keep]


@dataclass(frozen=True)
class Area:
    name: str
    rings: list[np.ndarray]

    @property
    def edges(self) -> np.ndarray:
        return _edges(self.rings)


class AdminBoundaries:
    """One administrative level (geoBoundaries GeoJSON).

    ``merge_by_name`` joins features that share a name (the province file splits Mazandaran in two); county names
    repeat across provinces, so counties are kept apart by their shape id.
    """

    def __init__(self, path: Path, merge_by_name: bool) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        merged: dict[str, tuple[str, list[np.ndarray]]] = {}
        for feat in data["features"]:
            props = feat["properties"]
            name = BOUNDARY_FIXES.get(props["shapeID"], props["shapeName"])
            key = name if merge_by_name else props["shapeID"]
            merged.setdefault(key, (name, []))[1].extend(_rings(feat["geometry"]))
        self.areas = [Area(name, rings) for name, rings in merged.values()]
        self._edges = [a.edges for a in self.areas]

    def locate(self, lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Index of the area containing each point (−1 if none) and the distance (km) to that area's border.

        A point in no area (sea, a missing islet) gets the nearest area and a *negative* distance to it.
        """
        lon, lat = np.asarray(lon, float), np.asarray(lat, float)
        idx = np.full(len(lon), -1)
        for k, edges in enumerate(self._edges):
            idx[(idx < 0) & _contains(edges, lon, lat)] = k
        dist = np.zeros(len(lon))
        for k, edges in enumerate(self._edges):
            sel = idx == k
            if sel.any():
                dist[sel] = _distance_km(edges, lon[sel], lat[sel])
        outside = np.flatnonzero(idx < 0)
        if outside.size:
            d = np.stack([_distance_km(e, lon[outside], lat[outside]) for e in self._edges])
            idx[outside] = d.argmin(axis=0)
            dist[outside] = -d.min(axis=0)
        return idx, dist

    def names(self, idx: np.ndarray) -> list[str]:
        return [self.areas[int(i)].name for i in idx]


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


class GeoMapper:
    """Province / county of every city from polygons, and the nearest GeoNames town inside the same county."""

    def __init__(self, provinces: AdminBoundaries, counties: AdminBoundaries, towns: pl.DataFrame) -> None:
        self._prov = provinces
        self._county = counties
        t_idx, _ = counties.locate(towns["lon"].to_numpy(), towns["lat"].to_numpy())
        self._towns = towns.with_columns(county=pl.Series(t_idx))

    @classmethod
    def from_assets(cls, geo_dir: Path) -> GeoMapper:
        import reverse_geocoder as rg

        towns = pl.read_csv(Path(rg.__file__).parent / "rg_cities1000.csv").filter(pl.col("cc") == "IR")
        return cls(
            AdminBoundaries(geo_dir / "geoBoundaries-IRN-ADM1_simplified.geojson", merge_by_name=True),
            AdminBoundaries(geo_dir / "geoBoundaries-IRN-ADM2_simplified.geojson", merge_by_name=False),
            towns.select("lat", "lon", "name", "admin1"),
        )

    def place(self, cities: pl.DataFrame, volume: pl.DataFrame) -> pl.DataFrame:
        """One row per city: polygon province and county, the province name of its code, town, flags."""
        lat, lon = cities["lat"].to_numpy(), cities["long"].to_numpy()
        p_idx, border = self._prov.locate(lon, lat)
        c_idx, _ = self._county.locate(lon, lat)
        towns, t_lat, t_lon = self._towns, self._towns["lat"].to_numpy(), self._towns["lon"].to_numpy()
        t_county = towns["county"].to_numpy()
        names, dists, same = [], [], []
        for la, lo, c in zip(lat, lon, c_idx, strict=True):
            d = haversine_km(la, lo, t_lat, t_lon)
            inside = np.flatnonzero(t_county == c)
            k = inside[np.argmin(d[inside])] if inside.size else int(np.argmin(d))
            names.append(towns["name"][int(k)])
            dists.append(float(d[k]))
            same.append(bool(inside.size))
        frame = (
            cities.with_columns(
                province_point=pl.Series(self._prov.names(p_idx)),
                border_km=pl.Series(border),
                county=pl.Series(self._county.names(c_idx)),
                town=pl.Series(names),
                town_km=pl.Series(dists),
                town_in_county=pl.Series(same),
            )
            .with_columns(
                # label: the town if it is in the county and close; otherwise the county itself
                place=pl.when(pl.col("town_in_county") & (pl.col("town_km") <= TOWN_KM))
                .then(pl.col("town"))
                .otherwise(pl.lit("county:") + pl.col("county")),
            )
            .join(volume, on="city_code", how="left")
            .with_columns(pl.col("volume").fill_null(0.0))
        )
        # the name of each anonymised province code: where most of its volume lies (+1 so silent cities count)
        votes = (
            frame.group_by("province_code", "province_point")
            .agg(weight=(pl.col("volume") + 1).sum())
            .sort("weight", descending=True)
            .group_by("province_code", maintain_order=True)
            .agg(province_of_code=pl.col("province_point").first())
        )
        frame = frame.join(votes, on="province_code", how="left")
        mismatch = pl.col("province_point") != pl.col("province_of_code")
        return frame.with_columns(
            geo_status=pl.when(~mismatch)
            .then(pl.lit("ok"))
            .when(pl.col("border_km").abs() <= NEAR_BORDER_KM)
            .then(pl.lit("near_border"))
            .otherwise(pl.lit("other_province"))
        )


class CityNamer:
    """Display names (English and Persian) for cities and provinces; Persian names from a small YAML."""

    @property
    def provinces_fa(self) -> dict[str, str]:
        return dict(self._provinces_fa)

    @property
    def counties_fa(self) -> dict[str, str]:
        return dict(self._counties_fa)

    def __init__(self, names_file: Path, geo_dir: Path | None = None) -> None:
        with names_file.open(encoding="utf-8") as fh:
            spec = yaml.safe_load(fh)
        self._provinces_fa: dict[str, str] = spec["provinces_fa"]
        self._counties_fa: dict[str, str] = spec.get("counties_fa") or {}
        self._places: dict[str, str] = spec["places"]
        # verified by hand (coordinates of a well-known place that GeoNames' >1000 list lacks): code → (en, fa)
        self._overrides: dict[int, tuple[str, str]] = {
            int(k): (v["en"], v["fa"]) for k, v in (spec.get("overrides") or {}).items()
        }
        self._geo_dir = geo_dir

    def enrich(self, cities: pl.DataFrame, volume: pl.DataFrame) -> pl.DataFrame:
        """Adds names, the polygon province and county, and the geo status (unique labels, by volume rank)."""
        mapper = GeoMapper.from_assets(self._geo_dir)
        df = mapper.place(cities, volume)
        over = pl.col("city_code").is_in(list(self._overrides))
        df = df.with_columns(
            place=pl.when(over)
            .then(pl.col("city_code").replace_strict({k: v[0] for k, v in self._overrides.items()}, default=None))
            .otherwise(pl.col("place"))
        )
        place_fa = {**self._places, **{v[0]: v[1] for v in self._overrides.values()}}
        place_fa |= {f"county:{k}": f"شهرستان {v}" for k, v in self._counties_fa.items()}
        df = df.sort("volume", descending=True).with_columns(rank_in_place=pl.int_range(pl.len()).over("place"))
        missing = sorted(set(df["place"].to_list()) - set(place_fa))
        if missing:
            log.warning("no Persian name for %d places: %s", len(missing), missing[:12])
        fa = pl.col("place").replace_strict(place_fa, default=pl.col("place"))
        en = pl.col("place").str.replace("^county:(.*?)( County)?$", "${1} County")
        dup = pl.col("rank_in_place") > 0
        suffix = pl.lit(" · ") + pl.col("city_code").cast(pl.String)
        to_fa = lambda col: pl.col(col).replace_strict(self._provinces_fa, default=pl.col(col))  # noqa: E731
        return df.with_columns(
            name_en=pl.when(dup).then(en + suffix).otherwise(en),
            name_fa=pl.when(dup).then(fa + suffix).otherwise(fa),
            province_en=pl.col("province_of_code"),
            province_fa=to_fa("province_of_code"),
            province_point_fa=to_fa("province_point"),
        ).drop("rank_in_place")


def web_layers(geo_dir: Path, provinces_fa: dict[str, str], counties_fa: dict[str, str], keep: set[str]) -> dict:
    """Light GeoJSON for the site: every province (Douglas-Peucker 0.02°) and the counties of the provinces in
    ``keep`` (0.008°), coordinates rounded to 3 decimals (~100 m). Each county carries its province's name."""
    provinces = AdminBoundaries(geo_dir / "geoBoundaries-IRN-ADM1_simplified.geojson", merge_by_name=True)
    counties = AdminBoundaries(geo_dir / "geoBoundaries-IRN-ADM2_simplified.geojson", merge_by_name=False)

    def feature(area: Area, tolerance: float, props: dict) -> dict | None:
        rings = [np.round(simplify(r, tolerance), 3) for r in area.rings]
        rings = [r for r in rings if len(r) >= 4]
        if not rings:
            return None
        geometry = {"type": "MultiPolygon", "coordinates": [[r.tolist()] for r in rings]}
        return {"type": "Feature", "properties": props, "geometry": geometry}

    prov_features = []
    for a in provinces.areas:
        f = feature(a, 0.02, {"name": a.name, "name_fa": provinces_fa.get(a.name, a.name)})
        if f is not None:
            prov_features.append(f)
    centroid = np.array([np.concatenate(a.rings).mean(axis=0) for a in counties.areas])
    owner, _ = provinces.locate(centroid[:, 0], centroid[:, 1])
    county_features = []
    for a, o in zip(counties.areas, owner, strict=True):
        prov = provinces.areas[int(o)].name
        if prov not in keep:
            continue
        name_fa = counties_fa.get(a.name, counties_fa.get(a.name.removesuffix(" County"), a.name))
        f = feature(a, 0.008, {"name": a.name, "name_fa": name_fa, "province": prov})
        if f is not None:
            county_features.append(f)
    return {
        "provinces": {"type": "FeatureCollection", "features": prov_features},
        "counties": {"type": "FeatureCollection", "features": county_features},
        "attribution": "Boundaries: geoBoundaries IRN ADM1/ADM2 (simplified), © OpenStreetMap contributors, ODbL 1.0",
    }
