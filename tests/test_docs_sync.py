"""The site (docs/guide + web/) must describe the code as it is. See CLAUDE.md, "Keep the site in sync".

These checks need no data: they read the feature builders, the chapters and the web registries as text.
The numeric side is guarded by ``FeatureExplainer`` (``sdf export`` fails if the worked example drifts).
"""

from __future__ import annotations

import re
from pathlib import Path

import polars as pl
import pytest

from stay_demand_forecasting.candidate_features import (
    ActivityFeatures,
    CalendarExtraFeatures,
    CityProfileFeatures,
    CurveDriftFeatures,
    GeoFeatures,
    LastYearAlignFeatures,
    LeadMixFeatures,
    LongLevelFeatures,
    PaceFeatures,
)
from stay_demand_forecasting.config import Settings
from stay_demand_forecasting.features import (
    AdditivePickupFeatures,
    CalendarFeatures,
    CompletionCurveFeatures,
    LevelFeatures,
    MarketFeatures,
    ObservedFeatures,
    SeasonalFeatures,
    StaticCityFeatures,
)
from stay_demand_forecasting.pipeline import EXTRA_GROUPS

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "guide"
SRC = ROOT / "src" / "stay_demand_forecasting"
WEB = ROOT / "web" / "src"
GROUP_CLASS = {
    "lead_mix": LeadMixFeatures,
    "activity": ActivityFeatures,
    "pace": PaceFeatures,
    "long_level": LongLevelFeatures,
    "calendar_extra": CalendarExtraFeatures,
    "last_year_align": LastYearAlignFeatures,
    "geo": GeoFeatures,
    "curve_drift": CurveDriftFeatures,
    "city_profile": CityProfileFeatures,
}


def model_features() -> list[str]:
    cities = pl.DataFrame({"city_code": [1], "province_code": [1], "lat": [0.0], "long": [0.0]})
    static = StaticCityFeatures(cities, use_city_category=True)
    builders = (
        ObservedFeatures,
        CompletionCurveFeatures,
        AdditivePickupFeatures,
        LevelFeatures,
        SeasonalFeatures,
        MarketFeatures,
        CalendarFeatures,
    )
    extra = [f for g in Settings.load().features.extra_groups for f in GROUP_CLASS[g].model_features]
    return [f for b in builders for f in b.model_features] + list(static.model_features) + extra


def test_candidate_groups_are_all_known() -> None:
    assert set(GROUP_CLASS) == set(EXTRA_GROUPS)


def chapters() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(GUIDE.glob("*.md"))}


def test_every_model_feature_is_explained_in_the_features_chapter() -> None:
    chapter = (GUIDE / "04-features.md").read_text(encoding="utf-8")
    missing = [f for f in model_features() if f"`{f}`" not in chapter]
    assert not missing, f"docs/guide/04-features.md does not explain: {missing}"


def test_feature_info_matches_the_model_features() -> None:
    info = (WEB / "lib" / "featureInfo.ts").read_text(encoding="utf-8")
    keys = set(re.findall(r"^\s{2}(\w+): \{ group:", info, flags=re.M))
    features = set(model_features())
    assert not features - keys, f"web/src/lib/featureInfo.ts is missing: {sorted(features - keys)}"
    assert not keys - features, f"web/src/lib/featureInfo.ts describes removed features: {sorted(keys - features)}"


@pytest.mark.parametrize(("name", "text"), chapters().items())
def test_figure_markers_are_registered(name: str, text: str) -> None:
    figure_ids = set(
        re.findall(r'^\s+"([\w-]+)",$', (WEB / "components" / "Figure.tsx").read_text(encoding="utf-8"), flags=re.M)
    )
    specs = (WEB / "lib" / "figures.ts").read_text(encoding="utf-8")
    for fid in re.findall(r"\{\{figure:([\w-]+)\}\}", text):
        assert fid in figure_ids, f"{name}: figure '{fid}' is not in FIGURE_IDS (web/src/components/Figure.tsx)"
        assert re.search(rf'^\s+"?{re.escape(fid)}"?: ', specs, flags=re.M), (
            f"{name}: figure '{fid}' has no spec in figures.ts"
        )


@pytest.mark.parametrize(("name", "text"), chapters().items())
def test_source_markers_resolve(name: str, text: str) -> None:
    for file, symbol in re.findall(r"\{\{source:([\w/.]+)(?:#(\w+))?\}\}", text):
        path = SRC / file
        assert path.is_file(), f"{name}: {{{{source:{file}}}}} points to a missing file"
        if symbol:
            code = path.read_text(encoding="utf-8")
            assert re.search(rf"^(class|def) {symbol}\b", code, flags=re.M), f"{name}: {symbol} not found in {file}"


def test_every_chapter_is_in_the_site_map_once() -> None:
    sitemap = (WEB / "lib" / "sitemap.ts").read_text(encoding="utf-8")
    listed = re.findall(r'chapter\("([\w-]+)"', sitemap)
    files = [re.sub(r"^\d+-", "", p.stem) for p in sorted(GUIDE.glob("*.md"))]
    assert sorted(listed) == sorted(set(listed)), f"web/src/lib/sitemap.ts lists a chapter twice: {listed}"
    assert set(listed) == set(files), (
        f"chapters and sitemap.ts differ: missing from the menu {sorted(set(files) - set(listed))}, "
        f"no file for {sorted(set(listed) - set(files))}"
    )


def test_report_sources_are_listed_in_the_glossary() -> None:
    """The report cites ``reporting/references.py``; the site lists the same sources at the end of the glossary."""
    from stay_demand_forecasting.reporting.references import REFERENCES

    glossary = (GUIDE / "13-glossary.md").read_text(encoding="utf-8")
    missing = [r.key for r in REFERENCES if r.url not in glossary]
    assert not missing, f"sources missing from docs/guide/13-glossary.md: {missing}"
