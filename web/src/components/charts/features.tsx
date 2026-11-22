"use client";

/**
 * Figures of the feature-engineering chapter. All numbers come from features.json — one real snapshot
 * row (a city and a check-in seen from the cutoff) recomputed step by step in
 * reporting/feature_explainer.py and asserted equal to what the model sees.
 */
import type { EChartsOption } from "echarts";
import { useState } from "react";
import { Segmented } from "@/components/charts/Panel";
import { EChart, useChartKit } from "@/components/EChart";
import type { FeaturesPayload } from "@/lib/data";
import { FEATURE_INFO, GROUP_FA, type FeatureGroup } from "@/lib/featureInfo";
import { compact, fa, faNum, isolate, jalaliOf, WEEKDAYS_FA } from "@/lib/format";

const int = (x: number) => Math.round(x).toLocaleString("en-US");
/** prose number: Persian digits and the Persian thousands separator */
const faInt = (x: number) => fa(int(x)).replace(/,/g, "٬");
const dec = (x: number, d = 3) => x.toFixed(d);
const shiftIso = (iso: string, days: number) => new Date(Date.parse(iso + "T00:00:00Z") + days * 864e5).toISOString().slice(0, 10);
const featureValue = (d: FeaturesPayload, name: string) => d.features.find((f) => f.name === name)?.value ?? NaN;

// ------------------------------------------------------------------------------------------------ timeline
const JDAY = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { day: "numeric", timeZone: "UTC" });
const JMONTH = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { month: "long", timeZone: "UTC" });
const MONO = "ui-monospace, Consolas, monospace";

