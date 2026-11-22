"use client";

import type { CustomSeriesRenderItemAPI, CustomSeriesRenderItemParams, EChartsOption } from "echarts";
import { EChart, useChartKit } from "@/components/EChart";
import Link from "next/link";
import type { DailyRow, Overview, PaceByH, ProvinceRow, Triangulation } from "@/lib/data";
import { compact, fa, faPct, isolate, pct, signedPct, WEEKDAYS_FA } from "@/lib/format";

/** "+39٪" with Persian digits, for labels inside Persian text. */
const faSigned = (x: number) => `${x >= 0 ? "+" : "−"}${faPct(Math.abs(x), 0)}`;
import { FINAL, modelColor, modelName } from "@/lib/models";

const azarDay = (d: DailyRow) => Number(d.jalali.slice(-2));
const special = (d: DailyRow) => (d.is_holiday ? "تعطیل رسمی" : d.jalali.endsWith("/30") ? "شب یلدا" : null);

/** The signature chart: 30 nights of Azar, each split into "already logged" and "still to come". */
export function AzarNights({ daily, height = 420 }: { daily: DailyRow[]; height?: number }) {
  const { C, ax } = useChartKit();
  const option: EChartsOption = {
    grid: { left: 52, right: 16, top: 44, bottom: 56 },
    legend: { top: 0, right: 0, data: ["ثبت‌شده تا ۳۰ آبان", "باقی‌مانده (پیش‌بینی)", "بازه‌ی P10–P90", "آذر ۱۴۰۳ (همان روز هفته)"] },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (params: unknown) => {
        const i = (params as { dataIndex: number }[])[0].dataIndex;
        const d = daily[i];
        const tag = special(d);
        return `<div style="font-weight:700;margin-bottom:4px">${fa(azarDay(d))} آذر · ${WEEKDAYS_FA[d.dow]}${
          tag ? ` <span style="color:${C.highlight}">(${tag})</span>` : ""
        }</div>
        <div>پیش‌بینی کل: <b>${compact(d.y_hat)}</b></div>
        <div style="color:${C.turquoise}">ثبت‌شده: ${compact(d.obs)} (${fa(Math.round((100 * d.obs) / d.y_hat))}٪)</div>
        <div style="color:${C.pomegranate}">باقی‌مانده: ${compact(d.y_hat - d.obs)}</div>
        <div style="color:${C.muted}">بازه: ${compact(d.band_lo)} تا ${compact(d.band_hi)}</div>
        <div style="color:${C.lapis}">آذر ۱۴۰۳: ${compact(d.y_last_year)}</div>`;
      },
    },
    xAxis: {
      type: "category",
      data: daily.map((d) => d.checkin),
      ...ax,
      splitLine: { show: false },
      axisLabel: {
        color: C.muted,
        fontSize: 11,
        interval: 0,
        formatter: (_: string, i: number) => {
          const d = daily[i];
          const wd = `{wd|${WEEKDAYS_FA[d.dow].slice(0, 1)}}`;
          if (special(d)) return `{hi|${azarDay(d)}}\n${wd}`;
          return d.dow === 5 ? `{th|${azarDay(d)}}\n${wd}` : `${azarDay(d)}\n${wd}`;
        },
        rich: {
          hi: { color: C.highlight, fontWeight: 700 },
          th: { color: C.ink, fontWeight: 600 },
          wd: { color: C.muted, fontSize: 10, lineHeight: 16 },
        },
      },
    },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        name: "ثبت‌شده تا ۳۰ آبان",
        type: "bar",
        stack: "y",
        barWidth: "62%",
        itemStyle: { color: C.turquoise, borderRadius: [0, 0, 3, 3] },
        data: daily.map((d) => d.obs),
      },
      {
        name: "باقی‌مانده (پیش‌بینی)",
        type: "bar",
        stack: "y",
        itemStyle: { color: C.pomegranate, borderRadius: [3, 3, 0, 0] },
        data: daily.map((d) => Math.max(d.y_hat - d.obs, 0)),
        markPoint: {
          symbol: "pin",
          symbolSize: 0,
          label: { color: C.highlight, fontSize: 11, fontWeight: 700, offset: [0, -14] },
          data: daily
            .map((d, i) => (special(d) ? { name: special(d)!, coord: [i, d.band_hi], value: special(d)! } : null))
            .filter(Boolean) as { name: string; coord: [number, number]; value: string }[],
        },
      },
      {
        name: "بازه‌ی P10–P90",
        type: "custom",
        z: 5,
        itemStyle: { color: C.ink2 },
        renderItem: (_: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI) => {
          const i = api.value(0) as number;
          const lo = api.coord([i, api.value(1)]);
          const hi = api.coord([i, api.value(2)]);
          const w = 5;
          const style = { stroke: C.ink2, lineWidth: 1.2, opacity: 0.85 };
          return {
            type: "group",
            children: [
              { type: "line", shape: { x1: lo[0], y1: lo[1], x2: hi[0], y2: hi[1] }, style },
              { type: "line", shape: { x1: hi[0] - w, y1: hi[1], x2: hi[0] + w, y2: hi[1] }, style },
              { type: "line", shape: { x1: lo[0] - w, y1: lo[1], x2: lo[0] + w, y2: lo[1] }, style },
            ],
          };
        },
        encode: { x: 0, y: [1, 2] },
        data: daily.map((d, i) => [i, d.band_lo, d.band_hi]),
      },
      {
        name: "آذر ۱۴۰۳ (همان روز هفته)",
        type: "line",
        symbol: "circle",
        symbolSize: 6,
        lineStyle: { color: C.lapis, width: 2 },
        itemStyle: { color: C.lapis, borderColor: C.panel, borderWidth: 2 },
        data: daily.map((d) => d.y_last_year),
      },
    ],
  };
  return <EChart option={option} height={height} ariaLabel="پیش‌بینی تقاضای ملی برای هر روز آذر ۱۴۰۴" />;
}

