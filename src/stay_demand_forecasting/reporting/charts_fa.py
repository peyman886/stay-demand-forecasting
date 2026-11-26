"""The report's charts in Persian, drawn as SVG with :mod:`.svg`.

Each chart has its series, annotations, axis titles and legend, with Persian labels and digits and the page's own
font. ``width`` is the final width in CSS pixels, one of the report's width tiers (``report.FA_TIERS``).
"""

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from ..calendar import iran_weekday, to_jalali
from .svg import (
    DIVERGING_MID,
    FS_LABEL,
    FS_NOTE,
    FS_TICK,
    GRID,
    INK,
    INK2,
    LAPIS,
    MAGENTA,
    MUTED,
    POMEGRANATE,
    SAFFRON,
    SEQ,
    SURFACE,
    TURQUOISE,
    WASH,
    WEEK_FA,
    Linear,
    Log,
    Plot,
    chart,
    compact,
    fa,
    gradient,
    legend,
    month_fa,
    month_label_fa,
    nice_ticks,
    num,
    pct,
    ramp,
    signed_pct,
)

# Persian model names, as on the dashboard (web/src/lib/models.ts)
MODEL_FA = {
    "lightgbm_calibrated": "مدل نهایی (کالیبره)",
    "lightgbm": "LightGBM (L1 + Tweedie)",
    "multiplicative_pickup": "pickup ضربی",
    "additive_pickup": "pickup جمعی",
    "yoy_seasonal": "پارسال × رشد",
    "seasonal_naive": "میانگین هم‌روز اخیر",
    "observed_only": "فقط ثبت‌شده (O)",
}
# a model keeps its colour on every chart (dashboard: modelColor)
MODEL_COLOR = {
    "lightgbm_calibrated": TURQUOISE,
    "multiplicative_pickup": POMEGRANATE,
    "additive_pickup": LAPIS,
    "yoy_seasonal": SAFFRON,
    "seasonal_naive": MAGENTA,
}


def pct_axis(ticks):
    """Percent tick labels, with one decimal only if a tick needs it (2.5 % steps)."""
    digits = 0 if all(abs(v * 100 - round(v * 100)) < 1e-9 for v in ticks) else 1
    return lambda v: pct(v, digits)


def _ord(days) -> np.ndarray:
    return np.array([d.toordinal() for d in days], float)


# ---------------------------------------------------------------------------------------------- EDA
def daily_history(daily: pl.DataFrame, forecast: pl.DataFrame, cutoff: date, width: float) -> str:
    h = daily.filter(pl.col("checkin") <= cutoff).sort("checkin")
    h = h.with_columns(mean7=pl.col("y").rolling_mean(7, center=True))
    f = forecast.sort("checkin")
    p = Plot(width, round(width * 0.395), left=92, bottom=84, top=10)
    days = h["checkin"].to_list() + f["checkin"].to_list()
    x = Linear(days[0].toordinal(), days[-1].toordinal(), p.x0, p.x1)
    yt = nice_ticks(0, float(h["y"].max()) * 1.03, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, compact, label="جست‌وجو برای هر شب ورود")
    p.month_axis(days, x)
    xs = x(_ord(h["checkin"]))
    p.path(xs, y(h["y"].to_numpy()), color=LAPIS, width=0.8, opacity=0.45)
    p.path(xs, y(h["mean7"].to_numpy()), color=LAPIS, width=2)
    for r in h.filter(pl.col("is_holiday") == 1).iter_rows(named=True):
        d = r["checkin"]
        p.dot(
            float(x(d.toordinal())),
            float(y(r["y"])),
            r=3.3,
            color=SAFFRON,
            title=f"{fa(to_jalali(d)[2])} {month_fa(d)}: تعطیل رسمی",
        )
    p.path(x(_ord(f["checkin"])), y(f["y_hat"].to_numpy()), color=POMEGRANATE, width=2)
    lg = legend(
        [
            ("thin", LAPIS, "تقاضای نهایی هر شب ورود"),
            ("line", LAPIS, "میانگین ۷ شبه"),
            ("dot", SAFFRON, "تعطیل رسمی"),
            ("line", POMEGRANATE, "پیش‌بینی آذر ۱۴۰۴"),
        ]
    )
    return chart(p, "همه‌ی شب‌های ورود در داده، و پیش‌بینی آذر ۱۴۰۴", lg)


