"""Static SVG charts for the printable report (matplotlib, English labels — Persian prose lives in HTML).

Colours: the light-mode steps of the dashboard's validated palette (CVD-safe adjacent pairs).
Thin marks, hairline grid, no dual axes, a legend only when there are ≥ 2 series.
Date axes are Jalali (month starts, or the day of the Jalali month), like every date in the report.
"""

from __future__ import annotations

import io
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.ticker import FuncFormatter, PercentFormatter

from ..calendar import JALALI_MONTHS_EN, iran_weekday, to_jalali

TURQUOISE, POMEGRANATE, LAPIS, SAFFRON, MAGENTA = "#0f8f82", "#d63a52", "#5563d6", "#b8780f", "#b04a9e"
INK, INK2, MUTED, GRID, SURFACE, WASH = "#1c2140", "#4b5170", "#868aa3", "#e6e4dc", "#fbfaf7", "#f3f1ea"
SERIES = (TURQUOISE, POMEGRANATE, LAPIS, SAFFRON, MAGENTA)
WEEK = ("Sa", "Su", "Mo", "Tu", "We", "Th", "Fr")  # Iranian week, Saturday first
WEEKDAY_NAMES = ("Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday")

plt.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 9.5,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK2,
        "axes.titlecolor": INK,
        "axes.titlesize": 11,
        "axes.titleweight": "semibold",
        "axes.titlelocation": "left",
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK2,
        "ytick.labelcolor": INK2,
        "legend.frameon": False,
        "legend.fontsize": 8.5,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "svg.fonttype": "none",
    }
)


def _svg(fig) -> str:
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    svg = buf.getvalue()
    return svg[svg.index("<svg") :]


def _thousands(x, _pos=None) -> str:
    if abs(x) >= 1e6:
        return f"{x / 1e6:.1f}M"
    if abs(x) >= 1e3:
        return f"{x / 1e3:.0f}k"
    return f"{x:.0f}"


def _jalali_months(ax, days: list[date]) -> None:
    """Tick every Jalali month start on a date axis ("Azar 1403"), the axis spanning ``days``."""
    starts = [d for d in days if to_jalali(d)[2] == 1]
    labels = [f"{JALALI_MONTHS_EN[m - 1]} {y}" for y, m, _ in map(to_jalali, starts)]
    ax.set_xticks(starts, labels, fontsize=6.5, rotation=55, ha="right", rotation_mode="anchor")
    ax.set_xlim(min(days), max(days))


def daily_history_chart(daily: pl.DataFrame, forecast: pl.DataFrame, cutoff: date) -> str:
    """Final demand of every check-in night up to the cutoff, its 7-night mean, official holidays, and the forecast."""
    h = daily.filter(pl.col("checkin") <= cutoff).sort("checkin")
    h = h.with_columns(mean7=pl.col("y").rolling_mean(7, center=True))
    f = forecast.sort("checkin")
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    ax.plot(h["checkin"], h["y"], color=LAPIS, lw=0.6, alpha=0.45, label="final demand per check-in night")
    ax.plot(h["checkin"], h["mean7"], color=LAPIS, lw=1.8, label="7-night mean")
    hol = h.filter(pl.col("is_holiday") == 1)
    ax.scatter(
        hol["checkin"],
        hol["y"],
        s=12,
        color=SAFFRON,
        zorder=3,
        edgecolor=SURFACE,
        linewidth=0.6,
        label="official holiday",
    )
    ax.plot(f["checkin"], f["y_hat"], color=POMEGRANATE, lw=1.8, label="forecast, Azar 1404")
    _jalali_months(ax, h["checkin"].to_list() + f["checkin"].to_list())
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.set_ylabel("searches per check-in night")
    ax.set_title("Every check-in night in the data, and the Azar 1404 forecast")
    ax.set_ylim(0, float(h["y"].max()) * 1.18)  # room for the legend above the peaks
    ax.legend(loc="upper left", ncol=4, fontsize=7.8)
    ax.grid(axis="x", visible=False)
    return _svg(fig)


