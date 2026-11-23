"use client";

import type { EChartsOption } from "echarts";
import { useState } from "react";
import { Segmented } from "@/components/charts/Panel";
import { EChart, useChartKit } from "@/components/EChart";
import type { Business } from "@/lib/data";
import { faPct, isolate, pct } from "@/lib/format";
import { MODEL_ORDER, modelName } from "@/lib/models";
import { useNarrow } from "@/lib/useNarrow";

const shadow = (C: { hoverShade: string }) => ({ type: "shadow" as const, shadowStyle: { color: C.hoverShade } });
const ordered = <T extends { model: string }>(rows: T[]) =>
  [...rows].sort((a, b) => MODEL_ORDER.indexOf(a.model as never) - MODEL_ORDER.indexOf(b.model as never));

/** Each model's hold-out error split into the monthly level of each city and the spread over the nights. */
export function LevelShapeChart({ business }: { business: Business }) {
  const { C, ax } = useChartKit();
  const top = useNarrow() ? 62 : 36; // the two-entry legend wraps on a phone
  const rows = ordered(business.summary);
  const series = [
    ["level", "خطای سطح (کل ماه هر شهر)", C.lapis],
    ["shape", "خطای شکل (پخش بین شب‌ها)", C.saffron],
  ] as const;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: series.map((s) => s[1]) },
    tooltip: {
      trigger: "axis",
      axisPointer: shadow(C),
      formatter: (p: unknown) => {
        const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${modelName(r.model)}</b><br/>WAPE: ${pct(r.wape)}<br/>سطح: ${pct(r.level)} · شکل: ${pct(r.shape)}`;
      },
    },
    grid: { left: 130, right: 52, top, bottom: 8 },
    xAxis: { type: "value", min: 0, ...ax, axisLabel: { show: false } },
    yAxis: { type: "category", inverse: true, data: rows.map((r) => isolate(modelName(r.model))), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 11 } },
    series: series.map(([key, label, color]) => ({
      name: label,
      type: "bar" as const,
      barWidth: 8,
      barGap: "40%",
      itemStyle: { color, borderRadius: [0, 3, 3, 0] },
      label: { show: true, position: "right" as const, color: C.ink2, fontSize: 10, formatter: (p: { value: unknown }) => pct(p.value as number) },
      data: rows.map((r) => r[key]),
    })),
  };
  return <EChart option={option} height={300} ariaLabel="خطای سطح و شکل هر مدل" />;
}

const LAMBDAS = [
  ["1.2", "۱٫۲ برابر"],
  ["1.3", "۱٫۳ برابر"],
  ["1.5", "۱٫۵ برابر"],
] as const;

/** Recall and precision of the high-demand nights (≥ λ × the city's mean night of the month), top-50 cities. */
export function HighDemandChart({ business }: { business: Business }) {
  const { C, ax } = useChartKit();
  const top = useNarrow() ? 62 : 36; // the two-entry legend wraps on a phone
  const [lam, setLam] = useState<(typeof LAMBDAS)[number][0]>("1.3");
  const rows = ordered(business.high_demand.filter((r) => Math.abs(r.lam - Number(lam)) < 1e-9));
  const series = [
    ["recall", "recall: چه سهمی از شب‌های پرتقاضا دیده شد", C.turquoise],
    ["precision", "precision: چه سهمی از هشدارها درست بود", C.lapis],
  ] as const;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: series.map((s) => s[1]) },
    tooltip: {
      trigger: "axis",
      axisPointer: shadow(C),
      formatter: (p: unknown) => {
        const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${modelName(r.model)}</b><br/>recall: ${pct(r.recall)}<br/>precision: ${pct(r.precision)}`;
      },
    },
    grid: { left: 130, right: 52, top, bottom: 8 },
    xAxis: { type: "value", min: 0, max: 1, ...ax, axisLabel: { show: false } },
    yAxis: { type: "category", inverse: true, data: rows.map((r) => isolate(modelName(r.model))), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 11 } },
    series: series.map(([key, label, color]) => ({
      name: label,
      type: "bar" as const,
      barWidth: 8,
      barGap: "40%",
      itemStyle: { color, borderRadius: [0, 3, 3, 0] },
      label: { show: true, position: "right" as const, color: C.ink2, fontSize: 10, formatter: (p: { value: unknown }) => pct(p.value as number, 0) },
      data: rows.map((r) => r[key]),
    })),
  };
  const share = rows[0]?.high_share;
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="آستانه" value={lam} onChange={setLam} options={LAMBDAS} />
      <p className="text-xs text-muted">
        شبی که تقاضایش دست‌کم {LAMBDAS.find((l) => l[0] === lam)?.[1]} میانگین شب‌های همان شهر در همان ماه باشد؛ با این آستانه {faPct(share, 0)} شب‌ها پرتقاضا بودند.
      </p>
      <EChart option={option} height={300} ariaLabel="تشخیص شب‌های پرتقاضا" />
    </div>
  );
}
