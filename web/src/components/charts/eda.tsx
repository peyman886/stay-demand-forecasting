"use client";

import type { EChartsOption } from "echarts";
import { useMemo, useState } from "react";
import { EChart, useChartKit } from "@/components/EChart";
import type { Eda, TriangleGrid } from "@/lib/data";
import { compact, fa, faPct, isolate, jalaliMonthOf, jalaliOf, monthFa, pct } from "@/lib/format";
import { seriesOf } from "@/lib/theme";

const WEEK = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];
const PROVINCES_FA: Record<string, string> = {
  Tehran: "تهران", Mazandaran: "مازندران", Gilan: "گیلان", Hormozgan: "هرمزگان",
  "Razavi Khorasan": "خراسان رضوی", Alborz: "البرز", Isfahan: "اصفهان", All: "کل کشور",
};

/** Cumulative Azar demand already logged, by days before 1 Azar, for three years. */
export function PaceChart({ pace }: { pace: Eda["pace"] }) {
  const { C, ax } = useChartKit();
  const years = [1402, 1403, 1404];
  const byYear = years.map((y) => pace.filter((p) => p.year === y).sort((a, b) => b.days_before - a.days_before));
  // same meaning as on every other chart: last year = lapis, this year's logged searches = turquoise
  const colors = [C.saffron, C.lapis, C.turquoise];
  const option: EChartsOption = {
    legend: { data: years.map((y) => `آذر ${fa(y)}`), right: 0 },
    tooltip: { trigger: "axis", valueFormatter: (v) => compact(v as number) },
    grid: { left: 56, right: 16, top: 36, bottom: 48 },
    xAxis: { type: "category", data: byYear[2].map((p) => `${p.days_before}`), name: "روز مانده به ۱ آذر", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: byYear.map((rows, i) => ({
      name: `آذر ${fa(years[i])}`,
      type: "line" as const,
      symbol: "none",
      lineStyle: { width: i === 2 ? 3 : 2, color: colors[i] },
      itemStyle: { color: colors[i] },
      data: byYear[2].map((p) => rows.find((r) => r.days_before === p.days_before)?.observed ?? null),
    })),
  };
  return <EChart option={option} height={340} ariaLabel="pace آذر در سه سال" />;
}

/** Share of searches by lead time (last 365 days). */
export function LeadChart({ lead }: { lead: Eda["lead_profile"] }) {
  const { C, ax } = useChartKit();
  const option: EChartsOption = {
    tooltip: {
      trigger: "axis",
      formatter: (p: unknown) => {
        const i = (p as { dataIndex: number }[])[0].dataIndex;
        return `lead ${fa(lead[i].lead)} روز<br/>سهم: ${pct(lead[i].share_last_365)}<br/>تجمعی: ${pct(lead[i].cum_last_365, 0)}`;
      },
    },
    grid: { left: 48, right: 16, top: 36, bottom: 48 },
    xAxis: { type: "category", data: lead.map((l) => String(l.lead)), name: "lead time (روز)", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      {
        type: "bar",
        barWidth: "70%",
        itemStyle: { color: C.turquoise, borderRadius: [2, 2, 0, 0] },
        data: lead.map((l) => l.share_last_365),
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: C.highlight, type: "solid" },
          label: { color: C.highlight, formatter: (p) => String(p.name) },
          // the 7- and 14-day lines are close: drop the middle label one line so they never overlap
          data: [7, 14, 30].map((k) => ({
            xAxis: String(k),
            name: isolate(`${faPct(lead[k - 1].cum_last_365, 0)} تا ${fa(k)} روز`),
            label: { offset: [0, k === 14 ? 16 : 0] },
          })),
        },
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="توزیع lead time" />;
}

/** Mean searches per check-in day for each Jalali month (Azar highlighted). */
export function MonthlyChart({ monthly }: { monthly: Eda["monthly"] }) {
  const { C, ax } = useChartKit();
  const rows = monthly.filter((m) => m.days >= 28);
  const option: EChartsOption = {
    tooltip: { trigger: "axis", valueFormatter: (v) => compact(v as number) },
    grid: { left: 56, right: 16, top: 30, bottom: 70 },
    xAxis: { type: "category", data: rows.map((m) => monthFa(m.jalali_month)), ...ax, axisLabel: { ...ax.axisLabel, rotate: 45, fontSize: 10 }, splitLine: { show: false } },
    yAxis: { type: "value", name: "جست‌وجو در هر روز ورود", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        type: "bar",
        barWidth: "62%",
        data: rows.map((m) => ({
          value: m.y_per_day,
          itemStyle: { color: m.jalali_month.startsWith("Azar") ? C.pomegranate : C.lapis, borderRadius: [3, 3, 0, 0] },
        })),
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="فصلی بودن ماهانه" />;
}

/** Completion curves: share of final demand already observed h days ahead, for a few telling months. */
export function CompletionCurves({ completion }: { completion: Eda["completion"] }) {
  const { C, ax } = useChartKit();
  const picks = ["Azar 1402", "Azar 1403", "Farvardin 1404", "Tir 1404", "Aban 1404"].filter((m) => completion.months.includes(m));
  const colors = seriesOf(C);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: picks.map(monthFa) },
    tooltip: { trigger: "axis", valueFormatter: (v) => pct(v as number, 0) },
    grid: { left: 52, right: 16, top: 50, bottom: 48 },
    xAxis: { type: "category", data: Array.from({ length: 30 }, (_, i) => String(i + 1)), name: "h روز قبل از ورود", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: picks.map((m, i) => ({
      name: monthFa(m),
      type: "line" as const,
      symbol: "none",
      smooth: 0.2,
      lineStyle: { width: m.startsWith("Azar") ? 3 : 1.8, color: colors[i], type: m === "Tir 1404" ? ("dashed" as const) : ("solid" as const) },
      itemStyle: { color: colors[i] },
      data: Array.from({ length: 30 }, (_, h) => completion.rows.find((r) => r.month === m && r.h === h + 1)?.share_observed ?? null),
    })),
  };
  return <EChart option={option} height={340} ariaLabel="منحنی تکمیل چند ماه" />;
}

/** Heatmap: share observed h days ahead, for every check-in month. */
export function CompletionHeatmap({ completion }: { completion: Eda["completion"] }) {
  const { C, ax } = useChartKit();
  const months = completion.months;
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const v = (p as { value: [number, number, number] }).value;
        return `${monthFa(months[v[1]])} · h=${v[0] + 1}<br/>دیده‌شده: <b>${pct(v[2], 0)}</b>`;
      },
    },
    grid: { left: 120, right: 70, top: 10, bottom: 40 },
    xAxis: { type: "category", data: Array.from({ length: 30 }, (_, i) => String(i + 1)), name: "h (روز قبل از ورود)", nameLocation: "middle", nameGap: 26, ...ax, splitLine: { show: false } },
    yAxis: { type: "category", data: months.map(monthFa), ...ax, axisLabel: { ...ax.axisLabel, fontSize: 10 }, splitLine: { show: false } },
    visualMap: { min: 0, max: 1, calculable: false, orient: "vertical", right: 0, top: "middle", itemHeight: 140, text: ["100%", "0%"], inRange: { color: C.seq }, textStyle: { color: C.muted } },
    series: [{ type: "heatmap", data: completion.rows.map((r) => [r.h - 1, months.indexOf(r.month), r.share_observed]), itemStyle: { borderColor: C.panel, borderWidth: 1 } }],
  };
  return <EChart option={option} height={560} ariaLabel="heatmap منحنی تکمیل" />;
}

