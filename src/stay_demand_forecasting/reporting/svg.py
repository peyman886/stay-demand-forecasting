"""Small inline-SVG charts for the second technical report (``report_v2``).

Every chart is plain SVG markup with CSS classes instead of colours, so the page's light and dark themes (and print)
restyle it: ``s1`` … ``s5`` are the categorical series slots, ``base`` the neutral "already known" fill, ``band`` the
interval, ``ink`` the reference line. Text is Persian, so labels are set right-to-left (``direction: rtl`` on the
``fa`` class) and the y axis sits on the right; time still runs left to right. Every mark carries a ``<title>`` for a
native hover tooltip, and callers format numbers (Persian digits) before they get here.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from markupsafe import Markup, escape

W = 720  # viewBox width; the figure scales to its container
Fmt = Callable[[float], str]


@dataclass(frozen=True)
class Series:
    name: str
    values: Sequence[float | None]
    cls: str  # css class: s1 … s5, base, ink, …
    dashed: bool = False


def _t(x: float, y: float, s: str, anchor: str = "right", cls: str = "", size: float | None = None) -> str:
    """Persian text. ``anchor`` names the text's edge that sits at ``x``: "right" (the text runs leftwards from x),
    "left" (it runs rightwards) or "middle". With ``direction: rtl`` SVG's ``start`` is the right edge."""
    svg_anchor = {"right": "start", "left": "end", "middle": "middle"}[anchor]
    style = f' style="font-size:{size}px"' if size else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{svg_anchor}" class="fa {cls}"{style}>{escape(s)}</text>'


def _title(s: str) -> str:
    return f"<title>{escape(s)}</title>"


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    mag = 10 ** len(str(int(v))) / 10
    for step in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if step * mag >= v:
            return step * mag
    return 10 * mag


def _frame(height: int, label: str, body: list[str]) -> Markup:
    return Markup(
        f'<svg viewBox="0 0 {W} {height}" role="img" aria-label="{escape(label)}" class="chart" '
        f'preserveAspectRatio="xMidYMid meet">' + "".join(body) + "</svg>"
    )


def _legend(items: Sequence[tuple[str, str, str]], y: float = 14) -> list[str]:
    """Swatches from the right edge: (name, css class, shape: box | line | dot)."""
    out, x = [], W - 8
    for name, cls, shape in items:
        if shape == "line":
            out.append(f'<line x1="{x - 18}" y1="{y - 4}" x2="{x}" y2="{y - 4}" class="ln {cls}"/>')
        elif shape == "dot":
            out.append(f'<circle cx="{x - 6}" cy="{y - 4}" r="4" class="dot {cls}"/>')
        else:
            out.append(f'<rect x="{x - 14}" y="{y - 11}" width="14" height="14" rx="3" class="{cls}"/>')
        out.append(_t(x - 24, y, name, "right", "legend"))
        x -= 34 + 7.2 * len(name)
    return out


def _y_axis(top: float, bottom: float, left: float, right: float, vmax: float, fmt: Fmt, ticks: int = 4) -> list[str]:
    out = []
    for i in range(ticks + 1):
        v = vmax * i / ticks
        y = bottom - (bottom - top) * i / ticks
        out.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" class="grid{" zero" if i == 0 else ""}"/>'
        )
        out.append(_t(right + 6, y + 4, fmt(v), "left", "tick"))
    return out