def pace_by_day_chart(pace: pl.DataFrame, groups: list[dict]) -> str:
    """Searches logged by the cutoff for each Azar night, this year vs last year at the same horizon."""
    p = pace.sort("h")
    x = p["h"].to_numpy()
    fig, ax = plt.subplots(figsize=(7.4, 3.3))
    ax.bar(x, p["obs_1404"], color=TURQUOISE, width=0.72, label="Azar 1404: logged by 30 Aban 1404")
    ax.plot(
        x,
        p["obs_1403"],
        color=LAPIS,
        lw=1.6,
        marker="o",
        ms=3,
        markeredgecolor=SURFACE,
        markeredgewidth=0.8,
        label="Azar 1403: logged by 30 Aban 1403 (same horizon)",
    )
    top = float(max(p["obs_1404"].max(), p["obs_1403"].max()))
    for g in groups:
        ax.plot([g["first"] - 0.4, g["last"] + 0.4], [top * 1.07] * 2, color=INK2, lw=0.9)
        ax.text(
            (g["first"] + g["last"]) / 2,
            top * 1.1,
            f"nights {g['first']}–{g['last']}: {g['ratio']:+.0%}",
            ha="center",
            fontsize=7.8,
            color=INK,
        )
    ax.set_xticks(x, [f"{int(h)}\n{WEEK[int(d)]}" for h, d in zip(x, p["dow"], strict=True)], fontsize=7.5)
    ax.set_xlabel("Azar night (weekday of 1404)")
    ax.set_ylabel("searches already logged")
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.set_ylim(0, top * 1.22)
    ax.set_title("Pace per Azar night: logged so far this year vs last year")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2, fontsize=7.8)
    ax.grid(axis="x", visible=False)
    return _svg(fig)


def zero_share_chart(cities: pl.DataFrame) -> str:
    """Share of zero nights per city against its mean, next to what Poisson and negative binomial expect."""
    c = cities.filter(pl.col("mean") > 0).with_columns(lx=pl.col("mean").log10())
    binned = (
        c.with_columns(k=(pl.col("lx") * 2).floor())
        .group_by("k")
        .agg(x=10 ** pl.col("lx").mean(), local=pl.col("p0_local").mean(), nb=pl.col("p0_nb").mean())
        .sort("k")
    )
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.scatter(c["mean"], c["zero_share"], s=11, color=TURQUOISE, alpha=0.55, lw=0, label="each city (observed)")
    m = np.logspace(-3, 4.8, 160)
    ax.plot(m, np.exp(-m), color=MUTED, lw=1.4, ls="--", label="Poisson with the annual mean")
    ax.plot(
        binned["x"], binned["local"], color=SAFFRON, lw=2, marker="o", ms=4, label="Poisson with the seasonal level"
    )
    ax.plot(binned["x"], binned["nb"], color=POMEGRANATE, lw=2, marker="o", ms=4, label="negative binomial")
    ax.set_xscale("log")
    ax.set_xlim(0.003, 60000)
    ax.set_ylim(-0.02, 1.02)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("mean searches per check-in night (last 365 nights, log scale)")
    ax.set_ylabel("share of zero nights")
    ax.set_title("Zero nights per city vs what Poisson and negative binomial expect")
    ax.legend(loc="upper right")
    return _svg(fig)


