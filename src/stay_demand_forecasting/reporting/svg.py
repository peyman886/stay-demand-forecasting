"""A small SVG toolkit for the Persian report charts: scales, ticks, axes, marks and HTML legends.

A chart is drawn in user units equal to CSS pixels at its design width, so its text has the page's own font
(Vazirmatn, inherited) at a fixed size; on a narrower column it scales down, never up. Titles and legends are
HTML above the plot, so they wrap and shape like the prose; axes and marks are SVG. Labels are Persian with
Persian digits; a time axis still runs left to right, as on the dashboard.
"""

from __future__ import annotations

import html
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from ..calendar import JALALI_MONTHS_EN, JALALI_MONTHS_FA, to_jalali

# the report's light palette (the dashboard's validated light-theme steps)
TURQUOISE, POMEGRANATE, LAPIS, SAFFRON, MAGENTA = "#0f8f82", "#d63a52", "#5563d6", "#b8780f", "#b04a9e"
INK, INK2, MUTED, GRID, SURFACE, WASH = "#1c2140", "#4b5170", "#868aa3", "#e6e4dc", "#fbfaf7", "#f3f1ea"
# sequential ramp (low → high) and diverging midpoint, from the dashboard's light theme
SEQ = ("#eef2fd", "#cdd8f6", "#a3b6ee", "#7590e0", "#4f6cd0", "#3550a8", "#1f327a")
DIVERGING_MID = "#dcdad3"

# chart type: ticks 12, axis titles and notes 12.5 (legend 13 and title 14.5 are HTML, see the template)
FS_TICK, FS_LABEL, FS_NOTE = 12, 12.5, 12.5
WEEK_FA = ("ش", "ی", "د", "س", "چ", "پ", "ج")  # Iranian week, Saturday first
LRI, PDI = "⁦", "⁩"  # left-to-right isolate: a signed number keeps its sign in front inside RTL text

_DIGITS = str.maketrans("0123456789.-", "۰۱۲۳۴۵۶۷۸۹٫−")


# ---------------------------------------------------------------------------------------------- numbers
def fa(x: object) -> str:
    """Persian digits: ``12.5`` → ``۱۲٫۵``."""
    return str(x).translate(_DIGITS)


def _trim(x: float, digits: int) -> str:
    s = f"{x:.{digits}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def num(x: float, digits: int = 0) -> str:
    return fa(_trim(x, digits))


def pct(x: float, digits: int = 0) -> str:
    """``0.098`` → ``۹٫۸٪``"""
    return fa(f"{x * 100:.{digits}f}") + "٪"


def signed_pct(x: float, digits: int = 0) -> str:
    """``0.39`` → ``+۳۹٪``, isolated so the sign stays in front inside right-to-left text."""
    return LRI + fa(f"{x * 100:+.{digits}f}") + "٪" + PDI


def compact(x: float) -> str:
    """``1_500_000`` → ``۱٫۵ میلیون``, ``250_000`` → ``۲۵۰ هزار``."""
    a = abs(x)
    if a >= 1e6:
        return num(x / 1e6, 2) + " میلیون"
    if a >= 1e3:
        return num(x / 1e3, 1 if a < 1e4 else 0) + " هزار"
    return num(x, 0)


# ---------------------------------------------------------------------------------------------- dates
def month_fa(d: date, year: bool = True) -> str:
    y, m, _ = to_jalali(d)
    return f"{JALALI_MONTHS_FA[m - 1]} {fa(y)}" if year else JALALI_MONTHS_FA[m - 1]


def month_label_fa(label: str) -> str:
    """Pipeline month label → Persian: ``Azar 1403`` → ``آذر ۱۴۰۳``."""
    name, year = label.split()
    return f"{JALALI_MONTHS_FA[JALALI_MONTHS_EN.index(name)]} {fa(year)}"


# ---------------------------------------------------------------------------------------------- scales
@dataclass(frozen=True)
class Linear:
    d0: float
    d1: float
    r0: float
    r1: float

    def __call__(self, v):
        return self.r0 + (np.asarray(v, dtype=float) - self.d0) / (self.d1 - self.d0) * (self.r1 - self.r0)


@dataclass(frozen=True)
class Log:
    d0: float
    d1: float
    r0: float
    r1: float

    def __call__(self, v):
        lo, hi = math.log10(self.d0), math.log10(self.d1)
        return self.r0 + (np.log10(np.asarray(v, dtype=float)) - lo) / (hi - lo) * (self.r1 - self.r0)


def nice_step(span: float, target: int) -> float:
    raw = span / max(target, 1)
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw - 1e-12:
            return m * mag
    return 10 * mag