def lead_profile(lead: pl.DataFrame, width: float) -> str:
    p = Plot(width, round(width * 0.45), left=64, bottom=52, top=10)
    n = int(lead["lead"].max()) + 1
    x = Linear(-0.8, n - 0.2, p.x0, p.x1)
    top = float(lead["share_last_365"].max())
    yt = nice_ticks(0, top * 1.02, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, pct_axis(yt), label="سهم جست‌وجوها")
    bw = (p.x1 - p.x0) / (n + 1) * 0.8
    for r in lead.iter_rows(named=True):
        cx = float(x(r["lead"]))
        p.bar(
            cx - bw / 2,
            bw,
            float(y(r["share_last_365"])),
            p.y0,
            color=LAPIS,
            title=f"lead {fa(r['lead'])}: {pct(r['share_last_365'], 1)}",
        )
    xt = list(range(0, n + 1, 10))
    p.x_axis(xt, x, [fa(t) for t in xt], label="lead time = تاریخ ورود − تاریخ جست‌وجو (روز)")
    for k, frac in ((7, 0.96), (14, 0.66), (30, 0.96)):
        cum = float(lead.filter(pl.col("lead") == k - 1)["cum_last_365"][0])
        px = float(x(k - 0.5))
        ty = float(y(top * frac))
        p.line(px, ty - 14, px, p.y0, color=MUTED, width=1)  # a flag: the line stops under its own label
        p.text(px + 6, ty, f"{pct(cum)} از جست‌وجوها", align="left", size=FS_NOTE, color=INK, halo=True)
        p.text(px + 6, ty + 17, f"در {fa(k)} روز آخر", align="left", size=FS_NOTE, color=INK, halo=True)
    return chart(p, "بیشتر جست‌وجوها در هفته‌ی آخر قبل از ورود می‌آیند")


def monthly(monthly_: pl.DataFrame, width: float) -> str:
    m = monthly_.filter(pl.col("days") >= 28)
    p = Plot(width, round(width * 0.38), left=92, bottom=90, top=10)
    k = m.height
    x = Linear(-0.6, k - 0.4, p.x0, p.x1)
    yt = nice_ticks(0, float(m["y_per_day"].max()) * 1.02, 4)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, compact, label="جست‌وجو برای هر روز ورود")
    bw = (p.x1 - p.x0) / (k + 0.2) * 0.72
    labels = [month_label_fa(s) for s in m["jalali_month"]]
    for i, (name, v) in enumerate(zip(m["jalali_month"], m["y_per_day"], strict=True)):
        color = POMEGRANATE if name.startswith("Azar") else LAPIS
        p.bar(float(x(i)) - bw / 2, bw, float(y(v)), p.y0, color=color, title=f"{labels[i]}: {compact(v)}")
    p.month_categories([float(x(i)) for i in range(k)], m["jalali_month"].to_list())
    lg = legend([("bar", POMEGRANATE, "آذر"), ("bar", LAPIS, "ماه‌های دیگر")])
    return chart(p, "فصلی بودن، بر حسب ماه جلالی ورود", lg)


def completion_heatmap(completion: pl.DataFrame, width: float) -> str:
    months = completion["month"].unique(maintain_order=True).to_list()
    hs = sorted(completion["h"].unique().to_list())
    mat = completion.pivot(on="h", index="month", values="share_observed").select([str(h) for h in hs]).to_numpy()
    row = 15.0
    p = Plot(width, len(months) * row + 66, left=96, right=80, top=10, bottom=56)
    cw = (p.x1 - p.x0) / len(hs)
    for i, mname in enumerate(months):
        ty = p.y1 + i * row
        p.text(p.x0 - 8, ty + row / 2 + 4.3, month_label_fa(mname), align="right", size=FS_TICK)
        for j, h in enumerate(hs):
            v = float(mat[i, j])
            p.rect(
                p.x0 + j * cw,
                ty,
                cw - 1,
                row - 1,
                color=ramp(SEQ, v),
                title=f"{month_label_fa(mname)} · h = {fa(h)}: {pct(v)} دیده شده",
            )
    x = Linear(hs[0] - 0.5, hs[-1] + 0.5, p.x0, p.x1)
    ticks = hs[::2]
    p.x_axis(ticks, x, [fa(t) for t in ticks], label="افق h در origin (روز تا ورود)")
    p.define(gradient("seqbar", SEQ))
    bx, by0, by1 = p.x1 + 22, p.y0 - 4, p.y1 + 4
    p.rect(bx, by1, 14, by0 - by1, color="url(#seqbar)", rx=3)
    for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        ty = by0 - t * (by0 - by1)
        p.line(bx + 14, ty, bx + 18, ty, color=MUTED)
        p.text(bx + 22, ty + 4.3, pct(t), align="left", size=FS_TICK)
    return chart(p, "سهم تقاضای نهایی که h روز قبل از ورود دیده شده بود، برای هر ماه ورود")