def forecast_map(cities: pl.DataFrame, provinces: list[np.ndarray], credit: str, labels: int = 9) -> str:
    """One circle per city: area = Azar 1404 forecast, colour = change vs Azar 1403; province borders behind."""
    c = cities.sort("forecast", descending=True)
    lon, lat = c["long"].to_numpy(), c["lat"].to_numpy()
    size = np.maximum(1400 * c["forecast"].to_numpy() / float(c["forecast"].max()), 5)
    yoy = c["yoy"].to_numpy()
    known = ~np.isnan(yoy.astype(float))
    fig, ax = plt.subplots(figsize=(7.2, 6.1))
    ax.add_collection(PolyCollection(provinces, facecolor=WASH, edgecolor="#cfccc2", linewidth=0.5, zorder=1))
    ax.scatter(lon[~known], lat[~known], s=size[~known], facecolor="none", edgecolor=MUTED, lw=0.6, zorder=2)
    cmap = LinearSegmentedColormap.from_list("yoy", [LAPIS, "#dcdad3", POMEGRANATE])
    dots = ax.scatter(
        lon[known],
        lat[known],
        s=size[known],
        c=np.clip(yoy[known].astype(float), -0.5, 0.5),
        cmap=cmap,
        norm=Normalize(-0.5, 0.5),
        edgecolor=SURFACE,
        linewidth=0.7,
        alpha=0.92,
        zorder=3,
    )
    placed: list[tuple[float, float]] = []
    for name, x, y in zip(c["name_en"], lon, lat, strict=True):
        if len(placed) == labels:
            break
        if any(abs(x - a) < 1.3 and abs(y - b) < 0.6 for a, b in placed):
            continue  # keep labels apart on the crowded Caspian coast
        placed.append((x, y))
        ax.annotate(name, (x, y), xytext=(7, 5), textcoords="offset points", fontsize=7.5, color=INK, zorder=4)
    for v in (10_000, 100_000, 1_000_000):
        ax.scatter(
            [], [], s=1400 * v / float(c["forecast"].max()), facecolor="none", edgecolor=INK2, label=_thousands(v)
        )
    ax.scatter([], [], s=20, facecolor="none", edgecolor=MUTED, label="no Azar 1403 base")
    ax.legend(
        loc="lower left",
        title="Azar 1404 searches",
        title_fontsize=7.8,
        labelspacing=2.6,
        handletextpad=1.8,
        borderpad=1.4,
    )
    cb = fig.colorbar(dots, ax=ax, fraction=0.03, pad=0.01, format=PercentFormatter(1.0, decimals=0))
    cb.set_label("change vs Azar 1403 (clipped at ±50%)", color=INK2, fontsize=8)
    cb.outline.set_visible(False)
    ax.set_aspect(1 / np.cos(np.radians(32.5)))
    ax.set_xlim(43.8, 63.6)
    ax.set_ylim(24.8, 40.0)
    ax.set_axis_off()
    ax.set_title("Azar 1404 forecast per city: area = searches, colour = change vs Azar 1403")
    ax.text(0.0, -0.02, credit, transform=ax.transAxes, fontsize=6.5, color=MUTED, va="top")
    return _svg(fig)


def monthly_chart(monthly: pl.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    m = monthly.filter(pl.col("days") >= 28)
    x = np.arange(m.height)
    colors = [POMEGRANATE if name.startswith("Azar") else LAPIS for name in m["jalali_month"]]
    ax.bar(x, m["y_per_day"], color=colors, width=0.72)
    ax.set_xticks(x, m["jalali_month"].to_list(), fontsize=6.5, rotation=55, ha="right", rotation_mode="anchor")
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.set_ylabel("searches per check-in day")
    ax.set_title("Seasonality by Jalali check-in month (Azar highlighted)")
    ax.grid(axis="x", visible=False)
    return _svg(fig)


def lead_chart(lead: pl.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    ax.bar(lead["lead"], lead["share_last_365"], color=LAPIS, width=0.8)
    top = float(lead["share_last_365"].max())
    for k, y in ((7, 0.95), (14, 0.62), (30, 0.95)):
        cum = float(lead.filter(pl.col("lead") == k - 1)["cum_last_365"][0])
        ax.axvline(k - 0.5, color=MUTED, lw=0.8)
        ax.text(k + 0.4, top * y, f"{cum:.0%} arrive in\nthe last {k} days", fontsize=7.5, color=INK2, va="top")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("lead time = check-in − search date (days)")
    ax.set_ylabel("share of searches")
    ax.set_title("Most searches arrive in the last week before check-in")
    ax.grid(axis="x", visible=False)
    return _svg(fig)


def completion_heatmap(completion: pl.DataFrame) -> str:
    months = completion["month"].unique(maintain_order=True).to_list()
    hs = sorted(completion["h"].unique().to_list())
    mat = completion.pivot(on="h", index="month", values="share_observed").select([str(h) for h in hs]).to_numpy()
    fig, ax = plt.subplots(figsize=(7.2, 5.0))
    im = ax.imshow(mat, aspect="auto", cmap="Blues", vmin=0, vmax=1)
    ax.set_yticks(range(len(months)), months, fontsize=7)
    ax.set_xticks(range(0, len(hs), 2), [str(h) for h in hs[::2]], fontsize=7)
    ax.set_xlabel("horizon h at the origin (days ahead)")
    ax.set_title("Share of final demand already observed h days ahead, per check-in month")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02, format=PercentFormatter(1.0, decimals=0))
    cb.outline.set_visible(False)
    return _svg(fig)


def concentration_chart(conc: pl.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(4.6, 2.7))
    ax.plot(conc["rank"], conc["cum_share"], color=TURQUOISE, lw=2)
    for k in (10, 50):
        v = float(conc["cum_share"][k - 1])
        ax.scatter([k], [v], s=22, color=TURQUOISE, zorder=3, edgecolor=SURFACE, linewidth=1.5)
        ax.annotate(f"top {k}: {v:.0%}", (k, v), xytext=(8, -12), textcoords="offset points", fontsize=8, color=INK)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))  # 1, 10, 100 instead of 10^k
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("city rank (log scale)")
    ax.set_title("Cumulative share of searches")
    return _svg(fig)


