"""Formulas and dates in the technical report: LaTeX becomes MathML without touching the rest of the page, and
every date the reader sees is Jalali."""

from datetime import date

from stay_demand_forecasting.reporting.report import date_fa, jalali_dates, render_math


def test_display_and_inline_formulas_become_mathml() -> None:
    page = r"<p>متن \(\hat{y} \ge O\) متن</p><div class='eq'>\[ O = \sum_{L \ge h} s(c,t,L) \]</div>"
    out = render_math(page)
    assert "\\(" not in out and "\\[" not in out
    assert out.count('display="inline"') == 1 and out.count('display="block"') == 1
    assert '<mover accent="true">' in out  # a real hat, not a combining character
    assert "<munder>" in out  # the sum's limit sits under it in a display formula


def test_primes_parentheses_and_the_rest_of_the_page() -> None:
    out = render_math(r"شب ورود (\(t = o' + h\)) و (O) بدون فرمول")
    assert "<msup>" not in out and "<mo>&#x02032;</mo>" in out  # o′ with the prime beside it, not raised twice
    assert out.startswith('شب ورود <span class="nw">(<math')  # the parentheses stay on the formula's line
    assert out.endswith(")</span> و (O) بدون فرمول")
    assert render_math("<p>(O) and [k] stay as they are</p>") == "<p>(O) and [k] stay as they are</p>"


def test_report_dates_are_jalali() -> None:
    assert date_fa(date(2025, 11, 21)) == "۳۰ آبان ۱۴۰۴"  # the cutoff
    assert date_fa("2025-01-11", weekday=True) == "شنبه ۲۲ دی ۱۴۰۳"
    line = "max log_date = 2025-11-21 · 2025-11-22 … 2025-12-21 · 3,298,564 rows"
    assert jalali_dates(line) == "max log_date = 1404/08/30 · 1404/09/01 … 1404/09/30 · 3,298,564 rows"
