"use client";

import type { EChartsOption } from "echarts";
import { useState } from "react";
import { Segmented } from "@/components/charts/Panel";
import { EChart, useChartKit } from "@/components/EChart";
import type { ModelStudy } from "@/lib/data";
import { fa, faPct, isolate, monthFa, pct } from "@/lib/format";
import { useNarrow } from "@/lib/useNarrow";

/** Seed-noise band of the production model on the 5 screening folds (E8: seeds 42, 7, 2024). */
export const SEED_BAND = { all: [0.1927, 0.1959], no_war: [0.1592, 0.167] } as const;

export const VARIANT_FA: Record<string, string> = {
  direct: "مدل فعلی (مستقیم، هدف R)",
  total_target: "هدف: کل y به‌جای R",
  recursive: "بازگشتی: یک روز جلوتر، تکرار",
  recursive_frozen_base: "بازگشتی با اندازه‌ی شهرِ ثابت",
  curve_cluster: "خوشه‌ی شکل منحنی به‌جای استان",
  bucket_models: "یک مدل برای هر گروه افق",
  stride_1: "origin هر ۱ روز",
  stride_2: "origin هر ۲ روز",
  stride_4: "origin هر ۴ روز",
  stride_5: "origin هر ۵ روز",
  stride_6: "origin هر ۶ روز",
  stride_7: "origin هر ۷ روز",
  monthend_weight: "وزن ۳ برابر برای آخر ماه",
  recency_weight: "وزن بیشتر برای originهای تازه",
  window_180d: "آموزش فقط روی ۱۸۰ روز اخیر",
  poisson: "L1 + Poisson",
  "tweedie_1.1": "L1 + Tweedie با توان ۱٫۱",
  "tweedie_1.5": "L1 + Tweedie با توان ۱٫۵",
  log_l2: "L1 + L2 روی لگاریتم",
  leaves_31: "۳۱ برگ در هر درخت",
  leaves_127: "۱۲۷ برگ در هر درخت",
  min_leaf_1000: "دست‌کم ۱۰۰۰ سطر در هر برگ",
  "lr_0.04": "نرخ یادگیری ۰٫۰۴، ۷۰۰ درخت",
  no_sampling: "بدون نمونه‌گیری تصادفی",
  clean_spikes: "پاک کردن جهش‌های شبیه ربات",
  no_city_id: "بدون شناسه‌ی شهر",
  city_id_numeric: "شناسه‌ی شهر به‌صورت عدد",
  city_id_regularized: "شناسه‌ی شهر با تنظیم قوی‌تر",
  city_profile: "embedding رفتاری به‌جای شناسه",
  city_id_plus_profile: "شناسه به‌اضافه‌ی embedding",
};
/** E11 (how the model tells cities apart) has its own chart in the features chapter. */
export const CITY_VARIANTS = new Set(["no_city_id", "city_id_numeric", "city_id_regularized", "city_profile", "city_id_plus_profile"]);
const name = (v: string, labels: Record<string, string> = {}) => isolate(labels[v] ?? VARIANT_FA[v] ?? v);
/** In the features chapter the production model is "the categorical city id", not "direct, target R". */
const CITY_FA: Record<string, string> = { direct: "مدل فعلی (city_id دسته‌ای)" };
/** On a phone the E11 charts name each bar in a few words, so the bars keep most of the width. */
const CITY_SHORT_FA: Record<string, string> = {
  direct: "مدل فعلی",
  no_city_id: "بدون شناسه",
  city_id_numeric: "شناسه‌ی عددی",
  city_id_regularized: "تنظیم قوی‌تر",
  city_profile: "فقط embedding",
  city_id_plus_profile: "شناسه + embedding",
};
const labelColumn = (narrow: boolean) => (narrow ? { left: 104, names: CITY_SHORT_FA } : { left: 200, names: CITY_FA });

/**
 * Every variant's WAPE on the 5 screening folds, against the production model's seed-noise band. ``only``
 * restricts the bars to a set of variants (the features chapter shows E11 next to production).
 */