def log_activity_chart(act: pl.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    ax.plot(act["log_date"], act["searches"], color=LAPIS, lw=1)
    an = act.filter(pl.col("anomaly"))
    ax.scatter(
        an["log_date"],
        an["searches"],
        s=16,
        color=POMEGRANATE,
        zorder=3,
        label="anomalous day (>1.8× or <0.55× rolling median)",
    )
    _jalali_months(ax, act["log_date"].to_list())
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.set_title("Searches per log date: the Khordad-1404 war spike and isolated drops")
    ax.legend(loc="upper left")
    ax.grid(axis="x", visible=False)
    return _svg(fig)


def leaderboard_chart(lb: pl.DataFrame) -> str:
    lb = lb.sort("wape_holdout", descending=True)
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    y = np.arange(lb.height)
    colors = [POMEGRANATE if m.startswith("lightgbm") else LAPIS for m in lb["model"]]
    ax.barh(y, lb["wape_holdout"], color=colors, height=0.6)
    for i, v in enumerate(lb["wape_holdout"]):
        ax.text(v + 0.004, i, f"{v:.1%}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, lb["label"])
    ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("WAPE on hold-out folds (Azar 1403, Mehr 1404, Aban 1404) — lower is better")
    ax.set_title("Model ladder")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, float(lb["wape_holdout"].max()) * 1.15)
    return _svg(fig)


def fold_chart(folds: pl.DataFrame, models: list[str], labels: dict[str, str]) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    order = folds.select("fold", "fold_start").unique().sort("fold_start")
    x = np.arange(order.height)
    for color, model in zip(SERIES, models, strict=False):
        f = order.join(folds.filter(pl.col("model") == model), on=["fold", "fold_start"], how="left")
        ax.plot(
            x,
            f["wape"],
            color=color,
            lw=2,
            marker="o",
            ms=4.5,
            label=labels.get(model, model),
            markeredgecolor=SURFACE,
            markeredgewidth=1,
        )
    holdout = dict(folds.select("fold", "holdout").unique().iter_rows())
    hold = [holdout[f] for f in order["fold"]]
    for i, h in enumerate(hold):
        if h:
            ax.axvspan(i - 0.4, i + 0.4, color=SAFFRON, alpha=0.12, lw=0)
    ax.set_xticks(x, order["fold"].to_list(), fontsize=7.5, rotation=35, ha="right", rotation_mode="anchor")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_title("WAPE per backtest fold (shaded = hold-out)")
    ax.set_ylim(0, ax.get_ylim()[1] * 1.22)  # headroom so the legend never sits on a peak
    ax.legend(loc="upper left", ncol=3)
    return _svg(fig)


def horizon_chart(curve: pl.DataFrame, models: list[str], labels: dict[str, str]) -> str:
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for color, model in zip(SERIES, models, strict=False):
        c = curve.filter(pl.col("model") == model).sort("h")
        ax.plot(c["h"], c["wape"], color=color, lw=2, label=labels.get(model, model))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("horizon h (days between origin and check-in)")
    ax.set_title("Error grows with horizon: early-month check-ins are mostly observed")
    ax.set_ylim(0, ax.get_ylim()[1] * 1.3)  # two legend rows above the curves
    ax.legend(loc="upper left", ncol=3)
    return _svg(fig)


def importance_chart(imp: pl.DataFrame, top: int = 15) -> str:
    imp = imp.head(top).reverse()
    fig, ax = plt.subplots(figsize=(4.6, 4.0))
    ax.barh(imp["feature"], imp["share"], color=TURQUOISE, height=0.6)
    ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_title("LightGBM gain share (mean over folds)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=8)
    return _svg(fig)


def forecast_chart(daily: pl.DataFrame) -> str:
    d = daily.sort("checkin")
    x = np.arange(d.height)
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    ax.bar(x, d["obs"], color=TURQUOISE, width=0.72, label="already logged by 30 Aban (O)")
    ax.bar(x, d["y_hat"] - d["obs"], bottom=d["obs"], color=POMEGRANATE, width=0.72, label="forecast remaining (R̂)")
    ax.vlines(x, d["band_lo"], d["band_hi"], color=INK2, lw=1, label="P10–P90 (backtest errors)")
    ax.plot(x, d["y_last_year"], color=LAPIS, lw=1.6, marker="o", ms=3, label="same weekday, Azar 1403 (actual)")
    labels = [f"{j[-2:]}\n{WEEK[int(w)]}" for j, w in zip(d["jalali"], d["dow"], strict=True)]
    ax.set_xticks(x, labels, fontsize=7.5)
    ax.set_xlabel(f"Azar 1404 day (1 Azar = {WEEKDAY_NAMES[int(d['dow'][0])]})")
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.set_title("National demand forecast per check-in day")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2, fontsize=7.8)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, float(max(d["band_hi"].max(), d["y_hat"].max())) * 1.08)
    return _svg(fig)


