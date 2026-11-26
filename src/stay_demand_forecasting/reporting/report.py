"""Builds the technical report: a standalone RTL HTML file (fonts and charts inlined) and a PDF.

Persian prose and English technical terms are kept apart with ``dir``/``<bdi>`` so mixed text and
tables never scramble; every number comes from :class:`ResultBundle`. Numbers inside Persian prose use
Persian digits (``fa``/``big_fa`` filters); tables, KPI tiles and charts keep Latin digits for alignment.
Formulas are written in the template as LaTeX between ``\\( … \\)`` (inline) or ``\\[ … \\]`` (display) and
turned into MathML (:func:`render_math`), which the browser and the PDF draw natively: real hats, sums with
their limits, fractions, and a left-to-right formula that never wraps or reorders inside Persian text.
Every date the reader sees is Jalali: ``date_fa`` in prose, :func:`jalali_dates` for machine-written lines.
"""

from __future__ import annotations

import base64
import html as html_lib
import json
import logging
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import polars as pl
from jinja2 import Environment, FileSystemLoader, select_autoescape
from latex2mathml.converter import convert as latex_to_mathml

from ..calendar import JALALI_MONTHS_EN, JALALI_MONTHS_FA, iran_weekday, to_jalali
from ..config import PROJECT_ROOT, Settings
from ..geo import AdminBoundaries, simplify
from . import charts
from .references import CitationIndex
from .results import FINAL, MODEL_LABELS, WEEKDAYS_FA, ResultBundle, jalali_label

log = logging.getLogger(__name__)
DAYTYPE_FA = {
    "holiday": "تعطیل رسمی",
    "holiday_eve": "روز قبل از تعطیل رسمی",
    "thursday": "پنجشنبه (قبل از جمعه)",
    "friday": "جمعه",
    "workday": "روز کاری عادی",
}
TEMPLATES = Path(__file__).parent / "templates"
FONT_CANDIDATES = (
    PROJECT_ROOT / "src" / "stay_demand_forecasting" / "reporting" / "assets" / "Vazirmatn-Variable.woff2",
)
BROWSERS = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
)
# Azar nights compared with last year's pace: the long weekend up to the 3 Azar holiday, the next ten nights, the rest
PACE_GROUPS = ((1, 4), (5, 14), (15, 30))
GEO_CREDIT = "Boundaries: geoBoundaries IRN ADM1 (simplified), © OpenStreetMap contributors, ODbL 1.0"


def pct(x: float | None, digits: int = 1) -> str:
    return "—" if x is None else f"{x * 100:.{digits}f}%"


def signed_pct(x: float | None, digits: int = 0) -> str:
    return "—" if x is None else f"{x * 100:+.{digits}f}%"


def big(x: float | None) -> str:
    if x is None:
        return "—"
    if abs(x) >= 1e6:
        return f"{x / 1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"{x / 1e3:.1f}k"
    return f"{x:.0f}"


_FA = str.maketrans("0123456789.,%-", "۰۱۲۳۴۵۶۷۸۹٫٬٪−")


def fa(x: object) -> str:
    """Persian digits for prose: ``9.8%`` → ``۹٫۸٪``, ``2,507,331`` → ``۲٬۵۰۷٬۳۳۱``."""
    return str(x).translate(_FA)


def big_fa(x: float | None) -> str:
    """Large number in Persian words for prose: 8_280_000 → ``۸٫۲۸ میلیون``."""
    if x is None:
        return "—"
    if abs(x) >= 1e6:
        return fa(f"{x / 1e6:.2f}") + " میلیون"
    if abs(x) >= 1e3:
        return fa(f"{x / 1e3:.0f}") + " هزار"
    return fa(f"{x:.0f}")


def month_fa(label: str) -> str:
    """``Azar 1403`` → ``آذر ۱۴۰۳``."""
    name, year = label.split()
    return f"{JALALI_MONTHS_FA[JALALI_MONTHS_EN.index(name)]} {fa(year)}"