def nice_ticks(lo: float, hi: float, target: int = 5) -> list[float]:
    """Round ticks covering [lo, hi]; the last tick is ≥ hi, so it can serve as the axis maximum."""
    step = nice_step(hi - lo, target)
    start = math.floor(lo / step + 1e-9) * step
    ticks, t = [], start
    while t < hi - 1e-9 * step:
        ticks.append(round(t, 10))
        t += step
    ticks.append(round(t, 10))
    return ticks


# ---------------------------------------------------------------------------------------------- legends
def _swatch(kind: str, color: str) -> str:
    body = {
        "line": f'<line x1="1" y1="6" x2="21" y2="6" stroke="{color}" stroke-width="2.5" stroke-linecap="round"/>',
        "thin": f'<line x1="1" y1="6" x2="21" y2="6" stroke="{color}" stroke-width="1.2" opacity=".6"/>',
        "dash": f'<line x1="1" y1="6" x2="21" y2="6" stroke="{color}" stroke-width="2" stroke-dasharray="5 3"/>',
        "dashdot": f'<line x1="1" y1="6" x2="21" y2="6" stroke="{color}" stroke-width="2" '
        'stroke-dasharray="6 2 1.5 2"/>'
        f'<circle cx="11" cy="6" r="3" fill="{color}" stroke="{SURFACE}" stroke-width="1"/>',
        "linedot": f'<line x1="1" y1="6" x2="21" y2="6" stroke="{color}" stroke-width="2.2"/>'
        f'<circle cx="11" cy="6" r="3.4" fill="{color}" stroke="{SURFACE}" stroke-width="1.2"/>',
        "dot": f'<circle cx="11" cy="6" r="4" fill="{color}" stroke="{SURFACE}" stroke-width="1.2"/>',
        "ring": f'<circle cx="11" cy="6" r="4.2" fill="none" stroke="{color}" stroke-width="1.3"/>',
        "bar": f'<rect x="4" y="1" width="14" height="10" rx="2" fill="{color}"/>',
        "band": f'<rect x="2" y="1" width="18" height="10" rx="2" fill="{color}" opacity=".18"/>',
        "whisker": f'<line x1="11" y1="0" x2="11" y2="12" stroke="{color}" stroke-width="1.4"/>'
        f'<line x1="7" y1="0.7" x2="15" y2="0.7" stroke="{color}" stroke-width="1.4"/>'
        f'<line x1="7" y1="11.3" x2="15" y2="11.3" stroke="{color}" stroke-width="1.4"/>',
    }[kind]
    return f'<svg width="22" height="12" viewBox="0 0 22 12" aria-hidden="true">{body}</svg>'


def legend(items: Iterable[tuple[str, str, str]]) -> str:
    """HTML legend from (kind, colour, label); empty for a single series (the title names it)."""
    keys = "".join(
        f'<span class="key">{_swatch(kind, color)}{html.escape(label)}</span>' for kind, color, label in items
    )
    return f'<div class="legend">{keys}</div>' if keys else ""


