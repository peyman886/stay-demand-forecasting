"use client";

import type { CustomSeriesRenderItemAPI, CustomSeriesRenderItemParams, EChartsOption } from "echarts";
import { axis, EChart } from "@/components/EChart";
import type { DailyRow } from "@/lib/data";
import { COLORS, compact, fa, WEEKDAYS_FA } from "@/lib/format";

/** The signature chart: 30 nights of Azar, each split into "already logged" and "still to come". */
export function AzarNights({ daily, height = 420 }: { daily: DailyRow[]; height?: number }) {
  const days = daily.map((d) => Number(d.jalali.slice(-2)));
  const special = (d: DailyRow) =>
    d.is_holiday ? "تعطیل رسمی" : d.jalali.endsWith("/30") ? "شب یلدا" : null;

  const option: EChartsOption = {
    grid: { left: 52, right: 16, top: 44, bottom: 56 },
    legend: {
      top: 0,
      right: 0,
      data: ["ثبت‌شده تا ۳۰ آبان", "باقی‌مانده (پیش‌بینی)", "بازه‌ی P10–P90", "آذر ۱۴۰۳ (همان روز هفته)"],
    },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,0.04)" } },
      formatter: (params: unknown) => {
        const p = (params as { dataIndex: number }[])[0];
        const d = daily[p.dataIndex];
        const tag = special(d);
        return `<div style="font-weight:700;margin-bottom:4px">${fa(days[p.dataIndex])} آذر · ${WEEKDAYS_FA[d.dow]}${
          tag ? ` <span style="color:${COLORS.saffronBright}">(${tag})</span>` : ""
        }</div>
        <div>پیش‌بینی کل: <b>${compact(d.y_hat)}</b></div>
        <div style="color:${COLORS.turquoise}">ثبت‌شده: ${compact(d.obs)} (${Math.round((100 * d.obs) / d.y_hat)}٪)</div>
        <div style="color:${COLORS.pomegranate}">باقی‌مانده: ${compact(d.y_hat - d.obs)}</div>
        <div style="color:${COLORS.muted}">بازه: ${compact(d.band_lo)} تا ${compact(d.band_hi)}</div>
        <div style="color:${COLORS.lapis}">آذر ۱۴۰۳: ${compact(d.y_last_year)}</div>`;
      },
    },
    xAxis: {
      type: "category",
      data: daily.map((d) => d.checkin),
      ...axis,
      splitLine: { show: false },
      axisLabel: {
        color: COLORS.muted,
        fontSize: 11,
        interval: 0,
        formatter: (_: string, i: number) => {
          const d = daily[i];
          const label = `${days[i]}`;
          if (special(d)) return `{hi|${label}}\n{wd|${WEEKDAYS_FA[d.dow].slice(0, 1)}}`;
          return d.dow === 5 ? `{th|${label}}\n{wd|${WEEKDAYS_FA[d.dow].slice(0, 1)}}` : `${label}\n{wd|${WEEKDAYS_FA[d.dow].slice(0, 1)}}`;
        },
        rich: {
          hi: { color: COLORS.saffronBright, fontWeight: 700 },
          th: { color: COLORS.ink, fontWeight: 600 },
          wd: { color: COLORS.muted, fontSize: 10, lineHeight: 16 },
        },
      },
    },
    yAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        name: "ثبت‌شده تا ۳۰ آبان",
        type: "bar",
        stack: "y",
        barWidth: "62%",
        itemStyle: { color: COLORS.turquoise, borderRadius: [0, 0, 3, 3] },
        data: daily.map((d) => d.obs),
      },
      {
        name: "باقی‌مانده (پیش‌بینی)",
        type: "bar",
        stack: "y",
        itemStyle: { color: COLORS.pomegranate, borderRadius: [3, 3, 0, 0] },
        data: daily.map((d) => Math.max(d.y_hat - d.obs, 0)),
        markPoint: {
          symbol: "pin",
          symbolSize: 0,
          label: { color: COLORS.saffronBright, fontSize: 11, fontWeight: 700, offset: [0, -14] },
          data: daily
            .map((d, i) => (special(d) ? { name: special(d)!, coord: [i, d.band_hi], value: special(d)! } : null))
            .filter(Boolean) as { name: string; coord: [number, number]; value: string }[],
        },
      },
      {
        name: "بازه‌ی P10–P90",
        type: "custom",
        z: 5,
        itemStyle: { color: COLORS.ink2 },
        renderItem: (params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI) => {
          const i = api.value(0) as number;
          const lo = api.coord([i, api.value(1)]);
          const hi = api.coord([i, api.value(2)]);
          const w = 5;
          const style = { stroke: COLORS.ink2, lineWidth: 1.2, opacity: 0.85 };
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
        lineStyle: { color: COLORS.lapis, width: 2 },
        itemStyle: { color: COLORS.lapis, borderColor: COLORS.panel, borderWidth: 2 },
        data: daily.map((d) => d.y_last_year),
      },
    ],
  };
  return <EChart option={option} height={height} ariaLabel="پیش‌بینی تقاضای ملی برای هر روز آذر ۱۴۰۴" />;
}
