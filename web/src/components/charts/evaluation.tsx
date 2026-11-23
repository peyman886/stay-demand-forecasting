"use client";

import type { EChartsOption } from "echarts";
import Link from "next/link";
import { useState } from "react";
import { Segmented } from "@/components/charts/Panel";
import { EChart, useChartKit } from "@/components/EChart";
import type { Eda, ModelPayload } from "@/lib/data";
import { fa, faPct, isolate, monthFa, pct, signedPct } from "@/lib/format";
import { FINAL, modelColor, modelName } from "@/lib/models";

const BASE = "multiplicative_pickup";
const shadow = (C: { hoverShade: string }) => ({ type: "shadow" as const, shadowStyle: { color: C.hoverShade } });

/** Hold-out WAPE per province: final model next to the best baseline, with each province's share of volume. */
export function ProvinceErrorChart({ province }: { province: ModelPayload["province"] }) {
  const { C, ax } = useChartKit();
  const ours = province.filter((r) => r.model === FINAL).sort((a, b) => a.volume_share - b.volume_share);
  const names = ours.map((r) => r.province_fa);
  const of = (model: string) => names.map((n) => province.find((r) => r.model === model && r.province_fa === n)?.wape ?? null);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: [modelName(FINAL), modelName(BASE)] },
    tooltip: {
      trigger: "axis",
      axisPointer: shadow(C),
      formatter: (p: unknown) => {
        const r = ours[(p as { dataIndex: number }[])[0].dataIndex];
        const b = province.find((x) => x.model === BASE && x.province_fa === r.province_fa);
        return `<b>${r.province_fa}</b><br/>مدل نهایی: WAPE ${pct(r.wape)} · bias ${signedPct(r.bias, 1)}<br/>pickup ضربی: WAPE ${pct(b?.wape)}<br/>سهم حجم ${pct(r.volume_share, 0)} · سهم خطا ${pct(r.error_share, 0)}`;
      },
    },
    grid: { left: 96, right: 56, top: 34, bottom: 24 },
    xAxis: { type: "value", splitNumber: 3, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: { type: "category", data: names, ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2 } },
    series: [
      {
        name: modelName(BASE),
        type: "bar",
        barWidth: 7,
        barGap: "40%",
        itemStyle: { color: modelColor(C, BASE), borderRadius: [0, 3, 3, 0] },
        data: of(BASE),
      },
      {
        name: modelName(FINAL),
        type: "bar",
        barWidth: 7,
        itemStyle: { color: modelColor(C, FINAL), borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: "right", color: C.ink, fontSize: 11, formatter: (p) => pct(p.value as number) },
        data: of(FINAL),
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="خطا به تفکیک استان" />;
}

/** Five city-size tiers: share of volume vs share of error, WAPE on top. */
export function SizeErrorChart({ size }: { size: ModelPayload["size"] }) {
  const { C, ax } = useChartKit();
  const rows = size.filter((t) => t.model === FINAL).sort((a, b) => a.size_order - b.size_order);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["سهم از حجم", "سهم از خطا"] },
    tooltip: {
      trigger: "axis",
      axisPointer: shadow(C),
      formatter: (p: unknown) => {
        const t = rows[(p as { dataIndex: number }[])[0].dataIndex];
        const b = size.find((x) => x.model === BASE && x.size_order === t.size_order);
        return `<b>شهرهای رتبه‌ی ${t.size}</b> (${fa(t.n_cities)} شهر)<br/>WAPE ${pct(t.wape)} · bias ${signedPct(t.bias, 1)}<br/>pickup ضربی: ${pct(b?.wape)}<br/>سهم حجم ${pct(t.volume_share, 1)} · سهم خطا ${pct(t.error_share, 1)}`;
      },
    },
    grid: { left: 48, right: 16, top: 40, bottom: 48 },
    xAxis: {
      type: "category",
      data: rows.map((t) => isolate(`رتبه‌ی ${t.size}`)),
      ...ax,
      splitLine: { show: false },
      axisLabel: { color: C.ink2, lineHeight: 16, formatter: (v: string, i: number) => `${v}\n{w|WAPE ${pct(rows[i].wape, 0)}}`, rich: { w: { color: C.ink, fontWeight: "bold", fontSize: 11 } } },
    },
    yAxis: { type: "value", max: (v: { max: number }) => Math.min(1, Math.ceil(v.max * 10 + 0.5) / 10), ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      { name: "سهم از حجم", type: "bar", barWidth: 16, itemStyle: { color: C.lapis, borderRadius: [3, 3, 0, 0] }, data: rows.map((t) => t.volume_share) },
      {
        name: "سهم از خطا",
        type: "bar",
        barWidth: 16,
        itemStyle: { color: C.pomegranate, borderRadius: [3, 3, 0, 0] },
        data: rows.map((t) => t.error_share),
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="خطا بر حسب اندازه‌ی شهر" />;
}

export const DAYTYPE_FA: Record<string, string> = {
  holiday: "تعطیل رسمی",
  holiday_eve: "روز قبل از تعطیل رسمی",
  thursday: "پنجشنبه (قبل از جمعه)",
  friday: "جمعه",
  workday: "روز کاری عادی",
};

/** WAPE per check-in day type over all 12 folds (holidays are too rare inside three months). */
export function DayTypeChart({ daytype }: { daytype: ModelPayload["daytype"] }) {
  const { C, ax } = useChartKit();
  const ours = daytype.filter((r) => r.model === FINAL);
  const kinds = ours.map((r) => r.day_type);
  const of = (model: string) => kinds.map((k) => daytype.find((r) => r.model === model && r.day_type === k)?.wape ?? null);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: [modelName(FINAL), modelName(BASE)] },
    tooltip: {
      trigger: "axis",
      axisPointer: shadow(C),
      formatter: (p: unknown) => {
        const r = ours[(p as { dataIndex: number }[])[0].dataIndex];
        const b = daytype.find((x) => x.model === BASE && x.day_type === r.day_type);
        return `<b>${DAYTYPE_FA[r.day_type]}</b> (${fa(r.n_days)} شب در ۱۲ fold)<br/>مدل نهایی: WAPE ${pct(r.wape)} · bias ${signedPct(r.bias, 1)}<br/>pickup ضربی: WAPE ${pct(b?.wape)} · bias ${signedPct(b?.bias, 1)}`;
      },
    },
    grid: { left: 150, right: 56, top: 34, bottom: 24 },
    xAxis: { type: "value", splitNumber: 3, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: { type: "category", inverse: true, data: kinds.map((k) => isolate(DAYTYPE_FA[k])), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2 } },
    series: [
      { name: modelName(BASE), type: "bar", barWidth: 7, barGap: "40%", itemStyle: { color: modelColor(C, BASE), borderRadius: [0, 3, 3, 0] }, data: of(BASE) },
      {
        name: modelName(FINAL),
        type: "bar",
        barWidth: 7,
        itemStyle: { color: modelColor(C, FINAL), borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: "right", color: C.ink, fontSize: 11, formatter: (p) => pct(p.value as number) },
        data: of(FINAL),
      },
    ],
  };
  return <EChart option={option} height={280} ariaLabel="خطا بر حسب نوع روز" />;
}