export function ModelStudyChart({ study, only }: { study: ModelStudy; only?: ReadonlySet<string> }) {
  const narrow = useNarrow() && only !== undefined; // the long E9 list keeps its own labels
  const col = labelColumn(narrow);
  const labels = only ? col.names : {};
  const { C, ax } = useChartKit();
  const [metric, setMetric] = useState<"all" | "no_war">("all");
  const key = metric === "all" ? "overall_wape" : "wape_no_war";
  const keep = (v: string) => (only ? only.has(v) : !CITY_VARIANTS.has(v));
  const rows = study.variants.filter((r) => r.fold_set === "screen" && keep(r.variant)).sort((a, b) => b[key] - a[key]);
  const [lo, hi] = SEED_BAND[metric];
  const option: EChartsOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (p: unknown) => {
        const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${labels[r.variant] ?? VARIANT_FA[r.variant] ?? r.variant}</b><br/>WAPE پنج fold: ${pct(r.overall_wape)}<br/>بدون تیر: ${pct(r.wape_no_war)}<br/>bias: ${pct(r.overall_bias)}`;
      },
    },
    grid: { left: only ? col.left : 200, right: 52, top: 10, bottom: 8 },
    xAxis: {
      type: "value",
      min: (v: { min: number }) => Math.floor(v.min * 50) / 50 - 0.01,
      splitNumber: 4,
      ...ax,
      axisLabel: { show: false }, // every bar carries its value; tick labels collide on phones
    },
    yAxis: { type: "category", data: rows.map((r) => name(r.variant, labels)), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 11 } },
    series: [
      {
        type: "bar",
        barWidth: 9,
        data: rows.map((r) => ({
          value: r[key],
          itemStyle: {
            color: r.variant === "direct" ? C.highlight : r[key] < lo ? C.turquoise : r[key] > hi ? C.pomegranate : C.lapis,
            borderRadius: [0, 3, 3, 0],
          },
        })),
        label: { show: true, position: "right", color: C.ink2, fontSize: 10, formatter: (p) => pct(p.value as number) },
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(242,181,70,0.12)" : "rgba(154,95,0,0.10)" },
          label: { show: false },
          data: [[{ xAxis: lo }, { xAxis: hi }]],
        },
      },
    ],
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented
        label="معیار"
        value={metric}
        onChange={setMetric}
        options={[
          ["all", "پنج fold"],
          ["no_war", "بدون ماه جنگ"],
        ] as const}
      />
      <EChart option={option} height={Math.max(only ? 200 : 360, rows.length * 22 + 40)} ariaLabel="مقایسه‌ی نسخه‌های مدل" />
    </div>
  );
}

/** Production next to the E11 variants. */
export const CITY_CHART = new Set(["direct", ...CITY_VARIANTS]);

const COLD_SCOPES = [
  ["all", "همه‌ی شهرها"],
  ["top 10", "۱۰ شهر اول"],
  ["11-50", "شهر ۱۱ تا ۵۰"],
  ["51+", "بقیه"],
] as const;
const COLD_VARIANTS = ["direct", "no_city_id", "city_profile"] as const;

/** Each city's error when the model trained on it vs when it never saw the city (leave-cities-out, E11). */
export function ColdStartChart({ study }: { study: ModelStudy }) {
  const { C, ax } = useChartKit();
  const col = labelColumn(useNarrow());
  const [scope, setScope] = useState<(typeof COLD_SCOPES)[number][0]>("all");
  const rows = COLD_VARIANTS.map((v) => study.cold_start.find((r) => r.variant === v && r.scope === scope)).filter(
    (r): r is ModelStudy["cold_start"][number] => r !== undefined,
  );
  const share = rows[0]?.volume_share ?? 1;
  const series = [
    ["wape_seen", "مدل شهر را دیده", C.turquoise],
    ["wape_cold", "شهر برای مدل غریبه است", C.pomegranate],
  ] as const;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: series.map((s) => s[1]) },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (p: unknown) => {
        const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${CITY_FA[r.variant] ?? VARIANT_FA[r.variant] ?? r.variant}</b><br/>دیده: ${pct(r.wape_seen)} (bias ${pct(r.bias_seen)})<br/>غریبه: ${pct(r.wape_cold)} (bias ${pct(r.bias_cold)})`;
      },
    },
    grid: { left: col.left, right: 52, top: 36, bottom: 8 },
    xAxis: { type: "value", min: 0, ...ax, axisLabel: { show: false } },
    yAxis: { type: "category", inverse: true, data: rows.map((r) => name(r.variant, col.names)), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontSize: 11 } },
    series: series.map(([key, label, color]) => ({
      name: label,
      type: "bar" as const,
      barWidth: 9,
      barGap: "40%",
      itemStyle: { color, borderRadius: [0, 3, 3, 0] },
      label: { show: true, position: "right" as const, color: C.ink2, fontSize: 10, formatter: (p: { value: unknown }) => pct(p.value as number) },
      data: rows.map((r) => r[key]),
    })),
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="شهرها" value={scope} onChange={setScope} options={COLD_SCOPES} />
      <p className="text-xs text-muted">
        {scope === "all" ? "همه‌ی ۳۲۱ شهر، هر کدام یک بار به‌عنوان غریبه" : `این گروه ${faPct(share, 0)} جست‌وجوهای سه ماه آزمون را دارد`}
      </p>
      <EChart option={option} height={200} ariaLabel="خطای شهر دیده‌شده و غریبه" />
    </div>
  );
}