# ---------------------------------------------------------------------------- stacked columns (the hero chart)
def stacked_columns(
    labels: Sequence[str],
    sublabels: Sequence[str],
    layers: Sequence[Series],
    fmt: Fmt,
    *,
    band: tuple[Sequence[float], Sequence[float]] | None = None,
    reference: Series | None = None,
    strong: set[int] = frozenset(),
    marked: set[int] = frozenset(),
    tips: Sequence[str] | None = None,
    height: int = 330,
    label: str = "",
    legend: Sequence[tuple[str, str, str]] = (),
) -> Markup:
    """One column per x, layers stacked bottom-up; ``band`` draws a lo–hi whisker per column; ``reference`` dots;
    ``strong`` x labels are bold (e.g. Thursdays), ``marked`` get a dot under the label (holidays)."""
    n = len(labels)
    top, bottom, left, right = 34, height - 46, 8, W - 58
    totals = [sum((s.values[i] or 0) for s in layers) for i in range(n)]
    cands = totals + (list(band[1]) if band else []) + ([v or 0 for v in reference.values] if reference else [])
    vmax = _nice_max(max(cands))
    step = (right - left) / n
    bw = step * 0.68
    y = lambda v: bottom - (bottom - top) * v / vmax  # noqa: E731
    out = _legend(legend) + _y_axis(top, bottom, left, right, vmax, fmt)
    for i in range(n):
        x0 = left + i * step + (step - bw) / 2
        acc = 0.0
        group = [f"<g>{_title(tips[i]) if tips else ''}"]
        for s in layers:
            v = s.values[i] or 0
            if v <= 0:
                continue
            y1, y0 = y(acc + v), y(acc)
            r = 3 if s is layers[-1] or acc + v >= totals[i] else 0
            group.append(
                f'<rect x="{x0:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{y0 - y1:.1f}" rx="{r}" class="{s.cls}"/>'
            )
            acc += v
        if band:
            lo, hi = y(band[0][i]), y(band[1][i])
            cx = x0 + bw / 2
            group.append(
                f'<line x1="{cx:.1f}" y1="{hi:.1f}" x2="{cx:.1f}" y2="{lo:.1f}" class="whisker"/>'
                f'<line x1="{cx - 4:.1f}" y1="{hi:.1f}" x2="{cx + 4:.1f}" y2="{hi:.1f}" class="whisker"/>'
            )
        if reference and reference.values[i] is not None:
            cy = y(reference.values[i])
            group.append(f'<circle cx="{x0 + bw / 2:.1f}" cy="{cy:.1f}" r="3.2" class="dot {reference.cls}"/>')
        group.append("</g>")
        out.extend(group)
        cx = left + i * step + step / 2
        out.append(_t(cx, bottom + 16, labels[i], "middle", "tick strong" if i in strong else "tick"))
        out.append(_t(cx, bottom + 30, sublabels[i], "middle", "tick sub strong" if i in strong else "tick sub"))
        if i in marked:
            out.append(f'<circle cx="{cx:.1f}" cy="{bottom + 39:.1f}" r="2.6" class="mark"/>')
    return _frame(height, label, out)


# ---------------------------------------------------------------------------- lines
def lines(
    x: Sequence[float],
    series: Sequence[Series],
    fmt: Fmt,
    *,
    x_ticks: Sequence[tuple[float, str]],
    band: tuple[Sequence[float], Sequence[float], str] | None = None,
    shade: Sequence[tuple[float, float, str]] = (),
    vmax: float | None = None,
    markers: bool = False,
    height: int = 280,
    label: str = "",
    legend: Sequence[tuple[str, str, str]] = (),
) -> Markup:
    """Multi-series line chart; ``band`` = (lo, hi, css class) shaded area; ``shade`` = x ranges with a caption."""
    top, bottom, left, right = 34, height - 30, 8, W - 58
    vals = [v for s in series for v in s.values if v is not None] + (list(band[1]) if band else [])
    vmax = vmax or _nice_max(max(vals))
    x0, x1 = min(x), max(x)
    px = lambda v: left + (right - left) * (v - x0) / ((x1 - x0) or 1)  # noqa: E731
    py = lambda v: bottom - (bottom - top) * v / vmax  # noqa: E731
    out = _legend(legend)
    for a, b, cap in shade:
        out.append(
            f'<rect x="{px(a):.1f}" y="{top}" width="{px(b) - px(a):.1f}" height="{bottom - top}" class="shade"/>'
        )
        if cap:
            out.append(_t((px(a) + px(b)) / 2, top + 13, cap, "middle", "tick shade-cap"))
    out += _y_axis(top, bottom, left, right, vmax, fmt)
    if band:
        lo, hi, cls = band
        pts = [f"{px(a):.1f},{py(b):.1f}" for a, b in zip(x, hi, strict=True)]
        pts += [f"{px(a):.1f},{py(b):.1f}" for a, b in reversed(list(zip(x, lo, strict=True)))]
        out.append(f'<polygon points="{" ".join(pts)}" class="{cls}"/>')
    for s in series:
        pts = [(px(a), py(b), a, b) for a, b in zip(x, s.values, strict=True) if b is not None]
        d = " ".join(f"{'M' if i == 0 else 'L'}{p[0]:.1f},{p[1]:.1f}" for i, p in enumerate(pts))
        out.append(f'<path d="{d}" class="ln {s.cls}{" dashed" if s.dashed else ""}">{_title(s.name)}</path>')
        if markers:
            for xx, yy, _, b in pts:
                tip = _title(f"{s.name}: {fmt(b)}")
                out.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="3.4" class="dot {s.cls}">{tip}</circle>')
    for v, lab in x_ticks:
        out.append(_t(px(v), bottom + 18, lab, "middle", "tick"))
    return _frame(height, label, out)