/**
 * The search triangle (check-in × lead) with an "origin" slider: cells logged after the origin are
 * greyed out — exactly what AsOfView hides from the features. Below the diagonal for check-ins after
 * the origin is R (still to come); above it is O (already on the books).
 */
export function SearchTriangle({ grid, initialBack = 30 }: { grid: TriangleGrid; initialBack?: number }) {
  const { C, ax } = useChartKit();
  const n = grid.dates.length;
  const [origin, setOrigin] = useState(Math.max(0, n - 1 - initialBack));
  const maxLog = useMemo(() => Math.log1p(Math.max(...grid.values.flat())), [grid]);

  const { known, hidden, oSum, rSum } = useMemo(() => {
    const known: [number, number, number][] = [];
    const hidden: [number, number, number][] = [];
    let oSum = 0;
    let rSum = 0;
    for (let lead = 0; lead < grid.values.length; lead++) {
      for (let i = 0; i < n; i++) {
        const v = grid.values[lead][i];
        const cell: [number, number, number] = [i, lead, Math.log1p(v)];
        if (i - lead <= origin) known.push(cell);
        else hidden.push(cell);
        if (i > origin) {
          if (i - lead <= origin) oSum += v;
          else rSum += v;
        }
      }
    }
    return { known, hidden, oSum, rSum };
  }, [grid, origin, n]);

  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const { value, seriesIndex } = p as { value: [number, number, number]; seriesIndex: number };
        return `ورود ${jalaliOf(grid.dates[value[0]])}<br/>lead ${fa(value[1])} روز<br/>${compact(Math.expm1(value[2]))} جست‌وجو${
          seriesIndex === 1 ? `<br/><span style="color:${C.pomegranate}">بعد از origin ثبت شده (برای مدل نامرئی)</span>` : ""
        }`;
      },
    },
    grid: { left: 50, right: 20, top: 16, bottom: 50 },
    xAxis: { type: "category", data: grid.dates, ...ax, splitLine: { show: false }, axisLabel: { ...ax.axisLabel, fontSize: 10, formatter: (v: string) => jalaliOf(v) } },
    yAxis: { type: "category", data: Array.from({ length: grid.values.length }, (_, i) => String(i)), name: "lead", ...ax, splitLine: { show: false } },
    visualMap: [
      { min: 0, max: maxLog, show: false, seriesIndex: 0, inRange: { color: [C.panel2, ...C.seq.slice(2), C.highlight] } },
      // cells logged after the origin: a faint pomegranate wash that keeps the structure readable
      {
        min: 0,
        max: maxLog,
        show: false,
        seriesIndex: 1,
        inRange: { color: C.name === "dark" ? ["rgba(225,74,98,0.04)", "rgba(225,74,98,0.32)"] : ["rgba(214,58,82,0.03)", "rgba(214,58,82,0.26)"] },
      },
    ],
    series: [
      { type: "heatmap", data: known, progressive: 0, animation: false },
      { type: "heatmap", data: hidden, progressive: 0, animation: false },
      {
        type: "line",
        silent: true,
        symbol: "none",
        lineStyle: { color: C.ink, width: 1.5, type: "dashed" },
        data: [
          [origin, 0],
          [Math.min(origin + grid.values.length - 1, n - 1), Math.min(grid.values.length - 1, n - 1 - origin)],
        ],
      },
    ],
  };
  const total = oSum + rSum;
  return (
    <div className="flex flex-col gap-3">
      <EChart option={option} height={420} renderer="canvas" ariaLabel="مثلث جست‌وجو: تاریخ ورود در برابر lead، با origin متحرک" />
      <div className="flex flex-col gap-2 rounded-2xl border border-hairline bg-panel-2/50 p-3 sm:flex-row sm:items-center sm:gap-4">
        <label className="flex flex-1 items-center gap-3 text-sm text-ink-2">
          <span className="shrink-0">origin:</span>
          <input
            type="range"
            min={0}
            max={n - 1}
            value={origin}
            onChange={(e) => setOrigin(Number(e.target.value))}
            className="w-full accent-[var(--saffron)]"
            dir="ltr"
            aria-label="روز origin"
          />
          <span className="w-24 shrink-0 font-medium text-ink">{jalaliOf(grid.dates[origin])}</span>
        </label>
        <div className="text-sm text-muted">
          برای ورودهای بعد از origin: <span className="text-turquoise-text">O = {faPct(total ? oSum / total : 0, 0)}</span> ·{" "}
          <span className="text-pomegranate-text">R = {faPct(total ? rSum / total : 0, 0)}</span>
        </div>
      </div>
    </div>
  );
}