/** The example's last three weeks on one time axis: which log days each "obs" window adds up. */
export function FeatureTimeline({ d }: { d: FeaturesPayload }) {
  const h = d.h;
  const LEADS = 20; // lead 20 … 0, left to right in time
  const x0 = 60;
  const step = 42;
  const x = (lead: number) => x0 + (LEADS - lead) * step;
  const known = new Map(d.booking.target.leads.map((l, i) => [l, d.booking.target.counts[i]]));
  const lastWeek = new Map(d.booking.previous.leads.map((l, i) => [l, d.booking.previous.counts[i]]));
  const leads = Array.from({ length: LEADS + 1 }, (_, i) => LEADS - i);
  const max = Math.max(...leads.map((l) => Math.max(known.get(l) ?? 0, lastWeek.get(l) ?? 0)));
  const top = 44;
  const base = 172;
  const barH = (v: number) => ((base - top - 6) * v) / max;
  const dayOf = (l: number) => new Date(Date.parse(d.checkin + "T00:00:00Z") - l * 864e5);
  const months: { lead: number; name: string }[] = [];
  for (const l of leads) {
    const name = JMONTH.format(dayOf(l));
    if (!months.length || months[months.length - 1].name !== name) months.push({ lead: l, name });
  }
  const brackets: { from: number; to: number; label: string; tone: string; open?: boolean }[] = [
    { from: LEADS, to: h, label: `O = obs = ${int(d.windows.obs)}   (lead ${h} … 59)`, tone: "var(--ink-2)", open: true },
    { from: h + 13, to: h + 7, label: `prev7 = ${int(d.windows.prev7)}`, tone: "var(--lapis)" },
    { from: h + 6, to: h, label: `obs7 = ${int(d.windows.obs7)}`, tone: "var(--turquoise)" },
    { from: h + 2, to: h, label: `obs3 = ${int(d.windows.obs3)}`, tone: "var(--turquoise)" },
    { from: h, to: h, label: `obs1 = ${int(d.windows.obs1)}`, tone: "var(--turquoise)" },
    { from: h - 1, to: 0, label: "R = ?   (lead 0 … " + (h - 1) + ")", tone: "var(--pomegranate)" },
  ];
  const originX = x(h) + step / 2;
  const right = x(0) + step / 2;
  return (
    <div className="overflow-x-auto" dir="ltr">
      <svg viewBox="0 0 960 400" className="h-auto w-full min-w-[600px]" role="img" aria-label="پنجره‌های زمانی ویژگی‌های گروه «آنچه ثبت شده»">
        <rect x={originX} y={top - 8} width={right - originX} height={base - top + 8} rx={6} style={{ fill: "var(--pomegranate)", opacity: 0.07 }} />
        {leads.map((l) => {
          const v = known.get(l);
          const cx = x(l);
          const ghost = lastWeek.get(l) ?? 0;
          return (
            <g key={l}>
              <title>{`${jalaliOf(shiftIso(d.checkin, -l))} (lead ${l}): ${v != null ? int(v) + " جست‌وجو" : "هنوز نیامده؛ هفته‌ی قبل " + int(ghost)}`}</title>
              {v != null ? (
                <rect x={cx - 14} y={base - barH(v)} width={28} height={barH(v)} rx={3} style={{ fill: "var(--turquoise)" }} />
              ) : (
                <rect
                  x={cx - 14}
                  y={base - barH(ghost)}
                  width={28}
                  height={barH(ghost)}
                  rx={3}
                  style={{ fill: "none", stroke: "var(--pomegranate)", strokeDasharray: "4 3", strokeWidth: 1.4 }}
                />
              )}
              <text x={cx} y={base + 17} textAnchor="middle" style={{ fill: "var(--ink-2)", fontSize: 12 }}>
                {JDAY.format(dayOf(l))}
              </text>
              <text x={cx} y={base + 49} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 11, fontFamily: MONO }}>
                {l}
              </text>
            </g>
          );
        })}
        {months.map((m) => (
          <text key={m.name} x={x(m.lead) - 14} y={base + 32} style={{ fill: "var(--muted)", fontSize: 11 }}>
            {m.name}
          </text>
        ))}
        <text x={x0 - 30} y={base + 49} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 11, fontFamily: MONO }}>
          lead
        </text>
        <line x1={originX} x2={originX} y1={20} y2={base + 56} style={{ stroke: "var(--saffron-bright)", strokeWidth: 2 }} />
        <text x={originX - 8} y={18} textAnchor="end" style={{ fill: "var(--saffron-bright)", fontSize: 13, fontWeight: 700 }}>
          {isolate(`پایان ${jalaliOf(d.origin)}: origin، امروز`)}
        </text>
        <text x={right - 4} y={top - 14} textAnchor="end" style={{ fill: "var(--pomegranate-text)", fontSize: 12 }}>
          {isolate("آینده: هنوز دیده نشده")}
        </text>
        <text x={x(0)} y={base + 72} textAnchor="middle" style={{ fill: "var(--ink)", fontSize: 12, fontWeight: 700 }}>
          {isolate(`ورود ${jalaliOf(d.checkin)}`)}
        </text>
        {brackets.map((b, i) => {
          const y = 270 + i * 22;
          const a = x(b.from) - 15;
          const z = x(b.to) + 15;
          return (
            <g key={b.label}>
              <line x1={a} x2={z} y1={y} y2={y} style={{ stroke: b.tone, strokeWidth: 2 }} />
              {b.open ? (
                <path d={`M ${a + 8} ${y - 5} L ${a} ${y} L ${a + 8} ${y + 5}`} style={{ fill: "none", stroke: b.tone, strokeWidth: 2 }} />
              ) : (
                <line x1={a} x2={a} y1={y - 5} y2={y + 5} style={{ stroke: b.tone, strokeWidth: 2 }} />
              )}
              <line x1={z} x2={z} y1={y - 5} y2={y + 5} style={{ stroke: b.tone, strokeWidth: 2 }} />
              <text
                x={b.from - b.to < 4 ? a - 8 : (a + z) / 2}
                y={b.from - b.to < 4 ? y + 4 : y - 5}
                textAnchor={b.from - b.to < 4 ? "end" : "middle"}
                style={{ fill: b.tone, fontSize: 12, fontFamily: MONO }}
              >
                {b.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ booking curve
/** Daily (or cumulative) searches by lead: this check-in, known up to the origin, and the same weekday a week earlier. */
export function BookingCurve({ d }: { d: FeaturesPayload }) {
  const { C, ax } = useChartKit();
  const [mode, setMode] = useState<"daily" | "cumulative">("cumulative");
  const leads = d.booking.previous.leads.slice().reverse(); // 59 … 0
  const prevByLead = new Map(d.booking.previous.leads.map((l, i) => [l, d.booking.previous.counts[i]]));
  const targetByLead = new Map(d.booking.target.leads.map((l, i) => [l, d.booking.target.counts[i]]));
  const cumulative = (m: Map<number, number>, l: number) => {
    let s = 0;
    for (const [k, v] of m) if (k >= l) s += v;
    return s;
  };
  const prev = leads.map((l) => (mode === "daily" ? prevByLead.get(l) ?? 0 : cumulative(prevByLead, l)));
  const target = leads.map((l) => (l < d.h ? null : mode === "daily" ? targetByLead.get(l) ?? 0 : cumulative(targetByLead, l)));
  const weekday = WEEKDAYS_FA[featureValue(d, "dow")];
  const prevName = `${weekday} هفته‌ی قبل، ${jalaliOf(d.booking.previous.checkin)} (کامل)`;
  const targetName = `${weekday} ${jalaliOf(d.checkin)} (تا origin)`;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: [targetName, prevName] },
    tooltip: {
      trigger: "axis",
      formatter: (raw: unknown) => {
        const ps = raw as { dataIndex: number; seriesName: string; value: number | null; marker: string }[];
        const l = leads[ps[0].dataIndex];
        const rows = ps.map((p) => `${p.marker}${p.seriesName}: <b>${p.value == null ? "هنوز نیامده" : int(p.value)}</b>`);
        return [`lead ${fa(l)} روز (${l === d.h ? "روز origin" : l < d.h ? "بعد از origin" : "قبل از origin"})`, ...rows].join("<br/>");
      },
    },
    grid: { left: 60, right: 16, top: 74, bottom: 46 },
    xAxis: { type: "category", data: leads.map(String), name: "lead: چند روز قبل از ورود", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        name: prevName,
        type: mode === "daily" ? "bar" : "line",
        symbol: "none",
        barGap: "-100%",
        itemStyle: { color: C.name === "dark" ? "rgba(106,120,230,0.45)" : "rgba(85,99,214,0.35)" },
        lineStyle: { color: C.lapis, width: 2 },
        areaStyle: mode === "cumulative" ? { color: C.name === "dark" ? "rgba(106,120,230,0.10)" : "rgba(85,99,214,0.08)" } : undefined,
        data: prev,
      },
      {
        name: targetName,
        type: mode === "daily" ? "bar" : "line",
        symbol: "none",
        barWidth: "55%",
        itemStyle: { color: C.turquoise },
        lineStyle: { color: C.turquoise, width: 3 },
        data: target,
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: C.highlight, width: 1.5 },
          label: { color: C.highlight, formatter: isolate("origin (۳۰ آبان)") },
          data: [{ xAxis: String(d.h) }],
        },
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(225,74,98,0.08)" : "rgba(214,58,82,0.06)" },
          label: { position: "insideBottom", distance: 8, color: C.pomegranate, fontSize: 11, formatter: isolate("R: هنوز نیامده") },
          data: [[{ xAxis: String(d.h - 1) }, { xAxis: "0" }]] as never,
        },
      },
    ],
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="نمایش" value={mode} onChange={setMode} options={[["cumulative", "تجمعی"], ["daily", "روزانه"]] as const} />
      <EChart option={option} height={340} ariaLabel="منحنی رزرو یک تاریخ ورود" />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ shrinkage
/** Completion curves of a city before and after shrinkage, next to its province and the country. */
export function ShrunkCurves({ d }: { d: FeaturesPayload }) {
  const { C, ax } = useChartKit();
  const [code, setCode] = useState(String(d.curves.cities[d.curves.cities.length - 1].code));
  const city = d.curves.cities.find((c) => String(c.code) === code) ?? d.curves.cities[0];
  const series = [
    { name: "کشور", data: d.curves.nat, color: C.muted, type: "dashed" as const, width: 1.6 },
    { name: `استان ${city.province_fa}`, data: city.prov, color: C.lapis, type: "solid" as const, width: 2 },
    { name: "خام: فقط داده‌ی شهر", data: city.raw, color: C.pomegranate, type: "dotted" as const, width: 2 },
    { name: "شهر بعد از shrinkage", data: city.shrunk, color: C.turquoise, type: "solid" as const, width: 3 },
  ];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: series.map((s) => s.name) },
    tooltip: { trigger: "axis", valueFormatter: (v) => (v == null ? "—" : dec(v as number)) },
    grid: { left: 48, right: 16, top: 64, bottom: 44 },
    xAxis: { type: "category", data: d.curves.h.map(String), name: "h: چند روز مانده", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", min: 0, max: 1, name: "F(h)", ...ax },
    series: series.map((s) => ({
      name: s.name,
      type: "line" as const,
      symbol: s.type === "dotted" ? "circle" : "none",
      symbolSize: 4,
      lineStyle: { color: s.color, type: s.type, width: s.width },
      itemStyle: { color: s.color },
      data: s.data,
    })),
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented
        label="شهر"
        value={code}
        onChange={setCode}
        options={d.curves.cities.map((c) => [String(c.code), c.name_fa] as const)}
      />
      <p className="text-sm text-ink-2">
        {city.name_fa} (استان {city.province_fa}): {faInt(city.searches)} جست‌وجو در {fa(d.curve_window)} روز، پس وزن داده‌ی
        خودش <bdi dir="ltr">w = {dec(city.weight, 2)}</bdi> است و منحنی استان {faNum(1 - city.weight, 2)} وزن می‌گیرد.
      </p>
      <EChart option={option} height={340} ariaLabel="منحنی تکمیل قبل و بعد از shrinkage" />
    </div>
  );
}