def aggregation_chart(agg: pl.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(4.6, 2.7))
    ax.plot(
        agg["n_clusters"],
        agg["wape"],
        color=MAGENTA,
        lw=2,
        marker="o",
        ms=5,
        markeredgecolor=SURFACE,
        markeredgewidth=1,
    )
    for r in agg.iter_rows(named=True):
        ax.annotate(
            f"{r['wape']:.1%}",
            (r["n_clusters"], r["wape"]),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            fontsize=7.5,
            color=INK,
        )
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
    ax.set_xlabel("number of output units (log)")
    ax.set_title("WAPE falls mechanically when outputs are pooled")
    return _svg(fig)


def holdout_daily_chart(preds: pl.DataFrame, fold: str, model: str) -> str:
    """National actual vs forecast for one hold-out month (forecast made on the last day of the previous month)."""
    d = (
        preds.filter((pl.col("fold") == fold) & (pl.col("model") == model))
        .group_by("checkin")
        .agg(pl.col("y").sum(), pl.col("y_hat").sum(), pl.col("obs").sum())
        .sort("checkin")
    )
    x = np.arange(d.height)
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    ax.bar(x, d["y"], color=LAPIS, width=0.72, label="actual")
    ax.plot(
        x,
        d["y_hat"],
        color=POMEGRANATE,
        lw=2,
        marker="o",
        ms=3.5,
        label="forecast made on the cutoff",
        markeredgecolor=SURFACE,
        markeredgewidth=0.8,
    )
    days = d["checkin"].to_list()
    ax.set_xticks(x, [f"{to_jalali(c)[2]}\n{WEEK[iran_weekday(c)]}" for c in days], fontsize=7)
    ax.set_xlabel(f"{fold} night (Jalali day and weekday)")
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.set_title(f"Hold-out {fold}: national demand per check-in day")
    ax.legend(loc="upper left")
    ax.grid(axis="x", visible=False)
    return _svg(fig)
