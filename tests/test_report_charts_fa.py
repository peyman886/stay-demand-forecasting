"""The report's charts: Persian number formatting, axes, and charts drawn as valid SVG with Persian labels."""

import re
from datetime import date, timedelta
from xml.dom import minidom

import numpy as np
import polars as pl

from stay_demand_forecasting.reporting import charts_fa
from stay_demand_forecasting.reporting.report import in_tier, size_figures
from stay_demand_forecasting.reporting.svg import Linear, Plot, chart, compact, fa, nice_ticks, pct


def _plot_svg(fragment: str) -> str:
    svg = re.search(r'<svg class="plot".*?</svg>', fragment, re.S)[0]
    minidom.parseString(svg)  # well-formed XML
    return svg


def test_persian_numbers_and_round_ticks() -> None:
    assert fa("12.5") == "۱۲٫۵"
    assert pct(0.098, 1) == "۹٫۸٪"
    assert compact(1_500_000) == "۱٫۵ میلیون" and compact(250_000) == "۲۵۰ هزار"
    assert nice_ticks(0, 0.11, 5) == [0, 0.025, 0.05, 0.075, 0.1, 0.125]  # the last tick covers the maximum


def test_a_chart_is_valid_svg_with_persian_labels_only() -> None:
    share = np.exp(-np.arange(60) / 9)
    share /= share.sum()
    lead = pl.DataFrame({"lead": np.arange(60), "share_last_365": share, "cum_last_365": np.cumsum(share)})
    svg = _plot_svg(charts_fa.lead_profile(lead, 570))
    assert "nan" not in svg and "inf" not in svg
    labels = re.findall(r">([^<]+)</text>", svg)
    assert labels and not any(re.search(r"[0-9]", s) for s in labels)  # every number on the chart in Persian digits
    assert "در ۷ روز آخر" in labels and "در ۳۰ روز آخر" in labels  # the three lead-time annotations


def test_month_axis_names_months_and_writes_each_year_once() -> None:
    p = Plot(800, 300)
    days = [date(2024, 2, 1) + timedelta(days=i) for i in range(150)]  # 12 Bahman 1402 … Tir 1403
    p.month_axis(days, Linear(days[0].toordinal(), days[-1].toordinal(), p.x0, p.x1))
    svg = p.svg("test")
    assert svg.count(">۱۴۰۲<") == 1 and svg.count(">۱۴۰۳<") == 1
    assert ">فروردین<" in svg and ">خرداد<" in svg


def test_a_figure_takes_the_share_of_the_column_its_chart_was_drawn_for() -> None:
    p = Plot(600, 200)
    fragment = in_tier(chart(p, "عنوان"), 760)
    page = size_figures(f"<figure>{fragment}<figcaption>زیرنویس</figcaption></figure>")
    assert page.startswith('<figure style="--frac:78.95%">')  # 600 of 760 px: the caption is as wide as the chart
    assert size_figures("<figure><svg></svg></figure>") == "<figure><svg></svg></figure>"  # other figures untouched