def concentration(conc: pl.DataFrame, width: float) -> str:
    p = Plot(width, round(width * 0.52), left=54, bottom=50, top=10)
    n = int(conc["rank"].max())
    x = Log(0.8, n * 1.15, p.x0, p.x1)
    y = Linear(0, 1, p.y0, p.y1)
    p.y_axis([0, 0.2, 0.4, 0.6, 0.8, 1.0], y, pct_axis([0, 0.2]))
    xt = [t for t in (1, 10, 100) if t <= n]
    p.x_axis(xt, x, [fa(t) for t in xt], label="رتبه‌ی شهر (مقیاس لگاریتمی)", grid=True)
    p.path(x(conc["rank"].to_numpy()), y(conc["cum_share"].to_numpy()), color=TURQUOISE, width=2.4)
    for k in (10, 50):
        v = float(conc["cum_share"][k - 1])
        px, py = float(x(k)), float(y(v))
        p.dot(px, py, r=4.5, color=TURQUOISE, ring_width=1.6)
        p.text(px + 9, py + 18, f"{fa(k)} شهر اول: {pct(v)}", align="left", color=INK, halo=True)
    return chart(p, "سهم تجمعی جست‌وجوها")


def log_activity(act: pl.DataFrame, width: float) -> str:
    p = Plot(width, round(width * 0.33), left=92, bottom=84, top=10)
    days = act["log_date"].to_list()
    x = Linear(days[0].toordinal(), days[-1].toordinal(), p.x0, p.x1)
    yt = nice_ticks(0, float(act["searches"].max()) * 1.03, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, compact, label="جست‌وجو در روز")
    p.month_axis(days, x)
    p.path(x(_ord(days)), y(act["searches"].to_numpy()), color=LAPIS, width=1.1)
    for r in act.filter(pl.col("anomaly")).iter_rows(named=True):
        d = r["log_date"]
        dj = to_jalali(d)[2]
        p.dot(
            float(x(d.toordinal())),
            float(y(r["searches"])),
            r=4,
            color=POMEGRANATE,
            title=f"{fa(dj)} {month_fa(d)}: {compact(r['searches'])} جست‌وجو",
        )
    lg = legend(
        [
            ("line", LAPIS, "جست‌وجو در هر روز لاگ"),
            ("dot", POMEGRANATE, "روز غیرعادی (بیش از ۱٫۸ یا کمتر از ۰٫۵۵ برابر میانه‌ی متحرک)"),
        ]
    )
    return chart(p, "جست‌وجو در هر روز لاگ: جهش جنگ خرداد ۱۴۰۴ و افت‌های تک‌روزه", lg)


def zero_share(cities: pl.DataFrame, width: float) -> str:
    c = cities.filter(pl.col("mean") > 0).with_columns(lx=pl.col("mean").log10())
    binned = (
        c.with_columns(k=(pl.col("lx") * 2).floor())
        .group_by("k")
        .agg(x=10 ** pl.col("lx").mean(), local=pl.col("p0_local").mean(), nb=pl.col("p0_nb").mean())
        .sort("k")
    )
    p = Plot(width, round(width * 0.42), left=62, bottom=52, top=10)
    x = Log(0.003, 60000, p.x0, p.x1)
    y = Linear(-0.02, 1.02, p.y0, p.y1)
    p.y_axis([0, 0.2, 0.4, 0.6, 0.8, 1.0], y, pct_axis([0, 0.2]), label="سهم شب‌های صفر")
    xt = [0.01, 0.1, 1, 10, 100, 1000, 10000]
    p.x_axis(
        xt, x, [num(t, 2) for t in xt], label="میانگین جست‌وجو برای هر شب ورود (۳۶۵ شب اخیر، مقیاس لگاریتمی)", grid=True
    )
    for r in c.iter_rows(named=True):
        p.dot(
            float(x(r["mean"])),
            float(y(r["zero_share"])),
            r=2.8,
            color=TURQUOISE,
            ring=None,
            opacity=0.55,
            title=f"{r['name_fa']} ({r['province_fa']}): میانگین {num(r['mean'], 2)} در شب، "
            f"{pct(r['zero_share'])} شب صفر",
        )
    m = np.logspace(np.log10(0.003), np.log10(60000), 200)
    p.path(x(m), y(np.exp(-m)), color=MUTED, width=1.6, dash="6 4")
    for col, color in (("local", SAFFRON), ("nb", POMEGRANATE)):
        xs, ys = x(binned["x"].to_numpy()), y(binned[col].to_numpy())
        p.path(xs, ys, color=color, width=2.2)
        for px, py in zip(xs, ys, strict=True):
            p.dot(float(px), float(py), r=3.6, color=color)
    lg = legend(
        [
            ("dot", TURQUOISE, "هر شهر (مشاهده)"),
            ("dash", MUTED, "Poisson با میانگین سالانه"),
            ("linedot", SAFFRON, "Poisson با سطح فصلی"),
            ("linedot", POMEGRANATE, "دوجمله‌ای منفی"),
        ]
    )
    return chart(p, "شب‌های صفر هر شهر، در برابر انتظار Poisson و دوجمله‌ای منفی", lg)