/** Recursive variant: predicted ÷ true searches of each rolled day, per fold (1 = unbiased). */
export function RecursiveStepsChart({ steps }: { steps: ModelStudy["steps"] }) {
  const { C, ax } = useChartKit();
  const folds = [...new Set(steps.map((s) => s.fold))];
  const colors = [C.turquoise, C.lapis, C.saffron, C.pomegranate, C.magenta];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: folds.map((f) => isolate(monthFa(f))) },
    tooltip: { trigger: "axis", valueFormatter: (v) => (v == null ? "—" : `${(v as number).toFixed(2)}`) },
    grid: { left: 48, right: 16, top: 56, bottom: 44 },
    xAxis: { type: "value", min: 1, max: 31, name: isolate("روزِ پیش‌بینی‌شده (چند روز بعد از origin)"), nameLocation: "middle", nameGap: 28, ...ax },
    yAxis: { type: "value", min: 0, max: 1.4, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => v.toFixed(1) } },
    series: folds.map((f, i) => ({
      name: isolate(monthFa(f)),
      type: "line" as const,
      symbol: "none",
      itemStyle: { color: colors[i % colors.length] },
      lineStyle: { color: colors[i % colors.length], width: 2 },
      data: steps.filter((s) => s.fold === f).map((s) => [s.step, s.ratio]),
      ...(i === 0
        ? { markLine: { silent: true, symbol: "none", lineStyle: { color: C.muted, type: "dashed" as const }, label: { show: false }, data: [{ yAxis: 1 }] } }
        : {}),
    })),
  };
  return <EChart option={option} height={320} ariaLabel="انباشته شدن خطا در روش بازگشتی" />;
}

/** WAPE against the spacing of training origins (production: every 3 days). */
export function StrideChart({ study }: { study: ModelStudy }) {
  const { C, ax } = useChartKit();
  const strideOf = (v: string) => (v === "direct" ? 3 : v.startsWith("stride_") ? Number(v.slice(7)) : null);
  const rows = study.variants
    .filter((r) => r.fold_set === "screen" && strideOf(r.variant) != null)
    .map((r) => ({ ...r, stride: strideOf(r.variant)! }))
    .sort((a, b) => a.stride - b.stride);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["پنج fold", "بدون ماه جنگ"] },
    tooltip: { trigger: "axis", valueFormatter: (v) => pct(v as number) },
    grid: { left: 48, right: 16, top: 40, bottom: 44 },
    xAxis: { type: "category", data: rows.map((r) => fa(r.stride)), name: isolate("فاصله‌ی originها (روز)"), nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", scale: true, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 1) } },
    series: [
      {
        name: "پنج fold",
        type: "line",
        symbolSize: 8,
        itemStyle: { color: C.turquoise },
        lineStyle: { color: C.turquoise, width: 2 },
        data: rows.map((r) => r.overall_wape),
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(242,181,70,0.12)" : "rgba(154,95,0,0.10)" },
          data: [[{ yAxis: SEED_BAND.all[0] }, { yAxis: SEED_BAND.all[1] }]],
        },
      },
      {
        name: "بدون ماه جنگ",
        type: "line",
        symbolSize: 8,
        itemStyle: { color: C.lapis },
        lineStyle: { color: C.lapis, width: 2, type: "dashed" },
        data: rows.map((r) => r.wape_no_war),
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(106,120,230,0.10)" : "rgba(85,99,214,0.08)" },
          data: [[{ yAxis: SEED_BAND.no_war[0] }, { yAxis: SEED_BAND.no_war[1] }]],
        },
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="خطا بر حسب فاصله‌ی originها" />;
}