def date_fa(d: date | str, weekday: bool = False) -> str:
    """A date for Persian prose: 2025-11-21 → ``۳۰ آبان ۱۴۰۴`` (``جمعه ۳۰ آبان ۱۴۰۴`` with the weekday)."""
    d = date.fromisoformat(d) if isinstance(d, str) else d
    y, m, day = to_jalali(d)
    out = f"{fa(day)} {JALALI_MONTHS_FA[m - 1]} {fa(y)}"
    return f"{WEEKDAYS_FA[iran_weekday(d)]} {out}" if weekday else out


_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def jalali_dates(text: str) -> str:
    """ISO dates inside a machine-written line (``validation.md``) → Jalali: ``2025-11-21`` → ``1404/08/30``."""
    return _ISO_DATE.sub(lambda m: jalali_label(date(int(m[1]), int(m[2]), int(m[3]))), text)


def heat(ratio: float) -> str:
    """Cell tint for a ratio to the mean: pomegranate above 1, lapis below, stronger the further from 1."""
    if ratio >= 1:
        return f"background:rgba(214,58,82,{min((ratio - 1) / 1.2, 1) * 0.5:.2f})"
    return f"background:rgba(85,99,214,{min((1 - ratio) / 0.4, 1) * 0.32:.2f})"


_MATH = re.compile(r"\\\[(.+?)\\\]|\\\((.+?)\\\)", re.S)
# o' comes out as a superscript prime, which raises the (already raised) ′ glyph a second time
_PRIME = re.compile(r"<msup>(<mi>[^<]*</mi>)<mi>&#x02032;</mi></msup>")
_PAREN = re.compile(r'(\(?)(<math [^>]*display="inline">.*?</math>)(\)?)')


def render_math(page: str) -> str:
    """LaTeX between ``\\[ … \\]`` (display) and ``\\( … \\)`` (inline) → MathML; the rest of the page is untouched."""

    def convert(m: re.Match) -> str:
        display, inline = m.groups()
        tex = html_lib.unescape(display if display is not None else inline).strip()
        mathml = latex_to_mathml(tex, display="block" if display is not None else "inline")
        return _PRIME.sub(r"\1<mo>&#x02032;</mo>", mathml)

    # a parenthesis right around an inline formula stays on its line
    return _PAREN.sub(r'<span class="nw">\1\2\3</span>', _MATH.sub(convert, page))