# ---------------------------------------------------------------------------------------------- backtest
def _hbars(
    rows: list[tuple[str, float, str]], width: float, *, label_w: float, axis_label: str, fmt, mono: bool = False
) -> Plot:
    """Right-to-left horizontal bars: names on the right, bars growing to the left, value at the bar's end."""
    row = 26.0 if len(rows) < 10 else 22.0
    lines = axis_label.count("\n") + 1
    p = Plot(width, len(rows) * row + 42 + 18 * lines, left=22, right=label_w, top=6, bottom=32 + 18 * lines)
    vmax = max(v for _, v, _ in rows)
    xt = nice_ticks(0, vmax * 1.08, 8)
    tick = pct_axis(xt)
    x = Linear(0, xt[-1], p.x1, p.x0)
    for t in xt:
        px = float(x(t))
        p.line(px, p.y1, px, p.y0, color=GRID)
        p.text(px, p.y0 + 18, tick(t))
    p.line(p.x1, p.y1, p.x1, p.y0, color="#cfccc2")
    for i, (name, v, color) in enumerate(rows):
        cy = p.y1 + i * row + row / 2
        x_end = float(x(v))
        r = min(2.0, (p.x1 - x_end) / 2)
        d = (
            f"M{p.x1:.1f} {cy - 9:.1f}H{x_end + r:.1f}Q{x_end:.1f} {cy - 9:.1f} {x_end:.1f} {cy - 9 + r:.1f}"
            f"V{cy + 9 - r:.1f}Q{x_end:.1f} {cy + 9:.1f} {x_end + r:.1f} {cy + 9:.1f}H{p.x1:.1f}Z"
        )
        p.add(f'<path d="{d}" fill="{color}"><title>{name}: {fmt(v)}</title></path>')
        p.text(x_end - 6, cy + 4.3, fmt(v), align="right", color=INK)
        p.text(p.x1 + 10, cy + 4.3, name, align="left", rtl=not mono, mono=mono, color=INK2)
    for i, line in enumerate(reversed(axis_label.split("\n"))):
        p.text((p.x0 + p.x1) / 2, p.h - 8 - i * 18, line, size=FS_LABEL)
    return p


def leaderboard(lb: pl.DataFrame, width: float) -> str:
    rows = [
        (MODEL_FA.get(m, m), float(v), POMEGRANATE if m.startswith("lightgbm") else LAPIS)
        for m, v in lb.sort("wape_holdout").select("model", "wape_holdout").iter_rows()
    ]
    p = _hbars(
        rows,
        width,
        label_w=172,
        axis_label="WAPE روی foldهای hold-out؛ کمتر بهتر است\n(آذر ۱۴۰۳، مهر ۱۴۰۴، آبان ۱۴۰۴)",
        fmt=lambda v: pct(v, 1),
    )
    lg = legend([("bar", POMEGRANATE, "مدل‌های LightGBM"), ("bar", LAPIS, "baselineها")])
    return chart(p, "نردبان مدل‌ها", lg)


def importance(imp: pl.DataFrame, width: float, top: int = 15) -> str:
    rows = [(f, float(s), TURQUOISE) for f, s in imp.head(top).select("feature", "share").iter_rows()]
    p = _hbars(rows, width, label_w=140, axis_label="سهم از gain کل", fmt=lambda v: pct(v, 0), mono=True)
    return chart(p, "سهم gain هر ویژگی در LightGBM (میانگین foldها)")