# ---------------------------------------------------------------------------------------------- canvas
class Plot:
    """One SVG plot area. ``x0..x1`` and ``y1..y0`` are the inner frame in pixels (``y0`` is the bottom)."""

    def __init__(self, width: float, height: float, *, left=64, right=18, top=14, bottom=44) -> None:
        self.w, self.h = width, height
        self.x0, self.x1 = left, width - right
        self.y1, self.y0 = top, height - bottom
        self._parts: list[str] = []
        self._defs: list[str] = []

    # ---- primitives
    def add(self, svg: str) -> None:
        self._parts.append(svg)

    def define(self, svg: str) -> None:
        self._defs.append(svg)

    def text(
        self,
        x: float,
        y: float,
        s: str,
        *,
        size: float = FS_TICK,
        align: str = "center",
        color: str = INK2,
        weight: int | None = None,
        rtl: bool = True,
        rotate: float | None = None,
        halo: bool = False,
        mono: bool = False,
    ) -> None:
        """``align`` is visual: where ``x`` sits on the text (left edge, centre or right edge)."""
        anchor = {"center": "middle", "left": "end" if rtl else "start", "right": "start" if rtl else "end"}[align]
        attrs = [f'x="{x:.1f}"', f'y="{y:.1f}"', f'font-size="{size}"', f'fill="{color}"', f'text-anchor="{anchor}"']
        attrs.append('direction="rtl"' if rtl else 'direction="ltr"')
        if weight:
            attrs.append(f'font-weight="{weight}"')
        if rotate is not None:
            attrs.append(f'transform="rotate({rotate} {x:.1f} {y:.1f})"')
        if halo:
            attrs.append(f'stroke="{SURFACE}" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke"')
        if mono:
            attrs.append('class="mono"')
        self.add(f"<text {' '.join(attrs)}>{html.escape(s)}</text>")

    def line(self, x1, y1, x2, y2, *, color=GRID, width=1.0, dash: str | None = None, opacity=1.0) -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' opacity="{opacity}"' if opacity < 1 else ""
        self.add(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-width="{width}"{d}{o}/>'
        )

    def path(self, xs, ys, *, color, width=2.0, dash: str | None = None, opacity=1.0) -> None:
        """A polyline through the points; NaN values break it into segments."""
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        seg, cmds = False, []
        for x, y in zip(xs, ys, strict=True):
            if np.isnan(x) or np.isnan(y):
                seg = False
                continue
            cmds.append(f"{'L' if seg else 'M'}{x:.1f} {y:.1f}")
            seg = True
        if not cmds:
            return
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' opacity="{opacity}"' if opacity < 1 else ""
        self.add(
            f'<path d="{"".join(cmds)}" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linejoin="round" stroke-linecap="round"{d}{o}/>'
        )

    def rect(self, x, y, w, h, *, color, opacity=1.0, rx=0.0, title: str | None = None) -> None:
        o = f' opacity="{opacity}"' if opacity < 1 else ""
        r = f' rx="{rx}"' if rx else ""
        t = f"<title>{html.escape(title)}</title>" if title else ""
        self.add(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" '
            f'fill="{color}"{o}{r}>{t}</rect>'
        )

    def bar(self, x: float, width: float, top: float, bottom: float, *, color: str, title: str | None = None) -> None:
        """A vertical bar from ``bottom`` (pixel) up to ``top`` with a 2px rounded data end."""
        h = bottom - top
        if h <= 0:
            return
        r = min(2.0, width / 2, h)
        d = (
            f"M{x:.1f} {bottom:.1f}V{top + r:.1f}Q{x:.1f} {top:.1f} {x + r:.1f} {top:.1f}"
            f"H{x + width - r:.1f}Q{x + width:.1f} {top:.1f} {x + width:.1f} {top + r:.1f}V{bottom:.1f}Z"
        )
        t = f"<title>{html.escape(title)}</title>" if title else ""
        self.add(f'<path d="{d}" fill="{color}">{t}</path>')

    def dot(self, x, y, *, r=3.5, color, ring=SURFACE, ring_width=1.2, opacity=1.0, title: str | None = None) -> None:
        o = f' fill-opacity="{opacity}"' if opacity < 1 else ""
        s = f' stroke="{ring}" stroke-width="{ring_width}"' if ring else ""
        t = f"<title>{html.escape(title)}</title>" if title else ""
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}"{o}{s}>{t}</circle>')

    # ---- axes
    def y_axis(self, ticks: Sequence[float], y, fmt, *, label: str | None = None, grid: bool = True) -> None:
        for t in ticks:
            py = float(y(t))
            if grid:
                self.line(self.x0, py, self.x1, py, color=GRID, width=1)
            self.text(self.x0 - 8, py + 4.3, fmt(t), align="right")
        if label:
            self.text(16, (self.y0 + self.y1) / 2, label, size=FS_LABEL, rotate=-90)

    def x_axis(
        self,
        ticks: Sequence[float],
        x,
        labels: Sequence[str],
        *,
        label: str | None = None,
        grid: bool = False,
        rotate: float | None = None,
        second: Sequence[str] | None = None,
    ) -> None:
        """Ticks under the frame; ``second`` is an optional second label line (e.g. the weekday)."""
        self.line(self.x0, self.y0, self.x1, self.y0, color="#cfccc2", width=1)
        for i, (t, s) in enumerate(zip(ticks, labels, strict=True)):
            px = float(x(t))
            if grid:
                self.line(px, self.y1, px, self.y0, color=GRID, width=1)
            self.line(px, self.y0, px, self.y0 + 4, color="#cfccc2", width=1)
            if rotate is None:
                self.text(px, self.y0 + 18, s)
                if second is not None:
                    self.text(px, self.y0 + 33, second[i], color=MUTED)
            else:
                self.text(px + 3, self.y0 + 14, s, align="right", rotate=rotate)
        if label:
            self.text((self.x0 + self.x1) / 2, self.h - 8, label, size=FS_LABEL)

    def month_axis(self, days: Sequence[date], x) -> None:
        """A date axis: ticks at every Jalali month start, the month's name under the middle of the month (slanted)
        and, below, each Jalali year once, centred on its months, with a divider at 1 Farvardin."""
        self.line(self.x0, self.y0, self.x1, self.y0, color="#cfccc2", width=1)
        starts = [d for d in days if to_jalali(d)[2] == 1]
        for d in starts:
            px = float(x(d.toordinal()))
            self.line(px, self.y0, px, self.y0 + 4, color="#cfccc2", width=1)
        # a month is named under the middle of its visible part, and only if at least 10 of its days are shown
        ends = [d.toordinal() for d in starts[1:]] + [max(days).toordinal() + 1]
        shown = [(d, e) for d, e in zip(starts, ends, strict=True) if e - d.toordinal() >= 10]
        mids = [float(x((d.toordinal() + e) / 2)) for d, e in shown]
        ym = [to_jalali(d)[:2] for d, _ in shown]
        dividers = [float(x(d.toordinal())) for d, _ in shown]
        self._months_and_years(mids, ym, dividers)

    def month_categories(self, positions: Sequence[float], labels_en: Sequence[str]) -> None:
        """A category axis of months (``Azar 1403`` …): slanted month names, each year once underneath."""
        self.line(self.x0, self.y0, self.x1, self.y0, color="#cfccc2", width=1)
        ym = []
        for s in labels_en:
            name, year = s.split()
            ym.append((int(year), JALALI_MONTHS_EN.index(name) + 1))
        dividers = [(a + b) / 2 for a, b in zip([positions[0], *positions[:-1]], positions, strict=True)]
        self._months_and_years(list(positions), ym, dividers)

    def _months_and_years(self, pos: list[float], ym: list[tuple[int, int]], dividers: list[float]) -> None:
        for px, (_, m) in zip(pos, ym, strict=True):
            self.text(px + 4, self.y0 + 15, JALALI_MONTHS_FA[m - 1], align="right", rotate=-45)
        row = self.y0 + 66
        groups: list[list[int]] = []
        for i, (year, _) in enumerate(ym):
            if groups and ym[groups[-1][0]][0] == year:
                groups[-1].append(i)
            else:
                groups.append([i])
        for g in groups:
            self.text((pos[g[0]] + pos[g[-1]]) / 2, row, fa(ym[g[0]][0]), color=INK2, weight=600)
            if g[0] > 0:
                bx = dividers[g[0]]
                self.line(bx, self.y0 + 4, bx, row + 5, color="#cfccc2", width=1)

    # ---- output
    def svg(self, aria: str) -> str:
        defs = f"<defs>{''.join(self._defs)}</defs>" if self._defs else ""
        return (
            f'<svg class="plot" viewBox="0 0 {self.w:.0f} {self.h:.0f}" width="{self.w:.0f}" height="{self.h:.0f}" '
            f'role="img" aria-label="{html.escape(aria)}">{defs}{"".join(self._parts)}</svg>'
        )


