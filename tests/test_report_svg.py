"""The hand-built SVG charts of the second report: well-formed markup, right-to-left anchors, one mark per value."""

import xml.etree.ElementTree as ET

from stay_demand_forecasting.reporting import svg

NS = "{http://www.w3.org/2000/svg}"


def parse(markup) -> ET.Element:
    return ET.fromstring(str(markup).replace("<svg ", f'<svg xmlns="{NS[1:-1]}" ', 1))


def test_text_anchor_names_the_edge_at_x_under_rtl() -> None:
    # with direction: rtl, SVG's "start" is the right edge
    assert 'text-anchor="start"' in svg._t(10, 10, "راست", "right")
    assert 'text-anchor="end"' in svg._t(10, 10, "چپ", "left")
    assert 'text-anchor="middle"' in svg._t(10, 10, "وسط", "middle")


def test_every_chart_is_well_formed_and_draws_each_value() -> None:
    fmt = str
    stacked = parse(
        svg.stacked_columns(
            ["۱", "۲", "۳"],
            ["ش", "ی", "د"],
            [svg.Series("O", [5, 6, 7], "base"), svg.Series("R", [3, 2, 1], "s1")],
            fmt,
            band=([7, 7, 7], [9, 9, 9]),
            reference=svg.Series("ly", [6, None, 8], "ink"),
            marked={1},
            tips=["a", "b", "c"],
        )
    )
    assert len([r for r in stacked.iter(f"{NS}rect") if "s1" in r.get("class", "")]) == 3
    assert len([c for c in stacked.iter(f"{NS}circle") if "ink" in c.get("class", "")]) == 2  # None is skipped
    line = parse(svg.lines([1, 2, 3], [svg.Series("a", [0.1, None, 0.3], "s1")], fmt, x_ticks=[(1, "۱")], markers=True))
    assert len(list(line.iter(f"{NS}path"))) == 1 and len(list(line.iter(f"{NS}circle"))) == 2
    bars = parse(svg.hbars([svg.Bar("الف", 2.0, "s1", "۲"), svg.Bar("ب", 1.0, "s2", "۱", "رشد ۱۰٪")]))
    assert len(list(bars.iter(f"{NS}rect"))) == 2
    cols = parse(svg.columns(["x", "y"], [svg.Series("a", [1, 2], "s1"), svg.Series("b", [3, None], "s2")], fmt))
    assert len([r for r in cols.iter(f"{NS}rect")]) == 3
    timeline = parse(svg.fold_timeline([("آذر ۱۴۰۳", "holdout"), ("دی ۱۴۰۳", "tuning")]))
    assert [r.get("class") for r in timeline.iter(f"{NS}rect")] == ["fold holdout", "fold tuning"]