def folds(fold_table: pl.DataFrame, models: list[str], width: float) -> str:
    order = fold_table.select("fold", "fold_start").unique().sort("fold_start")
    k = order.height
    p = Plot(width, round(width * 0.47), left=54, bottom=82, top=10)
    x = Linear(-0.6, k - 0.4, p.x0, p.x1)
    vmax = float(fold_table.filter(pl.col("model").is_in(models))["wape"].max())
    yt = nice_ticks(0, vmax * 1.04, 4)
    y = Linear(0, yt[-1], p.y0, p.y1)
    holdout = dict(fold_table.select("fold", "holdout").unique().iter_rows())
    for i, f in enumerate(order["fold"]):
        if holdout[f]:
            p.rect(float(x(i - 0.42)), p.y1, float(x(i + 0.42) - x(i - 0.42)), p.y0 - p.y1, color=MUTED, opacity=0.13)
    p.y_axis(yt, y, pct_axis(yt), label="WAPE")
    labels = [month_label_fa(f) for f in order["fold"]]
    p.month_categories([float(x(i)) for i in range(k)], order["fold"].to_list())
    for model in models:
        f = order.join(fold_table.filter(pl.col("model") == model), on=["fold", "fold_start"], how="left")
        xs, ys = x(np.arange(k)), y(f["wape"].to_numpy())
        color = MODEL_COLOR.get(model, MUTED)
        p.path(xs, ys, color=color, width=2.2)
        for i, (px, py) in enumerate(zip(xs, ys, strict=True)):
            p.dot(
                float(px),
                float(py),
                r=3.8,
                color=color,
                title=f"{MODEL_FA[model]} · {labels[i]}: {pct(f['wape'][i], 1)}",
            )
    lg = legend([("linedot", MODEL_COLOR[m], MODEL_FA[m]) for m in models] + [("band", MUTED, "fold‌های hold-out")])
    return chart(p, "WAPE در هر fold backtest", lg)


def horizon(curve: pl.DataFrame, models: list[str], width: float) -> str:
    p = Plot(width, round(width * 0.43), left=54, bottom=52, top=10)
    hmax = int(curve["h"].max())
    x = Linear(0.5, hmax + 0.5, p.x0, p.x1)
    vmax = float(curve.filter(pl.col("model").is_in(models))["wape"].max())
    yt = nice_ticks(0, vmax * 1.03, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, pct_axis(yt), label="WAPE")
    xt = [1, 5, 10, 15, 20, 25, 30]
    p.x_axis(
        [t for t in xt if t <= hmax],
        x,
        [fa(t) for t in xt if t <= hmax],
        label="افق h (روز بین origin و ورود)",
        grid=True,
    )
    for model in models:
        c = curve.filter(pl.col("model") == model).sort("h")
        p.path(x(c["h"].to_numpy()), y(c["wape"].to_numpy()), color=MODEL_COLOR.get(model, MUTED), width=2.2)
    lg = legend([("line", MODEL_COLOR[m], MODEL_FA[m]) for m in models])
    return chart(p, "خطا با افق بزرگ می‌شود؛ ورودهای اول ماه بیشترشان از قبل دیده شده‌اند", lg)


def _day_axis(p: Plot, x, days: list[date]) -> None:
    """Jalali day number with the weekday letter under it."""
    p.x_axis(
        list(range(len(days))),
        x,
        [fa(to_jalali(d)[2]) for d in days],
        second=[WEEK_FA[iran_weekday(d)] for d in days],
    )


def holdout_daily(preds: pl.DataFrame, fold: str, model: str, width: float) -> str:
    d = (
        preds.filter((pl.col("fold") == fold) & (pl.col("model") == model))
        .group_by("checkin")
        .agg(pl.col("y").sum(), pl.col("y_hat").sum())
        .sort("checkin")
    )
    days = d["checkin"].to_list()
    p = Plot(width, round(width * 0.37), left=92, bottom=70, top=10)
    x = Linear(-0.6, len(days) - 0.4, p.x0, p.x1)
    yt = nice_ticks(0, float(max(d["y"].max(), d["y_hat"].max())) * 1.03, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, compact, label="جست‌وجو")
    bw = (p.x1 - p.x0) / (len(days) + 0.2) * 0.72
    for i, (dd, v) in enumerate(zip(days, d["y"], strict=True)):
        p.bar(
            float(x(i)) - bw / 2,
            bw,
            float(y(v)),
            p.y0,
            color=LAPIS,
            title=f"{fa(to_jalali(dd)[2])} {month_fa(dd)}: واقعی {compact(v)}",
        )
    _day_axis(p, x, days)
    xs, ys = x(np.arange(len(days))), y(d["y_hat"].to_numpy())
    p.path(xs, ys, color=POMEGRANATE, width=2.2)
    for i, (px, py) in enumerate(zip(xs, ys, strict=True)):
        p.dot(float(px), float(py), r=3.4, color=POMEGRANATE, title=f"پیش‌بینی: {compact(d['y_hat'][i])}")
    p.text((p.x0 + p.x1) / 2, p.h - 6, f"شب {month_label_fa(fold)} (روز جلالی و روز هفته)", size=FS_LABEL)
    lg = legend([("bar", LAPIS, "واقعی"), ("linedot", POMEGRANATE, "پیش‌بینی‌ای که در cutoff ساخته می‌شد")])
    return chart(p, f"Hold-out {month_label_fa(fold)}: تقاضای ملی هر شب ورود", lg)


