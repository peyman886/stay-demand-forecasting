"""The second technical report, written from scratch: ``outputs/report_v2.html`` (and a PDF next to it).

Same numbers as the first report and the site (everything comes from :class:`ResultBundle`), new writing and design:
five colour-coded parts, charts drawn as inline SVG (:mod:`.svg`) so the light and dark themes and print restyle them,
and sources cited through :class:`~.references.CitationIndex`. The first report (``report.py``) is left as it is.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

import polars as pl
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..calendar import JALALI_MONTHS_EN, JALALI_MONTHS_FA, to_jalali
from ..config import Settings
from . import svg
from .references import CitationIndex
from .report import TEMPLATES, HtmlReportBuilder, big, big_fa, fa, month_fa, pct, signed_pct
from .results import FINAL, ResultBundle

log = logging.getLogger(__name__)

MODEL_FA = {
    "lightgbm_calibrated": "مدل نهایی",
    "lightgbm": "LightGBM بدون کالیبراسیون",
    "multiplicative_pickup": "pickup ضربی",
    "yoy_seasonal": "پارسال × رشد",
    "additive_pickup": "pickup جمعی",
    "seasonal_naive": "naive فصلی",
    "observed_only": "فقط ثبت‌شده (O)",
}
# one colour per model everywhere in the report (validated categorical slots, see svg.py)
MODEL_CLS = {
    "lightgbm_calibrated": "s1",
    "lightgbm": "s1 soft",
    "multiplicative_pickup": "s2",
    "yoy_seasonal": "s3",
    "additive_pickup": "s4",
    "seasonal_naive": "s5",
    "observed_only": "base",
}
WEEKDAY_FA = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")
THURSDAY = 5


def pct_fa(x: float, digits: int = 1) -> str:
    return fa(pct(x, digits))


def growth_note(g: float) -> str:
    """``+0.23`` → ``رشد ۲۳٪``: words instead of a sign, which right-to-left text would move to the wrong side."""
    return f"{'رشد' if g >= 0 else 'افت'} {fa(pct(abs(g), 0))}"


def month_label(en: str) -> str:
    """``Azar 1403`` → ``آذر ۱۴۰۳``; also accepts ``Azar`` alone."""
    parts = en.split()
    name = JALALI_MONTHS_FA[JALALI_MONTHS_EN.index(parts[0])]
    return f"{name} {fa(parts[1])}" if len(parts) > 1 else name


class HtmlReportV2Builder:
    def __init__(self, paths, settings: Settings) -> None:
        self._b = ResultBundle(paths, settings)
        self._settings = settings
        env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
        env.filters.update(
            pct=pct, signed_pct=signed_pct, big=big, big_fa=big_fa, fa=fa, month_fa=month_fa, pct_fa=pct_fa
        )
        self._env = env

    def build(self, out_html: Path) -> Path:
        citations = CitationIndex()
        html = self._env.get_template("report_v2.html.j2").render(
            **self._context(), cite=citations.cite, references=citations
        )
        if citations.uncited():
            log.warning("report v2: references never cited: %s", ", ".join(citations.uncited()))
        out_html.write_text(html, encoding="utf-8", newline="\n")
        log.info("report v2: %s", out_html)
        pdf = HtmlReportBuilder._to_pdf(out_html)
        if pdf:
            log.info("report v2: %s", pdf)
        return out_html

    # ------------------------------------------------------------------ context
    def _context(self) -> dict:
        b = self._b
        tri = b.triangulation
        classical = tri.filter(~pl.col("model").str.starts_with("lightgbm") & (pl.col("model") != "observed_only"))
        folds = b.fold_table.filter(pl.col("model") == FINAL).sort("fold_start")
        validation = (b.paths.root / "validation.md").read_text(encoding="utf-8")
        geo = b.eda("geo_cities")
        flagged = geo.filter(pl.col("geo_status") != "ok")
        bench_path = b.paths.root / "cube_benchmark.json"
        start_j = to_jalali(b.target.start)
        return {
            "generated": fa(datetime.now().strftime("%Y-%m-%d")),
            "cutoff": str(self._settings.forecast.cutoff),
            "target_start": str(b.target.start),
            "target_end": str(b.target.end),
            "target_fa": f"{JALALI_MONTHS_FA[start_j[1] - 1]} {fa(start_j[0])}",
            "k": b.kpis,
            "calibration": json.loads((b.paths.backtest / "calibration.json").read_text(encoding="utf-8")),
            "stats": json.loads((b.paths.backtest / "snapshot_stats.json").read_text(encoding="utf-8")),
            "bench": json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else None,
            "classic_min": float(classical["total"].min()),
            "classic_max": float(classical["total"].max()),
            "leaderboard": [
                {**r, "label": MODEL_FA[r["model"]], "cls": MODEL_CLS[r["model"]]} for r in b.leaderboard.to_dicts()
            ],
            "folds": [{**r, "label": month_label(r["fold"])} for r in folds.to_dicts()],
            "n_tuning": int((~folds["holdout"]).sum()),
            "n_holdout": int(folds["holdout"].sum()),
            "business": [{**r, "label": MODEL_FA[r["model"]]} for r in b.business["summary"].to_dicts()],
            "growth": [
                {**r, "label": month_label(r["fold"])}
                for r in b.business["growth"].filter(pl.col("model") == FINAL).sort("fold_start").to_dicts()
            ]
            if b.business["growth"].height
            else [],
            "coverage": [{**r, "label": month_label(r["fold"])} for r in b.coverage.to_dicts()],
            "horizon": b.horizon_table.filter(pl.col("model") == FINAL).sort("h_bucket").to_dicts(),
            "sizes": b.size_table.filter(pl.col("model") == FINAL).sort("size_order").to_dicts(),
            "provinces_err": b.province_table.filter(pl.col("model") == FINAL).to_dicts(),
            "daytypes": b.daytype_table.filter(pl.col("model") == FINAL).sort("order").to_dicts(),
            "provinces": b.province_forecast.to_dicts(),
            "top_cities": b.city_forecast.head(12).to_dicts(),
            "aggregation": b.aggregation.to_dicts(),
            "triangulation": [{**r, "label": MODEL_FA[r["model"]]} for r in tri.to_dicts()],
            "validation_rows": [[c.strip() for c in r.split("|")[1:4]] for r in validation.splitlines()[2:]],
            "quality": {r["id"]: r for r in b.eda("quality_summary").iter_rows(named=True)},
            "sparsity": b.eda("sparsity_summary").row(0, named=True),
            "geo_total": geo.height,
            "geo_flagged": flagged.height,
            "geo_flagged_share": float(flagged["volume_share"].sum()),
            "concentration": self._concentration_points(),
            "facts": self._facts(),
            "font_face": HtmlReportBuilder._font_face(),
            "charts": self._charts(),
        }

    def _facts(self) -> dict[str, float | str]:
        """Numbers quoted in the prose: share known 1 and 30 days ahead, searches within a week, Thursday lift."""
        comp = self._b.eda("completion").group_by("h").agg(pl.col("share_observed").median())
        at = dict(comp.iter_rows())
        lead = self._b.eda("lead_profile")
        week = self._b.eda("weekday").filter((pl.col("province") == "All") & (pl.col("dow") == THURSDAY))
        return {
            "h1": float(at[1]),
            "h30": float(at[30]),
            "lead7": float(lead.filter(pl.col("lead") == 6)["cum_last_365"][0]),
            "thu": f"{week['ratio'][0]:.1f}",
        }

    def _concentration_points(self) -> dict[str, float]:
        c = self._b.eda("concentration").sort("rank")
        return {f"top{n}": float(c.filter(pl.col("rank") == n)["cum_share"][0]) for n in (10, 50, 100)}

    # ------------------------------------------------------------------ charts
    def _charts(self) -> dict:
        return {
            "hero": self._hero(),
            "completion": self._completion(),
            "lead": self._lead(),
            "season": self._season(),
            "weekday": self._weekday(),
            "concentration": self._concentration(),
            "timeline": self._timeline(),
            "leaderboard": self._leaderboard(),
            "folds": self._folds(),
            "horizon": self._horizon(),
            "shap": self._shap(),
            "provinces": self._provinces(),
            "triangulation": self._triangulation(),
        }

    def _hero(self):
        d = self._b.daily_forecast.sort("checkin")
        days = [int(j.split("/")[2]) for j in d["jalali"]]
        obs = d["obs"].to_list()
        y_hat = d["y_hat"].to_list()
        dows = d["dow"].to_list()
        tips = [
            f"{fa(day)} آذر، {WEEKDAY_FA[w]}: پیش‌بینی {big_fa(yh)}، ثبت‌شده تا ۳۰ آبان {big_fa(o)}، "
            f"همان روز هفته‌ی پارسال {big_fa(ly)}"
            for day, w, yh, o, ly in zip(days, dows, y_hat, obs, d["y_last_year"], strict=True)
        ]
        return svg.stacked_columns(
            [fa(x) for x in days],
            [WEEKDAY_FA[w][0] for w in dows],
            [
                svg.Series("ثبت‌شده تا ۳۰ آبان", obs, "base"),
                svg.Series("پیش‌بینی مدل", [a - b for a, b in zip(y_hat, obs, strict=True)], "s1"),
            ],
            lambda v: big_fa(v) if v else fa(0),
            band=(d["band_lo"].to_list(), d["band_hi"].to_list()),
            reference=svg.Series("پارسال", d["y_last_year"].to_list(), "ink"),
            strong={i for i, w in enumerate(dows) if w == THURSDAY},
            marked={i for i, h in enumerate(d["is_holiday"]) if h},
            tips=tips,
            height=340,
            label="تقاضای ملی هر شب آذر ۱۴۰۴: بخش ثبت‌شده و بخش پیش‌بینی‌شده",
            legend=[
                ("ثبت‌شده تا ۳۰ آبان (O)", "base", "box"),
                ("پیش‌بینی بخش باقی‌مانده (R̂)", "s1", "box"),
                ("بازه‌ی ۸۰٪", "whisker-key", "line"),
                ("همان روز هفته‌ی پارسال", "ink", "dot"),
            ],
        )

    def _completion(self):
        c = self._b.eda("completion").filter(pl.col("h") <= 30)
        g = c.group_by("h").agg(
            pl.col("share_observed").median().alias("mid"),
            pl.col("share_observed").quantile(0.1).alias("lo"),
            pl.col("share_observed").quantile(0.9).alias("hi"),
        )
        g = g.sort("h")
        azar = c.filter(pl.col("month") == "Azar 1403").sort("h")
        return svg.lines(
            g["h"].to_list(),
            [
                svg.Series("میانه‌ی همه‌ی ماه‌ها", g["mid"].to_list(), "s1"),
                svg.Series("آذر ۱۴۰۳", azar["share_observed"].to_list(), "s2", dashed=True),
            ],
            lambda v: pct_fa(v, 0),
            x_ticks=[(h, fa(h)) for h in (1, 5, 10, 15, 20, 25, 30)],
            band=(g["lo"].to_list(), g["hi"].to_list(), "band"),
            vmax=1.0,
            label="سهم تقاضای هر شب که h روز قبل از آن ثبت شده است",
            legend=[("میانه‌ی ماه‌ها", "s1", "line"), ("آذر ۱۴۰۳", "s2", "line"), ("دهک ۱۰ تا ۹۰ ماه‌ها", "band", "box")],
        )

    def _lead(self):
        p = self._b.eda("lead_profile").sort("lead")
        return svg.lines(
            p["lead"].to_list(),
            [svg.Series("سهم تجمعی جست‌وجوها", p["cum_last_365"].to_list(), "s1")],
            lambda v: pct_fa(v, 0),
            x_ticks=[(x, fa(x)) for x in (0, 7, 14, 21, 30, 45, 59)],
            vmax=1.0,
            height=240,
            label="سهم تجمعی جست‌وجوها بر حسب فاصله تا شب ورود",
        )

    def _season(self):
        d = self._b.eda("daily").filter(pl.col("checkin") <= self._settings.forecast.cutoff).sort("checkin")
        d = d.with_columns(roll=pl.col("y").rolling_mean(7, center=True))
        x = list(range(d.height))
        ticks = []
        for i, j in enumerate(d["jalali"]):
            year, month, day = (int(p) for p in j.split("/"))
            if day == 1 and month in (1, 7):
                ticks.append((i, f"{JALALI_MONTHS_FA[month - 1]} {fa(year)}"))
        return svg.lines(
            x,
            [
                svg.Series("تقاضای هر شب", d["y"].to_list(), "base"),
                svg.Series("میانگین هفت‌روزه", d["roll"].to_list(), "s1"),
            ],
            lambda v: big_fa(v) if v else fa(0),
            x_ticks=ticks,
            height=250,
            label="تقاضای ملی هر شب ورود از آبان ۱۴۰۲ تا آبان ۱۴۰۴",
            legend=[("هر شب", "base", "line"), ("میانگین هفت‌روزه", "s1", "line")],
        )

    def _weekday(self):
        w = self._b.eda("weekday").filter(pl.col("province") == "All").sort("dow")
        return svg.columns(
            list(WEEKDAY_FA),
            [svg.Series("نسبت به میانگین", w["ratio"].to_list(), "s1")],
            lambda v: fa(f"{v:.2f}"),
            colors=["s1 soft" if d != THURSDAY else "s1" for d in w["dow"]],
            vmax=1.6,
            height=220,
            label="تقاضای هر روز هفته نسبت به میانگین هفته",
        )

    def _concentration(self):
        c = self._b.eda("concentration").sort("rank")
        return svg.lines(
            c["rank"].to_list(),
            [svg.Series("سهم تجمعی حجم", c["cum_share"].to_list(), "s1")],
            lambda v: pct_fa(v, 0),
            x_ticks=[(r, fa(r)) for r in (1, 50, 100, 200, 321)],
            vmax=1.0,
            height=220,
            label="سهم تجمعی حجم جست‌وجو بر حسب رتبه‌ی شهر",
        )

    def _timeline(self):
        f = self._b.fold_table.filter(pl.col("model") == FINAL).sort("fold_start")
        roles = [
            "war" if n == "Tir 1404" else ("holdout" if h else "tuning")
            for n, h in zip(f["fold"], f["holdout"], strict=True)
        ]
        return svg.fold_timeline(
            [(month_label(n), r) for n, r in zip(f["fold"], roles, strict=True)], label="دوازده ماه ارزیابی"
        )

    def _leaderboard(self):
        lb = self._b.leaderboard.sort("wape_holdout")
        return svg.hbars(
            [
                svg.Bar(MODEL_FA[r["model"]], r["wape_holdout"], MODEL_CLS[r["model"]], pct_fa(r["wape_holdout"]))
                for r in lb.to_dicts()
            ],
            label_w=200,
            label="WAPE روی سه ماه hold-out",
        )

    def _folds(self):
        ft = self._b.fold_table
        models = [FINAL, "multiplicative_pickup", "yoy_seasonal"]
        order = ft.filter(pl.col("model") == FINAL).sort("fold_start")
        names = order["fold"].to_list()
        series = []
        for m in models:
            w = dict(ft.filter(pl.col("model") == m).select("fold", "wape").iter_rows())
            series.append(svg.Series(MODEL_FA[m], [w.get(n) for n in names], MODEL_CLS[m]))
        shade = [(i - 0.45, i + 0.45, "hold-out") for i, h in enumerate(order["holdout"]) if h]
        shade += [(i - 0.45, i + 0.45, "جنگ") for i, n in enumerate(names) if n == "Tir 1404"]
        return svg.lines(
            list(range(len(names))),
            series,
            lambda v: pct_fa(v, 0),
            x_ticks=[(i, month_label(n.split()[0])) for i, n in enumerate(names)],
            shade=shade,
            markers=True,
            height=290,
            label="WAPE هر ماه آزمون برای مدل نهایی و دو روش ساده",
            legend=[(MODEL_FA[m], MODEL_CLS[m], "line") for m in models],
        )

    def _horizon(self):
        hc = self._b.horizon_curve
        models = [FINAL, "multiplicative_pickup", "additive_pickup"]
        series, hs = [], None
        for m in models:
            d = hc.filter(pl.col("model") == m).sort("h")
            hs = d["h"].to_list()
            series.append(svg.Series(MODEL_FA[m], d["wape"].to_list(), MODEL_CLS[m]))
        return svg.lines(
            hs,
            series,
            lambda v: pct_fa(v, 0),
            x_ticks=[(h, fa(int(h))) for h in (1, 7, 14, 21, 28, 31)],
            height=260,
            label="WAPE بر حسب افق روی hold-out",
            legend=[(MODEL_FA[m], MODEL_CLS[m], "line") for m in models],
        )

    def _shap(self):
        s = self._b.shap_importance.filter(pl.col("h_bucket") == "all").sort("share", descending=True).head(10)
        return svg.hbars(
            [svg.Bar(r["feature"], r["share"], "s1", pct_fa(r["share"])) for r in s.to_dicts()],
            label_w=170,
            row=26,
            label="سهم هر ویژگی از SHAP روی hold-out",
        )

    def _provinces(self):
        p = self._b.province_forecast
        return svg.hbars(
            [
                svg.Bar(r["province_fa"], r["forecast"], "s1", big_fa(r["forecast"]), growth_note(r["yoy"]))
                for r in p.to_dicts()
            ],
            label_w=150,
            label="پیش‌بینی آذر ۱۴۰۴ به تفکیک استان",
        )

    def _triangulation(self):
        t = self._b.triangulation.filter(pl.col("model") != "observed_only").sort("total")
        return svg.hbars(
            [
                svg.Bar(MODEL_FA[r["model"]], r["total"], MODEL_CLS[r["model"]], big_fa(r["total"]))
                for r in t.to_dicts()
            ],
            label_w=200,
            label="کل آذر ۱۴۰۴ به روایت هر روش در همان cutoff",
        )