class HtmlReportBuilder:
    def __init__(self, paths, settings: Settings) -> None:
        self._b = ResultBundle(paths, settings)
        self._settings = settings
        env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
        env.filters.update(
            pct=pct, signed_pct=signed_pct, big=big, fa=fa, big_fa=big_fa, month_fa=month_fa, date_fa=date_fa, heat=heat
        )
        self._env = env

    def build(self, out_html: Path) -> Path:
        citations = CitationIndex()
        html = self._env.get_template("report.html.j2").render(
            **self._context(), cite=citations.cite, references=citations
        )
        if citations.uncited():
            log.warning("references never cited in the report: %s", ", ".join(citations.uncited()))
        out_html.write_text(render_math(html), encoding="utf-8", newline="\n")
        log.info("report: %s", out_html)
        pdf = self._to_pdf(out_html)
        if pdf:
            log.info("report: %s", pdf)
        return out_html

    # ------------------------------------------------------------------ context
    def _context(self) -> dict:
        b = self._b
        lb = b.leaderboard
        curve_models = [FINAL, "multiplicative_pickup", "additive_pickup", "yoy_seasonal"]
        validation = (b.paths.root / "validation.md").read_text(encoding="utf-8")
        tri = b.triangulation
        classical = tri.filter(~pl.col("model").str.starts_with("lightgbm") & (pl.col("model") != "observed_only"))
        return {
            "triangulation": tri.to_dicts(),
            # range of the classical methods at the real cutoff (our own model is reported separately)
            "classic_min": float(classical["total"].min()),
            "classic_max": float(classical["total"].max()),
            "generated": date_fa(date.today()),
            "cutoff": self._settings.forecast.cutoff,
            "target": b.target,
            "war_windows": self._settings.backtest.exclude_windows,
            "weekdays_fa": WEEKDAYS_FA,
            "weekday_table": self._weekday_table(),
            "pace_groups": self._pace_groups(),
            "pace_total": float(b.pace_by_h["obs_1404"].sum() / b.pace_by_h["obs_1403"].sum() - 1),
            "k": b.kpis,
            "font_face": self._font_face(),
            "leaderboard": lb.to_dicts(),
            "folds": b.fold_table.filter(pl.col("model").is_in([FINAL, "multiplicative_pickup", "yoy_seasonal"]))
            .pivot(on="model", index=["fold", "fold_start", "holdout"], values="wape")
            .sort("fold_start")
            .to_dicts(),
            # WAPE per horizon bucket, with the best model's value of each bucket (bold in the table)
            "horizon": [
                {**r, "best": min(r[m] for m in curve_models if r[m] is not None)}
                for r in b.horizon_table.filter(pl.col("model").is_in(curve_models))
                .pivot(on="model", index="h_bucket", values="wape")
                .sort("h_bucket")
                .to_dicts()
            ],
            "tiers": b.tier_table.filter(pl.col("model") == FINAL).to_dicts(),
            "sizes": b.size_table.filter(pl.col("model") == FINAL).to_dicts(),
            "province_errors": b.province_table.filter(pl.col("model") == FINAL).to_dicts(),
            "daytypes": b.daytype_table.filter(pl.col("model") == FINAL).to_dicts(),
            "daytype_fa": DAYTYPE_FA,
            "error_cities": b.city_errors.head(10).to_dicts(),
            "shap_by_h": self._shap_table(),
            "sparsity": b.eda("sparsity_summary").row(0, named=True),
            # business view of the hold-out folds (sdf evaluate, E12); empty lists if the step has not run
            "business": b.business["summary"].to_dicts(),
            "business_growth": (
                b.business["growth"].filter(pl.col("model") == FINAL).sort("fold_start").to_dicts()
                if b.business["growth"].height
                else []
            ),
            "quality": {r["id"]: r for r in b.eda("quality_summary").iter_rows(named=True)},
            "geo_total": b.eda("geo_cities").height,
            # cities whose point lies outside their code's province, nearest to the border first
            "geo_flagged": b.eda("geo_cities")
            .filter(pl.col("geo_status") != "ok")
            .with_columns(pl.col("border_km").abs())
            .sort("border_km")
            .to_dicts(),
            "geo_flagged_share": float(b.eda("geo_cities").filter(pl.col("geo_status") != "ok")["volume_share"].sum()),
            "coverage": b.coverage.to_dicts(),
            "aggregation": b.aggregation.to_dicts(),
            "provinces": b.province_forecast.to_dicts(),
            "top_cities": b.city_forecast.head(15).to_dicts(),
            "importance": b.importance_summary.head(12).to_dicts(),
            "validation_rows": [[jalali_dates(c) for c in r.split("|")[1:4]] for r in validation.splitlines()[2:]],
            "labels": MODEL_LABELS,
            "calibration": json.loads((b.paths.backtest / "calibration.json").read_text(encoding="utf-8")),
            "stats": json.loads((b.paths.backtest / "snapshot_stats.json").read_text(encoding="utf-8")),
            # timing of the cube vs direct Polars queries (scripts/cube_benchmark.py); optional
            "bench": json.loads(bench.read_text(encoding="utf-8"))
            if (bench := b.paths.root / "cube_benchmark.json").exists()
            else None,
            "charts": {
                "history": charts.daily_history_chart(b.eda("daily"), b.daily_forecast, self._settings.forecast.cutoff),
                "monthly": charts.monthly_chart(b.eda("monthly")),
                "lead": charts.lead_chart(b.eda("lead_profile")),
                "completion": charts.completion_heatmap(b.eda("completion")),
                "concentration": charts.concentration_chart(b.eda("concentration")),
                "activity": charts.log_activity_chart(b.eda("log_activity")),
                "zeros": charts.zero_share_chart(b.eda("sparsity_cities")),
                "pace_by_day": charts.pace_by_day_chart(
                    b.pace_by_h.join(b.daily_forecast.select("h", "dow"), on="h"), self._pace_groups()
                ),
                "map": self._forecast_map(),
                "leaderboard": charts.leaderboard_chart(lb),
                "folds": charts.fold_chart(
                    b.fold_table, [FINAL, "multiplicative_pickup", "yoy_seasonal"], MODEL_LABELS
                ),
                "horizon": charts.horizon_chart(b.horizon_curve, curve_models, MODEL_LABELS),
                "importance": charts.importance_chart(b.importance_summary),
                "forecast": charts.forecast_chart(b.daily_forecast),
                "aggregation": charts.aggregation_chart(b.aggregation),
                "holdout_azar": charts.holdout_daily_chart(b.predictions, "Azar 1403", FINAL),
            },
        }

    def _weekday_table(self) -> list[dict]:
        """Check-in weekday ÷ weekly mean per province (Saturday first): the country, then by the Thursday peak."""
        names = dict(self._b.eda("geo_cities").select("province_en", "province_fa").unique().iter_rows())
        rows = [
            {
                "name": "کل کشور" if prov == "All" else names.get(prov, prov),
                "country": prov == "All",
                "ratios": grp.sort("dow")["ratio"].to_list(),
            }
            for (prov,), grp in self._b.eda("weekday").group_by("province")
        ]
        return sorted(rows, key=lambda r: (not r["country"], -r["ratios"][5]))

    def _pace_groups(self) -> list[dict]:
        """Searches logged by the cutoff this year ÷ last year (same horizon), for each group of Azar nights."""
        p = self._b.pace_by_h
        out = []
        for first, last in PACE_GROUPS:
            g = p.filter(pl.col("h").is_between(first, last))
            out.append({"first": first, "last": last, "ratio": float(g["obs_1404"].sum() / g["obs_1403"].sum() - 1)})
        return out

    def _forecast_map(self) -> str:
        provinces = AdminBoundaries(
            PROJECT_ROOT / "assets" / "geo" / "geoBoundaries-IRN-ADM1_simplified.geojson", merge_by_name=True
        )
        rings = [r for a in provinces.areas for r in (simplify(ring, 0.02) for ring in a.rings) if len(r) >= 4]
        cities = self._b.city_forecast.select("name_en", "lat", "long", "forecast", "yoy")
        return charts.forecast_map(cities, rings, GEO_CREDIT)

    def _shap_table(self, n: int = 12) -> list[dict]:
        """Top features by SHAP share, with their share inside each horizon bucket."""
        imp = self._b.shap_importance
        wide = imp.pivot(on="h_bucket", index="feature", values="share")
        return wide.sort("all", descending=True).head(n).to_dicts()

    @staticmethod
    def _font_face() -> str:
        for path in FONT_CANDIDATES:
            if path.exists():
                data = base64.b64encode(path.read_bytes()).decode()
                return (
                    "@font-face{font-family:'Vazirmatn';src:url(data:font/woff2;base64,"
                    f"{data}) format('woff2');font-weight:100 900;font-display:swap;}}"
                )
        return ""

    @staticmethod
    def _to_pdf(html: Path) -> Path | None:
        browser = next((p for p in BROWSERS if p.exists()), None) or (
            Path(found) if (found := shutil.which("msedge") or shutil.which("chrome")) else None
        )
        if browser is None:
            log.warning("no Chromium browser found; skipping PDF export")
            return None
        pdf = html.with_suffix(".pdf")
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--virtual-time-budget=5000",
            f"--print-to-pdf={pdf}",
            html.resolve().as_uri(),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=180)
        except (subprocess.SubprocessError, OSError) as exc:
            log.warning("PDF export failed: %s", exc)
            return None
        return pdf
