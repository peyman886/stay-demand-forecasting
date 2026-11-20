"use client";

import type { EChartsOption } from "echarts";
import { axis, EChart } from "@/components/EChart";
import type { ProvinceRow } from "@/lib/data";
import { COLORS, compact, signedPct } from "@/lib/format";

export function ProvinceBars({ provinces }: { provinces: ProvinceRow[] }) {
  const rows = [...provinces].reverse();
  const option: EChartsOption = {
    grid: { left: 96, right: 70, top: 28, bottom: 24 },
    legend: { top: 0, right: 0, data: ["آذر ۱۴۰۴ (پیش‌بینی)", "آذر ۱۴۰۳ (واقعی)"] },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,0.04)" } },
      formatter: (params: unknown) => {
        const i = (params as { dataIndex: number }[])[0].dataIndex;
        const p = rows[i];
        return `<b>${p.province_fa}</b><br/>پیش‌بینی: ${compact(p.forecast)}<br/>آذر ۱۴۰۳: ${compact(p.azar_1403)}<br/>تغییر: ${signedPct(p.yoy)}`;
      },
    },
    xAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v, 0) } },
    yAxis: {
      type: "category",
      data: rows.map((p) => p.province_fa),
      ...axis,
      splitLine: { show: false },
      axisLabel: { color: COLORS.ink2, fontSize: 12 },
    },
    series: [
      {
        name: "آذر ۱۴۰۳ (واقعی)",
        type: "bar",
        barGap: "18%",
        barWidth: 9,
        itemStyle: { color: COLORS.lapis, borderRadius: [0, 3, 3, 0] },
        data: rows.map((p) => p.azar_1403),
      },
      {
        name: "آذر ۱۴۰۴ (پیش‌بینی)",
        type: "bar",
        barWidth: 9,
        itemStyle: { color: COLORS.pomegranate, borderRadius: [0, 3, 3, 0] },
        label: {
          show: true,
          position: "right",
          color: COLORS.ink2,
          fontSize: 11,
          formatter: (p) => signedPct(rows[p.dataIndex].yoy),
        },
        data: rows.map((p) => p.forecast),
      },
    ],
  };
  return <EChart option={option} height={340} ariaLabel="پیش‌بینی آذر ۱۴۰۴ به تفکیک استان در برابر آذر ۱۴۰۳" />;
}