def aggregation(agg: pl.DataFrame, width: float) -> str:
    p = Plot(width, round(width * 0.63), left=58, bottom=50, top=22)
    n = agg["n_clusters"].to_numpy()
    x = Log(n.min() * 0.75, n.max() * 1.35, p.x0, p.x1)
    w = agg["wape"].to_numpy()
    step = 0.005
    lo, hi = np.floor(w.min() / step) * step, np.ceil(w.max() / step) * step
    yt = list(np.round(np.arange(lo, hi + step / 2, step), 4))
    y = Linear(yt[0] - step * 0.3, yt[-1] + step * 0.3, p.y0, p.y1)
    p.y_axis(yt, y, pct_axis([0.001]))
    xt = [t for t in (10, 100) if n.min() * 0.75 <= t <= n.max() * 1.35]
    p.x_axis(xt, x, [fa(t) for t in xt], label="تعداد واحد خروجی (مقیاس لگاریتمی)", grid=True)
    xs, ys = x(n), y(w)
    p.path(xs, ys, color=MAGENTA, width=2.2)
    for px, py, v, k in zip(xs, ys, w, n, strict=True):
        p.dot(float(px), float(py), r=4.2, color=MAGENTA, title=f"{fa(int(k))} واحد: {pct(v, 1)}")
        p.text(float(px), float(py) - 10, pct(v, 1), color=INK, halo=True)
    return chart(p, "WAPE وقتی خروجی‌ها ادغام شوند به‌طور مکانیکی کم می‌شود")


# ---------------------------------------------------------------------------------------------- forecast
def forecast_daily(daily: pl.DataFrame, width: float) -> str:
    d = daily.sort("checkin")
    days = d["checkin"].to_list()
    p = Plot(width, round(width * 0.41), left=92, bottom=70, top=10)
    x = Linear(-0.6, len(days) - 0.4, p.x0, p.x1)
    top = float(max(d["band_hi"].max(), d["y_hat"].max(), d["y_last_year"].max()))
    yt = nice_ticks(0, top * 1.02, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, compact, label="جست‌وجو")
    bw = (p.x1 - p.x0) / (len(days) + 0.2) * 0.72
    for i, r in enumerate(d.iter_rows(named=True)):
        cx = float(x(i))
        label = f"{fa(to_jalali(r['checkin'])[2])} آذر"
        p.bar(
            cx - bw / 2,
            bw,
            float(y(r["y_hat"])),
            p.y0,
            color=POMEGRANATE,
            title=f"{label}: پیش‌بینی {compact(r['y_hat'])}",
        )
        p.rect(
            cx - bw / 2,
            float(y(r["obs"])),
            bw,
            p.y0 - float(y(r["obs"])),
            color=TURQUOISE,
            title=f"{label}: ثبت‌شده {compact(r['obs'])}",
        )
        lo, hi = float(y(r["band_lo"])), float(y(r["band_hi"]))
        p.line(cx, hi, cx, lo, color=INK2, width=1.3)
        p.line(cx - 3, hi, cx + 3, hi, color=INK2, width=1.3)
        p.line(cx - 3, lo, cx + 3, lo, color=INK2, width=1.3)
    _day_axis(p, x, days)
    xs, ys = x(np.arange(len(days))), y(d["y_last_year"].to_numpy())
    p.path(xs, ys, color=LAPIS, width=2)
    for px, py, v in zip(xs, ys, d["y_last_year"], strict=True):
        p.dot(float(px), float(py), r=3.2, color=LAPIS, title=f"آذر ۱۴۰۳، همان روز هفته: {compact(v)}")
    first = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")[int(d["dow"][0])]
    p.text((p.x0 + p.x1) / 2, p.h - 6, f"روز آذر ۱۴۰۴ (۱ آذر = {first})", size=FS_LABEL)
    lg = legend(
        [
            ("bar", TURQUOISE, "ثبت‌شده تا ۳۰ آبان (O)"),
            ("bar", POMEGRANATE, "باقی‌مانده‌ی پیش‌بینی‌شده (R̂)"),
            ("whisker", INK2, "بازه‌ی P10–P90 (خطاهای backtest)"),
            ("linedot", LAPIS, "همان روز هفته در آذر ۱۴۰۳ (واقعی)"),
        ]
    )
    return chart(p, "پیش‌بینی تقاضای ملی هر شب ورود", lg)