# ---------------------------------------------------------------------------- horizontal bars (right to left)
@dataclass(frozen=True)
class Bar:
    label: str
    value: float
    cls: str
    text: str  # value label, already formatted
    note: str = ""  # small text after the value


def hbars(
    bars: Sequence[Bar], *, vmax: float | None = None, label_w: int = 190, row: int = 30, label: str = ""
) -> Markup:
    """One bar per row, labels on the right and bars growing leftwards (reading order for Persian)."""
    height = 14 + row * len(bars)
    right = W - label_w
    left = 120
    vmax = vmax or max(b.value for b in bars) or 1
    out = []
    for i, b in enumerate(bars):
        y = 8 + i * row
        w = (right - left) * max(b.value, 0) / vmax
        out.append(f"<g>{_title(f'{b.label}: {b.text}')}")
        bar_w, bar_h = max(w, 1.5), row - 12
        out.append(
            f'<rect x="{right - w:.1f}" y="{y + 4}" width="{bar_w:.1f}" height="{bar_h}" rx="3" class="{b.cls}"/>'
        )
        out.append(_t(W - 6, y + row / 2 + 3, b.label, "right", "cat"))
        out.append(_t(right - w - 6, y + row / 2 + 3, b.text, "right", "val"))
        if b.note:
            out.append(_t(right - w - 12 - 7 * len(b.text), y + row / 2 + 3, b.note, "right", "tick"))
        out.append("</g>")
    return _frame(height, label, out)


# ---------------------------------------------------------------------------- grouped columns
def columns(
    labels: Sequence[str],
    series: Sequence[Series],
    fmt: Fmt,
    *,
    value_labels: bool = True,
    vmax: float | None = None,
    height: int = 260,
    label: str = "",
    legend: Sequence[tuple[str, str, str]] = (),
    colors: Sequence[str] | None = None,
) -> Markup:
    """Grouped vertical bars; with a single series ``colors`` can colour each bar (e.g. by year)."""
    n, k = len(labels), len(series)
    top, bottom, left, right = 34 if legend else 14, height - 34, 8, W - 58
    vmax = vmax or _nice_max(max(v or 0 for s in series for v in s.values))
    step = (right - left) / n
    gap = 2
    bw = min(26.0, (step * 0.78 - gap * (k - 1)) / k)
    py = lambda v: bottom - (bottom - top) * v / vmax  # noqa: E731
    out = _legend(legend) + _y_axis(top, bottom, left, right, vmax, fmt)
    for i in range(n):
        gx = left + i * step + (step - (bw * k + gap * (k - 1))) / 2
        for j, s in enumerate(series):
            v = s.values[i]
            if v is None:
                continue
            x = gx + j * (bw + gap)
            cls = colors[i] if colors and k == 1 else s.cls
            out.append(
                f'<rect x="{x:.1f}" y="{py(v):.1f}" width="{bw:.1f}" height="{bottom - py(v):.1f}" rx="2.5" '
                f'class="{cls}">{_title(f"{labels[i]} · {s.name}: {fmt(v)}")}</rect>'
            )
            if value_labels:
                out.append(_t(x + bw / 2, py(v) - 5, fmt(v), "middle", "val small"))
        out.append(_t(left + i * step + step / 2, bottom + 18, labels[i], "middle", "tick"))
    return _frame(height, label, out)


# ---------------------------------------------------------------------------- backtest timeline
def fold_timeline(folds: Sequence[tuple[str, str]], *, label: str = "") -> Markup:
    """Twelve monthly folds in time order, each a block coloured by its role (tuning, hold-out, war)."""
    n = len(folds)
    gap, left, right = 6, 8, W - 8
    bw = (right - left - gap * (n - 1)) / n
    out = []
    for i, (name, role) in enumerate(folds):
        x = left + i * (bw + gap)
        out.append(
            f'<g>{_title(name)}<rect x="{x:.1f}" y="8" width="{bw:.1f}" height="44" rx="6" class="fold {role}"/>'
        )
        month, year = name.rsplit(" ", 1)
        out.append(_t(x + bw / 2, 28, month, "middle", "fold-t"))
        out.append(_t(x + bw / 2, 44, year, "middle", "fold-t sub"))
        out.append("</g>")
    return _frame(60, label, out)