/** How much of each night is already on the books: 100 % bars for a few Azar days. */
export function ObservedSplit({ daily }: { daily: DailyRow[] }) {
  const { C, ax } = useChartKit();
  const rows = daily.filter((d) => [1, 4, 8, 15, 22, 30].includes(azarDay(d)));
  const share = rows.map((d) => d.obs / d.y_hat);
  const option: EChartsOption = {
    grid: { left: 92, right: 24, top: 30, bottom: 28 },
    legend: { top: 0, right: 0, data: ["ثبت‌شده تا ۳۰ آبان (O)", "هنوز نیامده (R̂)"] },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (p: unknown) => {
        const i = (p as { dataIndex: number }[])[0].dataIndex;
        const d = rows[i];
        return `<b>${fa(azarDay(d))} آذر</b> (h = ${fa(d.h)})<br/>ثبت‌شده: ${compact(d.obs)} (${faPct(share[i], 0)})<br/>پیش‌بینی باقی‌مانده: ${compact(d.y_hat - d.obs)}`;
      },
    },
    xAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: {
      type: "category",
      inverse: true,
      data: rows.map((d) => `${fa(azarDay(d))} آذر`),
      ...ax,
      splitLine: { show: false },
      axisLabel: { color: C.ink2, fontSize: 12 },
    },
    series: [
      {
        name: "ثبت‌شده تا ۳۰ آبان (O)",
        type: "bar",
        stack: "s",
        barWidth: 16,
        itemStyle: { color: C.turquoise },
        label: { show: true, position: "insideLeft", color: "#fff", fontSize: 11, formatter: (p) => pct(p.value as number, 0) },
        data: share,
      },
      {
        name: "هنوز نیامده (R̂)",
        type: "bar",
        stack: "s",
        itemStyle: { color: C.pomegranate, borderRadius: [0, 3, 3, 0] },
        data: share.map((s) => 1 - s),
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="سهم ثبت‌شده و پیش‌بینی‌شده برای چند روز آذر" />;
}

export function ProvinceBars({ provinces }: { provinces: ProvinceRow[] }) {
  const { C, ax } = useChartKit();
  const rows = [...provinces].reverse();
  const option: EChartsOption = {
    grid: { left: 96, right: 70, top: 28, bottom: 24 },
    legend: { top: 0, right: 0, data: ["آذر ۱۴۰۴ (پیش‌بینی)", "آذر ۱۴۰۳ (واقعی)"] },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (params: unknown) => {
        const p = rows[(params as { dataIndex: number }[])[0].dataIndex];
        return `<b>${p.province_fa}</b><br/>پیش‌بینی: ${compact(p.forecast)}<br/>آذر ۱۴۰۳: ${compact(p.azar_1403)}<br/>تغییر: ${signedPct(p.yoy)}<br/>سهم از کل: ${pct(p.share, 0)}`;
      },
    },
    xAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    yAxis: { type: "category", data: rows.map((p) => p.province_fa), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 12 } },
    series: [
      { name: "آذر ۱۴۰۳ (واقعی)", type: "bar", barGap: "18%", barWidth: 9, itemStyle: { color: C.lapis, borderRadius: [0, 3, 3, 0] }, data: rows.map((p) => p.azar_1403) },
      {
        name: "آذر ۱۴۰۴ (پیش‌بینی)",
        type: "bar",
        barWidth: 9,
        itemStyle: { color: C.pomegranate, borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: "right", color: C.ink2, fontSize: 11, formatter: (p) => signedPct(rows[p.dataIndex].yoy) },
        data: rows.map((p) => p.forecast),
      },
    ],
  };
  return <EChart option={option} height={340} ariaLabel="پیش‌بینی آذر ۱۴۰۴ به تفکیک استان در برابر آذر ۱۴۰۳" />;
}