def pace_by_day(pace: pl.DataFrame, groups: list[dict], width: float) -> str:
    pc = pace.sort("h")
    hs = [int(h) for h in pc["h"]]
    p = Plot(width, round(width * 0.395), left=92, bottom=70, top=36)
    x = Linear(0.4, hs[-1] + 0.6, p.x0, p.x1)
    top = float(max(pc["obs_1404"].max(), pc["obs_1403"].max()))
    yt = nice_ticks(0, top * 1.02, 5)
    y = Linear(0, yt[-1], p.y0, p.y1)
    p.y_axis(yt, y, compact, label="جست‌وجوی ثبت‌شده")
    bw = (p.x1 - p.x0) / (len(hs) + 0.2) * 0.72
    for h, v in zip(hs, pc["obs_1404"], strict=True):
        p.bar(float(x(h)) - bw / 2, bw, float(y(v)), p.y0, color=TURQUOISE, title=f"{fa(h)} آذر ۱۴۰۴: {compact(v)}")
    p.x_axis(hs, x, [fa(h) for h in hs], second=[WEEK_FA[int(d)] for d in pc["dow"]])
    xs, ys = x(np.array(hs)), y(pc["obs_1403"].to_numpy())
    p.path(xs, ys, color=LAPIS, width=2, dash="7 3 1.5 3")
    for h, px, py, v in zip(hs, xs, ys, pc["obs_1403"], strict=True):
        p.dot(float(px), float(py), r=3.2, color=LAPIS, title=f"{fa(h)} آذر ۱۴۰۳: {compact(v)}")
    for g in groups:
        a, b = float(x(g["first"] - 0.4)), float(x(g["last"] + 0.4))
        by = p.y1 - 14
        p.line(a, by, b, by, color=INK2, width=1.2)
        p.line(a, by, a, by + 6, color=INK2, width=1.2)
        p.line(b, by, b, by + 6, color=INK2, width=1.2)
        p.text(
            (a + b) / 2,
            by - 7,
            f"شب‌های {fa(g['first'])} تا {fa(g['last'])}: {pct(abs(g['ratio']))} "
            f"{'جلوتر' if g['ratio'] >= 0 else 'عقب‌تر'}",
            color=INK,
            size=FS_NOTE,
        )
    p.text((p.x0 + p.x1) / 2, p.h - 6, "شب آذر (روز هفته در ۱۴۰۴)", size=FS_LABEL)
    lg = legend(
        [
            ("bar", TURQUOISE, "آذر ۱۴۰۴: ثبت‌شده تا ۳۰ آبان ۱۴۰۴"),
            ("dashdot", LAPIS, "آذر ۱۴۰۳: ثبت‌شده تا ۳۰ آبان ۱۴۰۳ (همان افق)"),
        ]
    )
    return chart(p, "pace هر شب آذر: ثبت‌شده‌ی امسال در برابر پارسال", lg)