/** Cumulative share of the hold-out error carried by the N cities with the largest error. */
export function ErrorParetoChart({ errors }: { errors: ModelPayload["city_errors"] }) {
  const { C, ax } = useChartKit();
  const n = Math.min(60, errors.curve.error.length);
  const ranks = Array.from({ length: n }, (_, i) => String(i + 1));
  const marks = [5, 10, 20].filter((k) => k <= n);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["سهم از کل خطا", "سهم همان شهرها از حجم"] },
    tooltip: {
      trigger: "axis",
      formatter: (p: unknown) => {
        const i = (p as { dataIndex: number }[])[0].dataIndex;
        return `${fa(i + 1)} شهر با بیشترین خطا<br/>سهم از خطا: <b>${pct(errors.curve.error[i], 0)}</b><br/>سهم از حجم: ${pct(errors.curve.volume[i], 0)}`;
      },
    },
    grid: { left: 48, right: 16, top: 40, bottom: 48 },
    xAxis: { type: "category", data: ranks, name: "تعداد شهر (از بیشترین خطا)", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      {
        name: "سهم از کل خطا",
        type: "line",
        symbol: "none",
        itemStyle: { color: C.pomegranate },
        lineStyle: { color: C.pomegranate, width: 2.5 },
        areaStyle: { color: C.bandFill },
        data: errors.curve.error.slice(0, n),
        markPoint: {
          symbol: "circle",
          symbolSize: 8,
          itemStyle: { color: C.pomegranate, borderColor: C.panel, borderWidth: 2 },
          label: { show: true, position: "bottom", distance: 8, color: C.ink, fontSize: 11, formatter: (p) => String(p.name) },
          data: marks.map((k) => ({ name: isolate(`${fa(k)} شهر: ${faPct(errors.curve.error[k - 1], 0)}`), coord: [k - 1, errors.curve.error[k - 1]] })),
        },
      },
      { name: "سهم همان شهرها از حجم", type: "line", symbol: "none", itemStyle: { color: C.lapis }, lineStyle: { color: C.lapis, width: 2, type: "dashed" }, data: errors.curve.volume.slice(0, n) },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="سهم شهرها از خطا" />;
}