/** Pace per Azar day: O at the cutoff this year vs last year at the same horizon. */
export function PaceByDay({ rows }: { rows: PaceByH[] }) {
  const { C, ax } = useChartKit();
  const block = (a: number, b: number) => {
    const r = rows.filter((x) => x.h >= a && x.h <= b);
    return r.reduce((s, x) => s + x.obs_1404, 0) / r.reduce((s, x) => s + x.obs_1403, 0) - 1;
  };
  const blocks: [number, number][] = [[1, 4], [5, 14], [15, 30]];
  const option: EChartsOption = {
    grid: { left: 52, right: 16, top: 40, bottom: 44 },
    legend: { top: 0, right: 0, data: ["آذر ۱۴۰۴ (۳۰ آبان ۱۴۰۴)", "آذر ۱۴۰۳ (۳۰ آبان ۱۴۰۳)"] },
    tooltip: {
      trigger: "axis",
      formatter: (p: unknown) => {
        const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${fa(r.h)} آذر</b> (h = ${fa(r.h)})<br/>O ۱۴۰۴: ${compact(r.obs_1404)}<br/>O ۱۴۰۳: ${compact(r.obs_1403)}<br/>pace: <b>${signedPct(r.ratio - 1)}</b>`;
      },
    },
    xAxis: { type: "category", data: rows.map((r) => String(r.h)), name: "روز آذر (= افق h)", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        name: "آذر ۱۴۰۴ (۳۰ آبان ۱۴۰۴)",
        type: "bar",
        barGap: "10%",
        barWidth: "38%",
        itemStyle: { color: C.turquoise, borderRadius: [3, 3, 0, 0] },
        data: rows.map((r) => r.obs_1404),
        markArea: {
          silent: true,
          itemStyle: { color: "transparent" },
          label: { color: C.highlight, fontSize: 11, fontWeight: 700, position: "insideTop" },
          data: blocks.map(([a, b]) => [
            { xAxis: String(a), name: isolate(`روز ${fa(a)}–${fa(b)}: ${faSigned(block(a, b))}`) },
            { xAxis: String(b) },
          ]) as never,
        },
      },
      { name: "آذر ۱۴۰۳ (۳۰ آبان ۱۴۰۳)", type: "bar", barWidth: "38%", itemStyle: { color: C.lapis, borderRadius: [3, 3, 0, 0] }, data: rows.map((r) => r.obs_1403) },
    ],
  };
  return <EChart option={option} height={340} ariaLabel="جست‌وجوهای ثبت‌شده‌ی هر روز آذر در cutoff، امسال و پارسال" />;
}

/** Azar-1404 total from every method at the real cutoff, with its hold-out track record. */
export function TriangulationChart({ rows }: { rows: Triangulation }) {
  const { C, ax } = useChartKit();
  const data = rows.filter((r) => r.model !== "observed_only").sort((a, b) => a.total - b.total);
  const finalTotal = rows.find((r) => r.model === FINAL)?.total ?? 0;
  const maxClassic = Math.max(...data.filter((r) => r.model !== FINAL).map((r) => r.total));
  const option: EChartsOption = {
    grid: { left: 150, right: 120, top: 16, bottom: 30 },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (p: unknown) => {
        const r = data[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${modelName(r.model)}</b><br/>کل آذر ۱۴۰۴: ${compact(r.total)}<br/>WAPE hold-out: ${pct(r.wape_holdout)}<br/>bias hold-out: ${signedPct(r.bias_holdout, 1)}`;
      },
    },
    xAxis: { type: "value", min: 7e6, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 1) } },
    yAxis: { type: "category", data: data.map((r) => modelName(r.model)), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 12 } },
    series: [
      {
        type: "bar",
        barWidth: 14,
        data: data.map((r) => ({ value: r.total, itemStyle: { color: modelColor(C, r.model), borderRadius: [0, 4, 4, 0] } })),
        label: {
          show: true,
          position: "right",
          color: C.ink2,
          fontSize: 11,
          formatter: (p) => `${compact(p.value as number)} · WAPE ${pct(data[p.dataIndex].wape_holdout)}`,
        },
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(242,181,70,0.08)" : "rgba(154,95,0,0.07)" },
          label: { show: true, position: "insideBottom", color: C.highlight, fontSize: 11, formatter: "دامنه‌ی محتمل" },
          data: [[{ xAxis: finalTotal }, { xAxis: maxClassic }]] as never,
        },
      },
    ],
  };
  return <EChart option={option} height={260} ariaLabel="کل آذر ۱۴۰۴ از هر روش در همان cutoff" />;
}