/** Check-in weekday relative to the weekly mean, per province. */
export function WeekdayProvince({ weekday }: { weekday: Eda["weekday"] }) {
  const { C, ax } = useChartKit();
  const provinces = [...new Set(weekday.map((w) => w.province))];
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const v = (p as { value: [number, number, number] }).value;
        return `${PROVINCES_FA[provinces[v[1]]] ?? provinces[v[1]]} · ${WEEK[v[0]]}<br/>${v[2].toFixed(2)}× میانگین هفته`;
      },
    },
    // right-to-left: Saturday on the right, province names on the right
    grid: { left: 70, right: 100, top: 10, bottom: 30 },
    xAxis: { type: "category", inverse: true, data: WEEK, ...ax, splitLine: { show: false } },
    yAxis: { type: "category", position: "right", data: provinces.map((p) => PROVINCES_FA[p] ?? p), ...ax, splitLine: { show: false } },
    visualMap: { min: 0.6, max: 1.6, orient: "vertical", left: 0, top: "middle", itemHeight: 120, text: ["1.6×", "0.6×"], inRange: { color: [C.lapis, C.divergingMid, C.pomegranate] }, textStyle: { color: C.muted } },
    series: [
      {
        type: "heatmap",
        data: weekday.map((w) => [w.dow, provinces.indexOf(w.province), w.ratio]),
        label: { show: true, color: C.ink, fontSize: 10, formatter: (p) => (p.value as number[])[2].toFixed(2) },
        itemStyle: { borderColor: C.panel, borderWidth: 2, borderRadius: 4 },
      },
    ],
  };
  return <EChart option={option} height={340} ariaLabel="اثر روز هفته به تفکیک استان" />;
}