/** The cities that carry most of the hold-out absolute error. */
export function ErrorCitiesTable({ errors }: { errors: ModelPayload["city_errors"] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-sm">
        <thead>
          <tr className="border-b border-hairline text-muted">
            <th className="py-2 pl-3 text-start font-medium">شهر</th>
            <th className="py-2 pl-3 text-start font-medium">استان</th>
            <th className="py-2 pl-3 text-left font-medium">رتبه‌ی حجم</th>
            <th className="py-2 pl-3 text-left font-medium">سهم خطا</th>
            <th className="py-2 pl-3 text-left font-medium">سهم حجم</th>
            <th className="py-2 pl-3 text-left font-medium">WAPE</th>
            <th className="py-2 text-left font-medium">bias</th>
          </tr>
        </thead>
        <tbody>
          {errors.top.slice(0, 15).map((c) => (
            <tr key={c.city_code} className="border-b border-hairline/60">
              <td className="py-2 pl-3 text-ink">
                <span className="num ml-2 inline-block w-5 text-muted">{fa(c.rank)}</span>
                <Link href={`/cities/?c=${c.city_code}`} className="hover:text-saffron-bright">
                  {c.name_fa}
                </Link>
              </td>
              <td className="py-2 pl-3 text-ink-2">{c.province_fa}</td>
              <td className="num py-2 pl-3 text-left text-ink-2">{c.volume_rank}</td>
              <td className="num py-2 pl-3 text-left text-ink">{pct(c.error_share)}</td>
              <td className="num py-2 pl-3 text-left text-ink-2">{pct(c.volume_share)}</td>
              <td className="num py-2 pl-3 text-left text-ink-2">{pct(c.wape)}</td>
              <td className={`num whitespace-nowrap py-2 text-left ${c.bias >= 0 ? "text-turquoise-text" : "text-pomegranate-text"}`}>
                {signedPct(c.bias, 1)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const mono = { fontFamily: "ui-monospace, Consolas, monospace", fontSize: 11 };

/** Mean |SHAP| share per feature on the hold-out folds (weighted by city scale). */
export function ShapGlobalChart({ shap }: { shap: ModelPayload["shap"] }) {
  const { C, ax } = useChartKit();
  const rows = [...shap.global].slice(0, 18).reverse();
  const option: EChartsOption = {
    grid: { left: 140, right: 50, top: 10, bottom: 24 },
    tooltip: {
      trigger: "axis",
      axisPointer: shadow(C),
      formatter: (p: unknown) => {
        const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b dir="ltr">${r.feature}</b><br/>سهم از |SHAP|: ${pct(r.share)}${r.sd != null ? ` (± ${pct(r.sd)} بین foldها و دو مدل)` : ""}`;
      },
    },
    xAxis: { type: "value", splitNumber: 3, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: { type: "category", data: rows.map((r) => r.feature), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, ...mono } },
    series: [
      {
        type: "bar",
        barWidth: 10,
        itemStyle: { color: C.lapis, borderRadius: [0, 3, 3, 0] },
        data: rows.map((r) => r.share),
        label: { show: true, position: "right", color: C.muted, fontSize: 10, formatter: (p) => pct(p.value as number) },
      },
    ],
  };
  return <EChart option={option} height={460} ariaLabel="اهمیت SHAP ویژگی‌ها" />;
}

const BUCKETS = ["01-07", "08-14", "15-21", "22-31"];
const BUCKET_FA: Record<string, string> = { "01-07": "افق ۱–۷", "08-14": "افق ۸–۱۴", "15-21": "افق ۱۵–۲۱", "22-31": "افق ۲۲–۳۱" };

/** Heatmap: share of |SHAP| of each top feature within each horizon bucket. */
export function ShapHorizonChart({ shap }: { shap: ModelPayload["shap"] }) {
  const { C, ax } = useChartKit();
  const feats = [...shap.order].reverse();
  const data = shap.by_horizon.map((r) => [BUCKETS.indexOf(r.h_bucket), feats.indexOf(r.feature), r.share]);
  // the top feature (pickup_rem_rel, ~20–30 %) would wash out the rest (1–10 %): scale to the others, clamp the top row
  const max = Math.max(...shap.by_horizon.filter((r) => r.feature !== shap.order[0]).map((r) => r.share));
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const [b, f, v] = (p as { value: number[] }).value;
        return `<b dir="ltr">${feats[f]}</b><br/>${BUCKET_FA[BUCKETS[b]]}: ${pct(v)} از کل |SHAP| این افق`;
      },
    },
    grid: { left: 140, right: 16, top: 30, bottom: 50 },
    xAxis: {
      type: "category",
      data: BUCKETS.map((b) => isolate(BUCKET_FA[b].replace("افق ", ""))),
      position: "top",
      ...ax,
      splitLine: { show: false },
      axisLabel: { color: C.ink2, interval: 0, fontSize: 11 },
    },
    yAxis: { type: "category", data: feats, ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, ...mono } },
    visualMap: {
      min: 0,
      max,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      itemHeight: 140,
      calculable: false,
      text: [isolate(`${faPct(max, 0)} و بیشتر`), "۰٪"],
      textStyle: { color: C.muted },
      inRange: { color: [C.panel2, C.lapis] },
      formatter: (v) => pct(v as number, 0),
    },
    series: [
      {
        type: "heatmap",
        data,
        itemStyle: { borderColor: C.panel, borderWidth: 2, borderRadius: 3 },
        label: { show: true, fontSize: 10, color: C.ink, formatter: (p) => pct((p.value as number[])[2], 0) },
      },
    ],
  };
  return <EChart option={option} height={480} ariaLabel="اهمیت ویژگی‌ها به تفکیک افق" />;
}

/** SHAP dependence: how one feature's value moves the predicted remaining pickup (L1 member, R/base units). */
export function ShapDependenceChart({ shap }: { shap: ModelPayload["shap"] }) {
  const { C, ax } = useChartKit();
  const names = Object.keys(shap.dependence);
  const [feature, setFeature] = useState(names[0]);
  const d = shap.dependence[feature] ?? shap.dependence[names[0]];
  const groups = BUCKETS.map((b) => {
    const [lo, hi] = b.split("-").map(Number);
    return d.x.map((x, i) => [x, d.shap[i], d.h[i]] as const).filter(([, , h]) => h >= lo && h <= hi);
  });
  const colors = [C.turquoise, C.lapis, C.saffron, C.pomegranate];
  // a handful of extreme values would squeeze the bulk of the points to one edge: show up to the 99th percentile
  const sorted = d.x.filter(Number.isFinite).sort((a, b) => a - b);
  const q99 = sorted[Math.floor(0.99 * (sorted.length - 1))];
  const step = 10 ** Math.floor(Math.log10(Math.abs(q99) || 1)) / 2; // round up to a half decade: 3.84 → 4, 31 → 35
  const xMax = Math.ceil(q99 / step) * step;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: BUCKETS.map((b) => isolate(BUCKET_FA[b])) },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const v = (p as { value: number[] }).value;
        return `<span dir="ltr">${feature} = ${v[0].toFixed(3)}</span><br/>اثر روی R̂/base: <b dir="ltr">${v[1] >= 0 ? "+" : ""}${v[1].toFixed(3)}</b><br/>افق ${fa(v[2])}`;
      },
    },
    grid: { left: 56, right: 16, top: 40, bottom: 48 },
    xAxis: { type: "value", scale: true, max: xMax, name: feature, nameLocation: "middle", nameGap: 28, ...ax, nameTextStyle: { ...mono, color: C.ink2 } },
    yAxis: { type: "value", name: "SHAP", ...ax, nameTextStyle: { color: C.muted } },
    series: groups.map((pts, k) => ({
      name: isolate(BUCKET_FA[BUCKETS[k]]),
      type: "scatter" as const,
      symbolSize: 5,
      itemStyle: { color: colors[k], opacity: 0.55 },
      data: pts.map((p) => [...p]),
      ...(k === 0 ? { markLine: { silent: true, symbol: "none", lineStyle: { color: C.muted, type: "dashed" as const }, data: [{ yAxis: 0 }], label: { show: false } } } : {}),
    })),
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="ویژگی" value={feature} onChange={setFeature} options={names.map((n) => [n, n] as const)} />
      <EChart option={option} height={340} ariaLabel="وابستگی SHAP" />
    </div>
  );
}

/** Zero share of each city's nights vs its mean level, against what Poisson and negative binomial expect. */
export function ZeroShareChart({ sparsity }: { sparsity: Eda["sparsity"] }) {
  const { C, ax } = useChartKit();
  const pts = sparsity.cities.filter((c) => c.mean > 0);
  // binned expectations over log10(mean)
  const bins = new Map<number, { n: number; obs: number; local: number; nb: number; x: number }>();
  for (const c of pts) {
    const k = Math.floor(Math.log10(c.mean) * 2) / 2;
    const b = bins.get(k) ?? { n: 0, obs: 0, local: 0, nb: 0, x: 0 };
    b.n += 1;
    b.obs += c.zero_share;
    b.local += c.p0_local;
    b.nb += c.p0_nb;
    b.x += Math.log10(c.mean);
    bins.set(k, b);
  }
  const binned = [...bins.entries()].sort((a, b) => a[0] - b[0]).map(([, b]) => ({ x: 10 ** (b.x / b.n), local: b.local / b.n, nb: b.nb / b.n }));
  const poisson = Array.from({ length: 60 }, (_, i) => {
    const m = 10 ** (-3 + (i * 7) / 59);
    return [m, Math.exp(-m)];
  });
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["هر شهر (مشاهده)", "Poisson با میانگین سالانه", "Poisson با سطح فصلی", "دوجمله‌ای منفی"] },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const q = p as { seriesIndex: number; dataIndex: number; value: number[] };
        if (q.seriesIndex !== 0) return `میانگین ${q.value[0].toFixed(2)} در شب → P(0) = ${pct(q.value[1], 0)}`;
        const c = pts[q.dataIndex];
        return `<b>${c.name_fa}</b> (${c.province_fa})<br/>میانگین ${c.mean.toFixed(2)} جست‌وجو در شب<br/>شب‌های صفر: ${pct(c.zero_share, 0)} · Poisson: ${pct(c.p0_poisson, 0)} · NB: ${pct(c.p0_nb, 0)}`;
      },
    },
    grid: { left: 52, right: 16, top: 56, bottom: 50 },
    xAxis: {
      type: "log",
      min: 0.001,
      max: 50000,
      name: "میانگین جست‌وجو برای هر شب ورود (مقیاس لگاریتمی)",
      nameLocation: "middle",
      nameGap: 30,
      ...ax,
      axisLabel: { ...ax.axisLabel, formatter: (v: number) => (v >= 1 ? String(v) : v.toString()) },
    },
    yAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      { name: "هر شهر (مشاهده)", type: "scatter", symbolSize: 6, itemStyle: { color: C.turquoise, opacity: 0.6 }, data: pts.map((c) => [c.mean, c.zero_share]) },
      { name: "Poisson با میانگین سالانه", type: "line", symbol: "none", smooth: true, itemStyle: { color: C.muted }, lineStyle: { color: C.muted, width: 1.5, type: "dashed" }, data: poisson },
      { name: "Poisson با سطح فصلی", type: "line", symbol: "circle", symbolSize: 5, lineStyle: { color: C.saffron, width: 2 }, itemStyle: { color: C.saffron }, data: binned.map((b) => [b.x, b.local]) },
      { name: "دوجمله‌ای منفی", type: "line", symbol: "circle", symbolSize: 5, lineStyle: { color: C.pomegranate, width: 2 }, itemStyle: { color: C.pomegranate }, data: binned.map((b) => [b.x, b.nb]) },
    ],
  };
  return <EChart option={option} height={360} ariaLabel="سهم شب‌های صفر هر شهر" />;
}

/** Share of (city, night) cells whose remaining pickup R is zero, by horizon, next to the share of demand still to come. */
export function RemainingZeroChart({ sparsity }: { sparsity: Eda["sparsity"] }) {
  const { C, ax } = useChartKit();
  const r = sparsity.remaining;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["سلول‌های R = 0 (همه‌ی شهرها)", "سلول‌های R = 0 (شهرهای ≥ ۵ در شب)", "سهم تقاضایی که هنوز نیامده"] },
    tooltip: { trigger: "axis", valueFormatter: (v) => pct(v as number) },
    grid: { left: 48, right: 16, top: 56, bottom: 44 },
    xAxis: { type: "category", data: r.map((x) => String(x.h)), name: "افق h (روز تا ورود)", nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      { name: "سلول‌های R = 0 (همه‌ی شهرها)", type: "line", symbol: "none", itemStyle: { color: C.pomegranate }, lineStyle: { color: C.pomegranate, width: 2.5 }, data: r.map((x) => x.zero_share) },
      { name: "سلول‌های R = 0 (شهرهای ≥ ۵ در شب)", type: "line", symbol: "none", itemStyle: { color: C.saffron }, lineStyle: { color: C.saffron, width: 2.5 }, data: r.map((x) => x.zero_share_active) },
      { name: "سهم تقاضایی که هنوز نیامده", type: "line", symbol: "none", itemStyle: { color: C.lapis }, lineStyle: { color: C.lapis, width: 2, type: "dashed" }, data: r.map((x) => x.remaining_share) },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="سهم صفرها در هدف" />;
}

/** Share of zero (city, night) cells per Jalali month. */
export function SparsityMonthsChart({ sparsity }: { sparsity: Eda["sparsity"] }) {
  const { C, ax } = useChartKit();
  const m = sparsity.months;
  const option: EChartsOption = {
    tooltip: {
      trigger: "axis",
      formatter: (p: unknown) => {
        const r = m[(p as { dataIndex: number }[])[0].dataIndex];
        return `${monthFa(r.month)}<br/>شب‌های صفر: <b>${pct(r.zero_share)}</b><br/>شهرهای دارای دست‌کم یک جست‌وجو: ${fa(r.active_cities)}`;
      },
    },
    grid: { left: 48, right: 16, top: 20, bottom: 56 },
    xAxis: { type: "category", data: m.map((r) => r.month), ...ax, splitLine: { show: false }, axisLabel: { ...ax.axisLabel, rotate: 35, fontSize: 10, formatter: (v: string) => monthFa(v) } },
    yAxis: { type: "value", min: 0, max: 0.5, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      {
        type: "bar",
        barWidth: "60%",
        itemStyle: { color: C.turquoise, borderRadius: [3, 3, 0, 0] },
        data: m.map((r) => r.zero_share),
        label: { show: true, position: "top", color: C.muted, fontSize: 9, formatter: (p) => pct(p.value as number, 0) },
      },
    ],
  };
  return <EChart option={option} height={280} ariaLabel="سهم شب‌های صفر در هر ماه" />;
}