def forecast_map(cities: pl.DataFrame, provinces: list[np.ndarray], credit: str, width: float, labels: int = 9) -> str:
    """One circle per city: area = Azar 1404 forecast, colour = change vs Azar 1403; province borders behind."""
    lon0, lon1, lat0, lat1 = 43.8, 63.6, 24.8, 40.0
    k = np.cos(np.radians(32.5))
    mw = width - 100  # room for the colour bar on the right
    scale = mw / ((lon1 - lon0) * k)
    mh = (lat1 - lat0) * scale
    p = Plot(width, mh + 30, left=0, right=100, top=0, bottom=30)

    def proj(lon, lat):
        return (np.asarray(lon) - lon0) * k * scale, (lat1 - np.asarray(lat)) * scale

    paths = []
    for ring in provinces:
        px, py = proj(ring[:, 0], ring[:, 1])
        paths.append("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in zip(px, py, strict=True)) + "Z")
    p.add(f'<path d="{"".join(paths)}" fill="{WASH}" stroke="#cfccc2" stroke-width=".8" stroke-linejoin="round"/>')
    c = cities.sort("forecast", descending=True)
    fmax = float(c["forecast"].max())
    rmax = 0.04 * width

    def radius(v: float) -> float:
        return max(rmax * float(np.sqrt(v / fmax)), 1.6)

    def colour(v: float) -> str:
        t = (min(max(v, -0.5), 0.5) + 0.5) / 1.0
        return ramp((LAPIS, DIVERGING_MID, POMEGRANATE), t)

    for r in c.iter_rows(named=True):
        cx, cy = proj(r["long"], r["lat"])
        title = f"{r['name_fa']}: {compact(r['forecast'])}" + (
            f"، {signed_pct(r['yoy'])}" if r["yoy"] is not None else ""
        )
        if r["yoy"] is None:
            p.add(
                f'<circle cx="{float(cx):.1f}" cy="{float(cy):.1f}" r="{radius(r["forecast"]):.1f}" fill="none" '
                f'stroke="{MUTED}" stroke-width="1"><title>{title}</title></circle>'
            )
        else:
            p.add(
                f'<circle cx="{float(cx):.1f}" cy="{float(cy):.1f}" r="{radius(r["forecast"]):.1f}" '
                f'fill="{colour(r["yoy"])}" '
                f'fill-opacity=".9" stroke="{SURFACE}" stroke-width="1"><title>{title}</title></circle>'
            )
    placed: list[tuple[float, float]] = []
    for r in c.iter_rows(named=True):
        if len(placed) == labels:
            break
        if any(abs(r["long"] - a) < 1.3 and abs(r["lat"] - b) < 0.6 for a, b in placed):
            continue  # keep labels apart on the crowded Caspian coast
        placed.append((r["long"], r["lat"]))
        cx, cy = proj(r["long"], r["lat"])
        p.text(
            float(cx) + radius(r["forecast"]) * 0.55 + 4,
            float(cy) - 6,
            r["name_fa"],
            align="left",
            color=INK,
            size=FS_NOTE,
            halo=True,
        )
    # size key, bottom left (open sea / desert)
    kx, ky = 0.05 * mw, mh - 0.06 * mh - 46
    p.text(kx - 12, ky - 3 * rmax - 22, "جست‌وجوی آذر ۱۴۰۴", align="left", color=INK2, size=FS_NOTE, weight=600)
    yy, prev = ky - 3 * rmax, 0.0
    for v in (10_000, 100_000, 1_000_000):
        rr = radius(v)
        yy += prev + rr + (10 if prev else 0)
        p.add(f'<circle cx="{kx + rmax:.1f}" cy="{yy:.1f}" r="{rr:.1f}" fill="none" stroke="{INK2}" stroke-width="1"/>')
        p.text(kx + 2 * rmax + 12, yy + 4.3, compact(v), align="left", size=FS_NOTE)
        prev = rr
    yy += prev + 18
    p.add(f'<circle cx="{kx + rmax:.1f}" cy="{yy:.1f}" r="4.5" fill="none" stroke="{MUTED}" stroke-width="1"/>')
    p.text(kx + 2 * rmax + 12, yy + 4.3, "بدون پایه در آذر ۱۴۰۳", align="left", size=FS_NOTE)
    # colour bar, right
    p.define(gradient("yoybar", (LAPIS, DIVERGING_MID, POMEGRANATE)))
    bx, b0, b1 = mw + 30, mh * 0.78, mh * 0.18
    p.rect(bx, b1, 14, b0 - b1, color="url(#yoybar)", rx=3)
    for t in (-0.5, -0.25, 0, 0.25, 0.5):
        ty = b0 - (t + 0.5) * (b0 - b1)
        p.line(bx + 14, ty, bx + 18, ty, color=MUTED)
        p.text(bx + 22, ty + 4.3, signed_pct(t) if t else "۰", align="left", size=FS_TICK)
    p.text(bx + 7, b1 - 26, "تغییر نسبت به", size=FS_TICK, color=INK2)
    p.text(bx + 7, b1 - 11, "آذر ۱۴۰۳", size=FS_TICK, color=INK2)
    p.text(bx + 7, b0 + 20, "بریده در ±۵۰٪", size=FS_TICK, color=MUTED)
    p.text(4, p.h - 8, credit, align="left", rtl=False, size=FS_TICK, color=MUTED)
    return chart(p, "پیش‌بینی آذر ۱۴۰۴ برای هر شهر: مساحت دایره = جست‌وجو، رنگ = تغییر نسبت به آذر ۱۴۰۳")


__all__ = [
    "MODEL_FA",
    "aggregation",
    "completion_heatmap",
    "concentration",
    "daily_history",
    "folds",
    "forecast_daily",
    "forecast_map",
    "holdout_daily",
    "horizon",
    "importance",
    "lead_profile",
    "leaderboard",
    "log_activity",
    "monthly",
    "pace_by_day",
    "zero_share",
]