/** Cumulative share of searches by city rank. */
export function ConcentrationChart({ concentration }: { concentration: Eda["concentration"] }) {
  const { C, ax } = useChartKit();
  const option: EChartsOption = {
    tooltip: {
      trigger: "axis",
      formatter: (p: unknown) => {
        const c = concentration[(p as { dataIndex: number }[])[0].dataIndex];
        return `${fa(c.rank)}. ${c.name_fa}<br/>سهم: ${pct(c.share)}<br/>تجمعی: ${pct(c.cum_share, 0)}`;
      },
    },
    grid: { left: 48, right: 16, top: 20, bottom: 48 },
    xAxis: { type: "category", data: concentration.map((c) => String(c.rank)), name: "رتبه‌ی شهر", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      {
        type: "line",
        symbol: "none",
        areaStyle: { color: C.name === "dark" ? "rgba(28,154,142,0.15)" : "rgba(15,143,130,0.12)" },
        lineStyle: { color: C.turquoise, width: 2 },
        data: concentration.map((c) => c.cum_share),
        markPoint: {
          symbol: "circle",
          symbolSize: 8,
          itemStyle: { color: C.turquoise, borderColor: C.panel, borderWidth: 2 },
          label: { show: true, position: "right", color: C.ink, fontSize: 11, formatter: (p) => String(p.name) },
          data: [10, 50].map((k) => ({ name: isolate(`${fa(k)} شهر اول: ${faPct(concentration[k - 1].cum_share, 0)}`), coord: [k - 1, concentration[k - 1].cum_share] })),
        },
      },
    ],
  };
  return <EChart option={option} height={340} ariaLabel="منحنی تمرکز تقاضا" />;
}

/** Daily searches on the log-date axis with flagged anomalies (war, outage). */
export function LogActivity({ act }: { act: Eda["log_activity"] }) {
  const { C, ax } = useChartKit();
  const option: EChartsOption = {
    tooltip: {
      trigger: "axis",
      formatter: (p: unknown) => {
        const a = act[(p as { dataIndex: number }[])[0].dataIndex];
        return `${jalaliOf(a.log_date, true)}<br/>${compact(a.searches)} جست‌وجو${a.anomaly ? " · روز غیرعادی" : ""}`;
      },
    },
    grid: { left: 52, right: 16, top: 20, bottom: 40 },
    dataZoom: [{ type: "inside" }],
    xAxis: { type: "category", data: act.map((a) => a.log_date), ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: string) => jalaliMonthOf(v) }, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      { name: "جست‌وجو در روز", type: "line", symbol: "none", lineStyle: { color: C.lapis, width: 1.3 }, itemStyle: { color: C.lapis }, data: act.map((a) => a.searches) },
      {
        name: "روز غیرعادی",
        type: "scatter",
        symbolSize: 8,
        itemStyle: { color: C.pomegranate, borderColor: C.panel, borderWidth: 1.5 },
        data: act.map((a) => (a.anomaly ? a.searches : null)),
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="جست‌وجوی روزانه و روزهای غیرعادی" />;
}

/** The DataValidator's checks as a checklist. */
export function ValidationList({ rows }: { rows: Eda["validation"] }) {
  return (
    <ul className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
      {rows.map((r) => (
        <li key={r.check} className="flex items-start gap-2 border-b border-hairline/60 py-1.5">
          <span aria-hidden className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full text-[11px] text-white ${r.ok ? "bg-turquoise" : "bg-pomegranate"}`}>
            {r.ok ? "✓" : "!"}
          </span>
          <span className="min-w-0">
            <span className="ltr block text-ink">{r.check}</span>
            <span className="ltr block text-xs text-muted">{r.detail}</span>
          </span>
          <span className="sr-only">{r.ok ? "قبول" : "رد"}</span>
        </li>
      ))}
    </ul>
  );
}