def chart(plot: Plot, title: str, legend_html: str = "") -> str:
    """Title and legend (HTML) over the plot (SVG). On a phone the plot keeps its size and scrolls sideways."""
    head = f'<div class="chart-head"><div class="chart-title">{html.escape(title)}</div>{legend_html}</div>'
    return f'<div class="chart" style="--w:{plot.w:.0f}px">{head}<div class="plot-wrap">{plot.svg(title)}</div></div>'


# ---------------------------------------------------------------------------------------------- colour
def _rgb(hex_color: str) -> np.ndarray:
    return np.array([int(hex_color[i : i + 2], 16) for i in (1, 3, 5)], float)


def ramp(stops: Sequence[str], t: float) -> str:
    """Colour at ``t`` ∈ [0, 1] along evenly spaced stops."""
    t = min(max(float(t), 0.0), 1.0) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    c = _rgb(stops[i]) + (t - i) * (_rgb(stops[i + 1]) - _rgb(stops[i]))
    return "#" + "".join(f"{round(v):02x}" for v in c)


def gradient(gid: str, stops: Sequence[str], *, vertical: bool = True) -> str:
    """An SVG linear gradient from the first stop (bottom / left) to the last (top / right)."""
    coords = 'x1="0" y1="1" x2="0" y2="0"' if vertical else 'x1="0" y1="0" x2="1" y2="0"'
    marks = "".join(f'<stop offset="{i / (len(stops) - 1):.3f}" stop-color="{c}"/>' for i, c in enumerate(stops))
    return f'<linearGradient id="{gid}" {coords}>{marks}</linearGradient>'
