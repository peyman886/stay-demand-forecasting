"""Builds the technical report: a standalone RTL HTML file (fonts and charts inlined) and a PDF.

Persian prose and English technical terms are kept apart with ``dir``/``<bdi>`` so mixed text and
tables never scramble; every number comes from :class:`ResultBundle`. Numbers inside Persian prose use
Persian digits (``fa``/``big_fa`` filters); tables, KPI tiles and charts keep Latin digits for alignment.
"""

from __future__ import annotations

import base64
import json
import logging
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import polars as pl
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..calendar import JALALI_MONTHS_EN, JALALI_MONTHS_FA
from ..config import PROJECT_ROOT, Settings
from . import charts
from .references import CitationIndex
from .results import FINAL, MODEL_LABELS, ResultBundle, jalali_label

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


class HtmlReportBuilder:
    def __init__(self, paths, settings: Settings) -> None:
        self._b = ResultBundle(paths, settings)
        self._settings = settings
        env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
        env.filters.update(pct=pct, signed_pct=signed_pct, big=big, fa=fa, big_fa=big_fa, month_fa=month_fa)
        self._env = env

    def build(self, out_html: Path) -> Path:
        citations = CitationIndex()
        html = self._env.get_template("report.html.j2").render(
            **self._context(), cite=citations.cite, references=citations
        )
        if citations.uncited():
            log.warning("references never cited in the report: %s", ", ".join(citations.uncited()))
        out_html.write_text(html, encoding="utf-8")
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
            "generated": datetime.now().strftime("%Y-%m-%d"),
            "cutoff": str(self._settings.forecast.cutoff),
            "cutoff_jalali": jalali_label(self._settings.forecast.cutoff),
            "target": b.target,
            "k": b.kpis,
            "font_face": self._font_face(),
            "leaderboard": lb.to_dicts(),
            "folds": b.fold_table.filter(pl.col("model").is_in([FINAL, "multiplicative_pickup", "yoy_seasonal"]))
            .pivot(on="model", index=["fold", "fold_start", "holdout"], values="wape")
            .sort("fold_start")
            .to_dicts(),
            "horizon": b.horizon_table.filter(pl.col("model").is_in(curve_models))
            .pivot(on="model", index="h_bucket", values="wape")
            .sort("h_bucket")
            .to_dicts(),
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
            "validation_rows": [r.split("|")[1:4] for r in validation.splitlines()[2:]],
            "labels": MODEL_LABELS,
            "calibration": json.loads((b.paths.backtest / "calibration.json").read_text(encoding="utf-8")),
            "stats": json.loads((b.paths.backtest / "snapshot_stats.json").read_text(encoding="utf-8")),
            # timing of the cube vs direct Polars queries (scripts/cube_benchmark.py); optional
            "bench": json.loads(bench.read_text(encoding="utf-8"))
            if (bench := b.paths.root / "cube_benchmark.json").exists()
            else None,
            "charts": {
                "pace": charts.pace_chart(b.eda("pace")),
                "monthly": charts.monthly_chart(b.eda("monthly")),
                "lead": charts.lead_chart(b.eda("lead_profile")),
                "completion": charts.completion_heatmap(b.eda("completion")),
                "weekday": charts.weekday_chart(b.eda("weekday")),
                "concentration": charts.concentration_chart(b.eda("concentration")),
                "activity": charts.log_activity_chart(b.eda("log_activity")),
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