/** The cities with the largest forecast: forecast, already logged, last Azar and the yearly change. */
export function TopCities({ cities }: { cities: Overview["top_cities"] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-sm">
        <thead>
          <tr className="border-b border-hairline text-muted">
            <th className="py-2 text-start font-medium">شهر</th>
            <th className="py-2 text-start font-medium">استان</th>
            <th className="py-2 text-left font-medium">پیش‌بینی آذر ۱۴۰۴</th>
            <th className="py-2 text-left font-medium">ثبت‌شده تا ۳۰ آبان</th>
            <th className="py-2 text-left font-medium">آذر ۱۴۰۳</th>
            <th className="py-2 text-left font-medium">تغییر سالانه</th>
          </tr>
        </thead>
        <tbody>
          {cities.map((c) => (
            <tr key={c.city_code} className="border-b border-hairline/60">
              <td className="py-2 text-ink">
                <Link href={`/cities/?c=${c.city_code}`} className="hover:text-saffron-bright">
                  {c.name_fa}
                </Link>
              </td>
              <td className="py-2 text-ink-2">{c.province_fa}</td>
              <td className="num py-2 text-left text-ink">{compact(c.forecast)}</td>
              <td className="num py-2 text-left text-ink-2">
                {compact(c.observed)} <span className="text-muted">({pct(c.observed / c.forecast, 0)})</span>
              </td>
              <td className="num py-2 text-left text-ink-2">{compact(c.azar_1403)}</td>
              <td className={`num py-2 text-left ${c.yoy == null ? "text-muted" : c.yoy >= 0 ? "text-turquoise-text" : "text-pomegranate-text"}`}>
                {signedPct(c.yoy)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