/** Weight of a city's own data, w = n / (n + κ), against its volume; every city is a dot. */
export function ShrinkageWeight({ d }: { d: FeaturesPayload }) {
  const { C, ax } = useChartKit();
  const k = d.kappa;
  const examples = new Set(d.curves.cities.map((c) => c.code));
  const pts = d.shrinkage.filter((s) => s.searches > 0);
  const curve = Array.from({ length: 80 }, (_, i) => {
    const n = 10 ** (0 + (i / 79) * 7);
    return [n, n / (n + k)];
  });
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const { data, seriesIndex } = p as { data: [number, number, string?]; seriesIndex: number };
        return seriesIndex === 0
          ? `n = ${int(data[0])} → w = ${dec(data[1], 2)}`
          : `${data[2]}<br/>${int(data[0])} جست‌وجو در ${fa(d.curve_window)} روز<br/>w = ${dec(data[1], 3)}`;
      },
    },
    grid: { left: 52, right: 24, top: 20, bottom: 50 },
    xAxis: { type: "log", min: 1, max: 1e7, name: "n: جست‌وجوهای شهر در پنجره (لگاریتمی)", nameLocation: "middle", nameGap: 30, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    yAxis: { type: "value", min: 0, max: 1, name: "w", ...ax },
    series: [
      {
        type: "line",
        symbol: "none",
        lineStyle: { color: C.ink2, width: 1.5 },
        data: curve,
        markPoint: {
          symbol: "circle",
          symbolSize: 8,
          itemStyle: { color: C.highlight },
          label: { show: true, position: "right", color: C.highlight, formatter: isolate(`κ = ${fa(k)} ← w = ۰٫۵`) },
          data: [{ name: "kappa", coord: [k, 0.5] }],
        },
      },
      {
        type: "scatter",
        symbolSize: (v: unknown[]) => (examples.has(Number(v[3])) ? 11 : 6),
        itemStyle: { color: C.lapis, opacity: 0.55 },
        data: pts.map((s) => [s.searches, s.weight, s.name_fa, s.code]),
        label: {
          show: true,
          position: "left",
          distance: 8,
          color: C.ink,
          fontSize: 12,
          formatter: (p) => (examples.has(Number((p.data as unknown[])[3])) ? String((p.data as unknown[])[2]) : ""),
        },
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="وزن داده‌ی هر شهر در shrinkage" />;
}

/** National completion curve of each check-in weekday relative to all days (the weekday adjustment). */
export function WeekdayAdjust({ d }: { d: FeaturesPayload }) {
  const { C, ax } = useChartKit();
  const r = d.weekday.ratio;
  const mean = d.weekday.h.map((_, j) => {
    const v = [0, 1, 2, 3].map((k) => r[k][j]).filter((x): x is number => x != null);
    return v.reduce((s, x) => s + x, 0) / v.length;
  });
  const series = [
    { name: "پنجشنبه", data: r[5], color: C.pomegranate, width: 3 },
    { name: "جمعه", data: r[6], color: C.saffron, width: 2 },
    { name: "چهارشنبه", data: r[4], color: C.lapis, width: 2 },
    { name: "شنبه تا سه‌شنبه (میانگین)", data: mean, color: C.muted, width: 2 },
  ];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: series.map((s) => s.name) },
    tooltip: { trigger: "axis", valueFormatter: (v) => (v == null ? "—" : `× ${dec(v as number)}`) },
    grid: { left: 48, right: 16, top: 64, bottom: 44 },
    xAxis: { type: "category", data: d.weekday.h.map(String), name: "h: چند روز مانده", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", min: 0.6, max: 1.3, name: "ضریب تعدیل", ...ax },
    series: series.map((s, i) => ({
      name: s.name,
      type: "line" as const,
      symbol: "none",
      lineStyle: { color: s.color, width: s.width },
      itemStyle: { color: s.color },
      data: s.data,
      markLine:
        i === 0
          ? { silent: true, symbol: "none", lineStyle: { color: C.ink2, type: "dashed" }, label: { position: "insideEndTop", color: C.ink2, formatter: isolate("بدون تعدیل (۱)") }, data: [{ yAxis: 1 }] }
          : undefined,
    })),
  };
  return <EChart option={option} height={320} ariaLabel="ضریب تعدیل روز هفته" />;
}

// ------------------------------------------------------------------------------------------------ additive pickup
/** The four most recent same-weekday check-ins complete at the origin, split into "known at h" and "came later". */
export function SameWeekdayBars({ d }: { d: FeaturesPayload }) {
  const { C, ax } = useChartKit();
  const past = [...d.same_weekday].reverse(); // oldest first
  const meanRem = past.reduce((s, p) => s + p.remaining, 0) / past.length;
  const labels = [...past.map((p) => jalaliOf(p.checkin)), `${jalaliOf(d.checkin)} (هدف)`];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: [`تا ${fa(d.h)} روز قبل ثبت شده بود`, "بعداً آمد (R)", "برآورد R: میانگین چهار هفته"] },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } }, valueFormatter: (v) => (v == null ? "—" : int(v as number)) },
    grid: { left: 60, right: 16, top: 70, bottom: 36 },
    xAxis: { type: "category", data: labels, ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2 } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        name: `تا ${fa(d.h)} روز قبل ثبت شده بود`,
        type: "bar",
        stack: "s",
        barWidth: "48%",
        itemStyle: { color: C.turquoise },
        data: [...past.map((p) => p.final - p.remaining), d.windows.obs],
      },
      { name: "بعداً آمد (R)", type: "bar", stack: "s", itemStyle: { color: C.pomegranate, borderRadius: [3, 3, 0, 0] }, data: [...past.map((p) => p.remaining), null] },
      {
        name: "برآورد R: میانگین چهار هفته",
        type: "bar",
        stack: "s",
        itemStyle: { color: C.bandFill, borderColor: C.pomegranate, borderType: "dashed", borderWidth: 1.5, borderRadius: [3, 3, 0, 0] },
        label: { show: true, position: "top", color: C.ink, fontSize: 11, formatter: (p) => (p.value ? int(p.value as number) : "") },
        data: [...past.map(() => null), meanRem],
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="چهار تاریخ ورود هم‌روز اخیر برای pickup جمعی" />;
}

// ------------------------------------------------------------------------------------------------ calendar
const CAL_ROWS: { key: string; kind: "flag" | "count" | "dow" }[] = [
  { key: "dow", kind: "dow" },
  { key: "is_holiday", kind: "flag" },
  { key: "is_off", kind: "flag" },
  { key: "next_day_off", kind: "flag" },
  { key: "prev_day_off", kind: "flag" },
  { key: "off_next3", kind: "count" },
  { key: "is_bridge", kind: "flag" },
  { key: "days_to_holiday", kind: "count" },
  { key: "days_since_holiday", kind: "count" },
  { key: "is_yalda", kind: "flag" },
];

/** Calendar features for every night of the target month (the example's night is outlined). */
export function CalendarStrip({ d }: { d: FeaturesPayload }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-separate border-spacing-0.5 text-center text-[11px]">
        <thead>
          <tr>
            <th className="sticky right-0 bg-panel px-2 text-start font-medium text-muted">ویژگی</th>
            {d.calendar.map((r) => (
              <th key={String(r.date)} className={`num px-0.5 font-medium ${r.date === d.checkin ? "text-saffron-bright" : "text-muted"}`}>
                {Number(String(r.jalali).slice(-2))}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {CAL_ROWS.map((row) => (
            <tr key={row.key}>
              <th className="sticky right-0 whitespace-nowrap bg-panel px-2 text-start font-normal">
                <span className="ltr font-mono text-ink">{row.key}</span>
              </th>
              {d.calendar.map((r) => {
                const v = Number(r[row.key]);
                const mark = r.date === d.checkin ? "outline outline-2 outline-[var(--saffron-bright)]" : "";
                if (row.kind === "flag")
                  return (
                    <td key={String(r.date)} className={`rounded ${mark} ${v ? "bg-pomegranate text-white" : "bg-panel-2/60 text-muted"}`}>
                      {v ? "۱" : "۰"}
                    </td>
                  );
                if (row.kind === "dow")
                  return (
                    <td key={String(r.date)} className={`rounded bg-panel-2/60 ${mark} ${v === 5 ? "font-bold text-ink" : "text-ink-2"}`}>
                      {WEEKDAYS_FA[v].slice(0, 1)}
                    </td>
                  );
                return (
                  <td key={String(r.date)} className={`rounded bg-panel-2/60 text-ink-2 ${mark}`}>
                    {fa(v)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ worked examples
type Row = { name: string; calc: string };

function exampleRows(d: FeaturesPayload, group: FeatureGroup): Row[] {
  const w = d.windows;
  const b = int(d.base);
  const cv = d.curve;
  const s = d.season;
  const m = d.market;
  const mult = w.obs / cv.curve_f;
  const sw = d.same_weekday;
  switch (group) {
    case "observed":
      return [
        { name: "h", calc: `t − o = ${d.checkin} − ${d.origin}` },
        { name: "base", calc: `mean(y of the last 28 complete check-ins) + 1` },
        { name: "obs_rel", calc: `O / base = ${int(w.obs)} / ${b}` },
        { name: "obs1_rel", calc: `${int(w.obs1)} / ${b}` },
        { name: "obs3_rel", calc: `${int(w.obs3)} / ${b}` },
        { name: "obs7_rel", calc: `${int(w.obs7)} / ${b}` },
        { name: "obs_prev7_rel", calc: `${int(w.prev7)} / ${b}` },
        { name: "obs_accel", calc: `(${int(w.obs7)} + 1) / (${int(w.prev7)} + 1)` },
        { name: "log_base", calc: `ln(${b})` },
      ];
    case "curve":
      return [
        { name: "F_city (raw)", calc: `${int(cv.num)} / ${int(cv.den)} = ${dec(cv.f_city_raw)}` },
        { name: "F_city (shrunk)", calc: `(${int(cv.num)} + ${d.kappa} × ${dec(cv.f_prov)}) / (${int(cv.den)} + ${d.kappa}) = ${dec(cv.f_city)}` },
        { name: "adj (day of week)", calc: `F_nat,Thu(${d.h}) / F_nat(${d.h}) = ${dec(cv.f_dow)} / ${dec(cv.f_nat)} = ${dec(cv.adj)}` },
        { name: "curve_f", calc: `${dec(cv.f_city)} × ${dec(cv.adj)}` },
        { name: "curve_nat", calc: `F_nat,Thu(${d.h})` },
        { name: "pickup_mult_rel", calc: `(O / F) / base = (${int(w.obs)} / ${dec(cv.curve_f)}) / ${b} = ${int(mult)} / ${b}` },
        { name: "pickup_rem_rel", calc: `(O / F − O) / base = (${int(mult)} − ${int(w.obs)}) / ${b}` },
      ];
    case "additive":
      return [
        { name: "add_rem_rel", calc: `mean(${sw.map((x) => int(x.remaining)).join(", ")}) / ${b}` },
        { name: "lvl_dow_rel", calc: `mean(${sw.map((x) => int(x.final)).join(", ")}) / ${b}` },
      ];
    case "level":
      return [
        { name: "lvl7_rel", calc: `${int(d.level.lvl7)} / ${b}` },
        { name: "trend_28_56", calc: `(${int(d.level.lvl28)} + 1) / (${int(d.level.prev28)} + 1)` },
        { name: "zero_share28", calc: `${d.level.zero_days} / 28` },
      ];
    case "season":
      return [
        { name: "season_ratio", calc: `mean(${s.ly_days.map((x) => int(x.y)).join(", ")}) / lvl_ly = ${int(s.y_ly)} / ${int(s.lvl_ly)}` },
        { name: "obs_ly_rel", calc: `${int(s.obs_ly)} / ${int(s.lvl_ly)}` },
        { name: "growth_city", calc: `(${int(s.sum_now)} + ${s.kappa} × ${dec(s.g_nat)}) / (${int(s.sum_ly)} + ${s.kappa})` },
        { name: "growth_nat", calc: `Σ now / Σ last year (28 days, all cities)` },
        { name: "pace_nat", calc: `${int(s.nat_obs)} / ${int(s.nat_obs_ly)}` },
        { name: "yoy_fc_rel", calc: `${int(s.y_ly)} × ${dec(s.g_city)} / ${b}` },
      ];
    case "market":
      return [
        { name: "nat_obs_rel", calc: `${int(m.nat_obs)} / ${int(m.nat_base)}` },
        { name: "prov_obs_rel", calc: `${int(m.prov_obs)} / ${int(m.prov_base)}` },
        { name: "city_vs_prov", calc: `(${dec(w.obs / d.base)} + 0.01) / (${dec(m.prov_obs / m.prov_base)} + 0.01)` },
      ];
    case "calendar":
      return ["dow", "jalali_month", "jalali_day", "is_holiday", "is_off", "next_day_off", "prev_day_off", "off_next3", "is_bridge", "days_to_holiday", "days_since_holiday", "is_yalda", "is_nowruz", "origin_dow"].map((name) => ({ name, calc: "" }));
    case "static":
      return ["province", "lat", "lon", "city_id"].map((name) => ({ name, calc: "" }));
  }
}

/** Steps on the way to a feature: not model inputs themselves, shown muted in the table. */
const INTERMEDIATE_MEANING: Record<string, string> = {
  base: "سطح معمول شهر: میانگین ۲۸ شب ورودِ کامل اخیر + ۱",
  "F_city (raw)": "منحنی خام شهر در این افق، فقط از داده‌ی خودش",
  "F_city (shrunk)": "همان منحنی بعد از shrinkage به سمت استان",
  "adj (day of week)": "ضریب روز هفته: منحنی ملیِ این روز هفته ÷ منحنی ملیِ همه‌ی روزها",
};

const INTERMEDIATE: Record<string, (d: FeaturesPayload) => number> = {
  base: (d) => d.base,
  "F_city (raw)": (d) => d.curve.f_city_raw,
  "F_city (shrunk)": (d) => d.curve.f_city,
  "adj (day of week)": (d) => d.curve.adj,
};

/** The example row of one feature group: each feature with the arithmetic that produced it. */
export function WorkedExample({ d, group }: { d: FeaturesPayload; group: FeatureGroup }) {
  const rows = exampleRows(d, group);
  return (
    <div className="overflow-x-auto">
      <p className="mb-2 text-sm text-ink-2">
        {d.city.name_fa}، شب ورود {jalaliOf(d.checkin)}، از دید پایان {jalaliOf(d.origin)} ({fa(d.h)} روز مانده).
        {rows.some((r) => INTERMEDIATE[r.name]) ? " ردیف‌های کم‌رنگ قدم‌های میانی‌اند، نه ورودی مدل." : null}
      </p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-hairline text-muted">
            <th className="py-2 text-start font-medium">ویژگی</th>
            <th className="py-2 text-start font-medium">یعنی</th>
            {rows.some((r) => r.calc) ? <th className="py-2 text-left font-medium">از کجا آمد</th> : null}
            <th className="py-2 text-left font-medium">مقدار</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const value = INTERMEDIATE[r.name] ? INTERMEDIATE[r.name](d) : featureValue(d, r.name);
            const info = FEATURE_INFO[r.name];
            const isInter = Boolean(INTERMEDIATE[r.name]);
            return (
              <tr key={r.name} className={`border-b border-hairline/60 align-top ${isInter ? "text-muted" : ""}`}>
                <td className="ltr whitespace-nowrap py-2 pl-3 font-mono text-[13px] text-ink">{r.name}</td>
                <td className="py-2 pl-3 text-ink-2">{info?.meaning ?? INTERMEDIATE_MEANING[r.name] ?? ""}</td>
                {rows.some((x) => x.calc) ? <td className="ltr py-2 pl-3 text-left font-mono text-[12px] text-muted">{r.calc}</td> : null}
                <td className="num whitespace-nowrap py-2 text-left font-mono text-[13px] text-ink">
                  {Number.isInteger(value) && Math.abs(value) > 1000 ? int(value) : Number.isInteger(value) ? value : dec(value)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** All model features in one table: group, meaning, where the name comes from, and the example's value. */
export function FeatureTable({ d }: { d: FeaturesPayload }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-sm">
        <thead>
          <tr className="border-b border-hairline text-muted">
            <th className="py-2 text-start font-medium">ویژگی</th>
            <th className="py-2 text-start font-medium">گروه</th>
            <th className="py-2 text-start font-medium">یعنی</th>
            <th className="py-2 text-left font-medium">اسمش از</th>
            <th className="py-2 text-left font-medium">مقدار در مثال</th>
          </tr>
        </thead>
        <tbody>
          {d.features.map((f) => {
            const info = FEATURE_INFO[f.name];
            return (
              <tr key={f.name} className="border-b border-hairline/60 align-top">
                <td className="ltr whitespace-nowrap py-1.5 pl-3 font-mono text-[13px] text-ink">{f.name}</td>
                <td className="whitespace-nowrap py-1.5 pl-3 text-muted">{info ? GROUP_FA[info.group] : "—"}</td>
                <td className="py-1.5 pl-3 text-ink-2">{info?.meaning ?? "—"}</td>
                <td className="ltr whitespace-nowrap py-1.5 pl-3 text-left text-[12px] text-muted">{info?.name ?? ""}</td>
                <td className="num whitespace-nowrap py-1.5 text-left font-mono text-[13px] text-ink">
                  {Number.isInteger(f.value) ? f.value : dec(f.value)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ estimates
/** The simple estimates the feature groups imply for the example, next to the model's final forecast. */
export function EstimatesChart({ d }: { d: FeaturesPayload }) {
  const { C, ax } = useChartKit();
  const b = d.base;
  const rows: { label: string; value: number; color: string; note: string }[] = [
    { label: "O: ثبت‌شده تا امروز", value: d.windows.obs, color: C.turquoise, note: "obs" },
    { label: "pickup ضربی (O ÷ F)", value: featureValue(d, "pickup_mult_rel") * b, color: C.lapis, note: "pickup_mult_rel × base" },
    { label: "pickup جمعی (O + R)", value: d.windows.obs + featureValue(d, "add_rem_rel") * b, color: C.lapis, note: "obs + add_rem_rel × base" },
    { label: "چهار هفته‌ی هم‌روز", value: featureValue(d, "lvl_dow_rel") * b, color: C.lapis, note: "lvl_dow_rel × base" },
    { label: "پارسال × رشد", value: featureValue(d, "yoy_fc_rel") * b, color: C.lapis, note: "yoy_fc_rel × base" },
    { label: "پیش‌بینی نهایی مدل", value: d.forecast, color: C.highlight, note: "results.csv" },
  ];
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const { dataIndex } = p as { dataIndex: number };
        const r = rows[dataIndex];
        return `${r.label}<br/><b>${int(r.value)}</b> جست‌وجو<br/><span style="direction:ltr;display:inline-block">${r.note}</span>`;
      },
    },
    grid: { left: 20, right: 70, top: 8, bottom: 28, containLabel: true },
    xAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    yAxis: { type: "category", inverse: true, data: rows.map((r) => isolate(r.label)), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 12 } },
    series: [
      {
        type: "bar",
        barWidth: "56%",
        data: rows.map((r) => ({ value: r.value, itemStyle: { color: r.color, borderRadius: [0, 4, 4, 0] } })),
        label: { show: true, position: "right", color: C.ink, fontSize: 12, formatter: (p) => int(p.value as number) },
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="برآوردهای ساده در کنار پیش‌بینی نهایی مدل" />;
}
