"use client";

import type { CustomSeriesRenderItemAPI, CustomSeriesRenderItemParams, EChartsOption } from "echarts";
import { useState } from "react";
import { Segmented } from "@/components/charts/Panel";
import { EChart, useChartKit } from "@/components/EChart";
import type { Ablation, Conformal, FoldMeta, ModelPayload, ReplayFold } from "@/lib/data";
import { compact, fa, isolate, jalaliMonthOf, jalaliOf, monthFa, pct, signedPct, WEEKDAYS_FA } from "@/lib/format";
import { ABLATION_CHOSEN, ABLATION_FA, ABLATION_ORDER, FINAL, modelColor, modelName } from "@/lib/models";

const FOCUS = [FINAL, "multiplicative_pickup", "additive_pickup", "yoy_seasonal"];
const WAR: [string, string] = ["2025-06-12", "2025-07-05"];

/** Every method's WAPE on the tuning folds (decisions) and the hold-out folds (report). */
export function LadderChart({ leaderboard }: { leaderboard: ModelPayload["leaderboard"] }) {
  const { C, ax } = useChartKit();
  const lb = [...leaderboard].sort((a, b) => b.wape_holdout - a.wape_holdout);
  const option: EChartsOption = {
    grid: { left: 170, right: 64, top: 30, bottom: 24 },
    legend: { top: 0, right: 0, data: ["tuning (۹ fold)", "hold-out (۳ fold)"] },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } }, valueFormatter: (v) => pct(v as number) },
    xAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: {
      type: "category",
      data: lb.map((r) => r.model),
      ...ax,
      splitLine: { show: false },
      axisLabel: {
        color: C.ink2,
        formatter: (v: string) => (v.startsWith("lightgbm") ? `{ours|${modelName(v)}}` : modelName(v)),
        rich: { ours: { color: C.ink, fontWeight: "bold" } },
      },
    },
    series: [
      { name: "tuning (۹ fold)", type: "bar", barWidth: 8, barGap: "30%", itemStyle: { color: C.lapis, borderRadius: [0, 3, 3, 0] }, data: lb.map((r) => r.wape_tuning) },
      {
        name: "hold-out (۳ fold)",
        type: "bar",
        barWidth: 8,
        itemStyle: { color: C.turquoise, borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: "right", color: C.ink, fontSize: 11, formatter: (p) => pct(p.value as number) },
        data: lb.map((r) => r.wape_holdout),
      },
    ],
  };
  return <EChart option={option} height={320} ariaLabel="مقایسه‌ی مدل‌ها" />;
}

/** WAPE or bias per monthly fold, hold-out months shaded. */
export function FoldsChart({ folds }: { folds: ModelPayload["folds"] }) {
  const { C, ax } = useChartKit();
  const [metric, setMetric] = useState<"wape" | "bias">("wape");
  const names = [...new Map(folds.map((f) => [f.fold, f])).values()].sort((a, b) => a.fold_start.localeCompare(b.fold_start));
  const lines = FOCUS.map((k) => ({
    name: modelName(k),
    type: "line" as const,
    symbol: "circle",
    symbolSize: 7,
    z: 3,
    lineStyle: { width: k === FINAL ? 3 : 1.8, color: modelColor(C, k) },
    itemStyle: { color: modelColor(C, k), borderColor: C.panel, borderWidth: 1.5 },
    data: names.map((f) => folds.find((r) => r.model === k && r.fold === f.fold)?.[metric] ?? null),
  }));
  const values = lines.flatMap((s) => s.data.filter((v): v is number => v != null));
  const top = Math.ceil(Math.max(...values.map(Math.abs)) * 10) / 10;
  const HOLD = "hold-out";
  const option: EChartsOption = {
    legend: { top: 0, right: 0 },
    tooltip: {
      trigger: "axis",
      formatter: (raw: unknown) => {
        const ps = raw as { seriesName: string; marker: string; value: number | null; dataIndex: number }[];
        const f = names[ps[0]?.dataIndex ?? 0];
        const rows = ps.filter((p) => p.seriesName !== HOLD && p.value != null).map((p) => `${p.marker}${p.seriesName}: <b>${metric === "wape" ? pct(p.value) : signedPct(p.value, 1)}</b>`);
        return [`${monthFa(f.fold)}${f.holdout ? " · hold-out" : ""}`, ...rows].join("<br/>");
      },
    },
    grid: { left: 56, right: 16, top: 70, bottom: 56 },
    xAxis: { type: "category", data: names.map((f) => f.fold), ...ax, axisLabel: { ...ax.axisLabel, rotate: 35, fontSize: 10, formatter: (v: string) => monthFa(v) }, splitLine: { show: false } },
    yAxis: {
      type: "value",
      max: top,
      min: metric === "bias" ? -top : 0,
      ...ax,
      axisLabel: { ...ax.axisLabel, formatter: (v: number) => (metric === "wape" ? pct(v, 0) : signedPct(v, 0)) },
    },
    series: [
      {
        name: HOLD,
        type: "bar",
        silent: true,
        barWidth: "86%",
        z: 1,
        barGap: "-100%",
        itemStyle: { color: C.name === "dark" ? "rgba(242,181,70,0.13)" : "rgba(154,95,0,0.09)" },
        data: names.map((f) => (f.holdout ? top : null)),
      },
      ...(metric === "bias"
        ? [{ name: HOLD + " ", type: "bar" as const, silent: true, barWidth: "86%", z: 1, itemStyle: { color: C.name === "dark" ? "rgba(242,181,70,0.13)" : "rgba(154,95,0,0.09)" }, data: names.map((f) => (f.holdout ? -top : null)), legendHoverLink: false }]
        : []),
      ...lines,
    ],
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="معیار" value={metric} onChange={setMetric} options={[["wape", "WAPE"], ["bias", "bias"]] as const} />
      <EChart option={option} height={340} ariaLabel="خطای هر fold" />
    </div>
  );
}

/** The 12 folds on a time axis: expanding training window, test month, and the excluded war window. */
export function FoldTimeline({ folds }: { folds: FoldMeta[] }) {
  const { C, ax } = useChartKit();
  const day = 864e5;
  const t = (s: string) => new Date(s + "T00:00:00Z").getTime();
  const rows = [...folds].sort((a, b) => a.fold_start.localeCompare(b.fold_start));
  const data = rows.map((f, i) => [i, t(f.train_start), t(f.origin) + day, t(f.fold_start), t(f.test_end) + day, f.holdout ? 1 : 0]);
  const option: EChartsOption = {
    grid: { left: 96, right: 16, top: 34, bottom: 36 },
    legend: { top: 0, right: 0, data: ["آموزش (پنجره‌ی رو به رشد)", "ماه تست (tuning)", "ماه تست (hold-out)"] },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const f = rows[(p as { value: number[] }).value[0]];
        return `<b>${monthFa(f.fold)}</b>${f.holdout ? " · hold-out" : ""}<br/>origin: ${jalaliOf(f.origin, true)}<br/>آموزش: از ${jalaliOf(f.train_start, true)} تا origin<br/>تست: ${jalaliOf(f.fold_start)} تا ${jalaliOf(f.test_end)} (${compact(f.cells)} سلول)`;
      },
    },
    xAxis: { type: "time", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => jalaliMonthOf(new Date(v).toISOString().slice(0, 10)) }, splitNumber: 6 },
    yAxis: { type: "category", inverse: true, data: rows.map((f) => monthFa(f.fold)), ...ax, splitLine: { show: false }, axisLabel: { ...ax.axisLabel, fontSize: 11 } },
    series: [
      ...(["آموزش (پنجره‌ی رو به رشد)", "ماه تست (tuning)", "ماه تست (hold-out)"] as const).map((name, k) => ({
        name,
        type: "custom" as const,
        itemStyle: { color: k === 0 ? (C.name === "dark" ? "rgba(106,120,230,0.35)" : "rgba(85,99,214,0.25)") : k === 1 ? C.turquoise : C.highlight },
        renderItem: (_: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI) => {
          const holdout = api.value(5) === 1;
          if (k === 1 && holdout) return null;
          if (k === 2 && !holdout) return null;
          const y = api.coord([0, api.value(0)])[1];
          const h = (api.size?.([0, 1]) as number[])[1] * 0.56;
          const [x0, x1] = k === 0 ? [api.value(1), api.value(2)] : [api.value(3), api.value(4)];
          const a = api.coord([x0, api.value(0)])[0];
          const b = api.coord([x1, api.value(0)])[0];
          return { type: "rect" as const, shape: { x: a, y: y - h / 2, width: Math.max(b - a, 2), height: h, r: 3 }, style: { fill: api.visual("color") as string } };
        },
        encode: { x: [1, 2, 3, 4], y: 0 },
        data,
      })),
      {
        type: "line",
        silent: true,
        data: [],
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(225,74,98,0.16)" : "rgba(214,58,82,0.12)" },
          label: { color: C.pomegranate, fontSize: 11, position: "insideTop" },
          data: [[{ xAxis: t(WAR[0]), name: "جنگ" }, { xAxis: t(WAR[1]) }]] as never,
        },
      },
    ],
  };
  return <EChart option={option} height={400} ariaLabel="جدول زمانی foldها" />;
}

/** Replay any backtest month: national daily actuals vs what each method forecast at the origin. */
export function BacktestReplay({ replay, folds }: { replay: ReplayFold[]; folds: ModelPayload["folds"] }) {
  const { C, ax } = useChartKit();
  const [fold, setFold] = useState(replay.find((r) => r.fold === "Azar 1403")?.fold ?? replay[0].fold);
  const r = replay.find((x) => x.fold === fold) ?? replay[0];
  const shown = [FINAL, "multiplicative_pickup", "yoy_seasonal", "additive_pickup", "seasonal_naive", "lightgbm"];
  const wape = (m: string) => folds.find((f) => f.model === m && f.fold === fold);
  const option: EChartsOption = {
    grid: { left: 52, right: 16, top: 56, bottom: 44 },
    legend: {
      top: 0,
      right: 0,
      selected: Object.fromEntries(shown.map((m) => [modelName(m), m === FINAL || m === "multiplicative_pickup"])),
    },
    tooltip: {
      trigger: "axis",
      formatter: (raw: unknown) => {
        const ps = raw as { seriesName: string; marker: string; value: number | null; dataIndex: number }[];
        const i = ps[0]?.dataIndex ?? 0;
        const head = `${jalaliOf(r.dates[i])} · واقعی ${compact(r.y[i])} · ثبت‌شده در origin ${compact(r.obs[i])}`;
        const lines = ps.filter((p) => !p.seriesName.startsWith("واقعی") && !p.seriesName.startsWith("ثبت")).map((p) => `${p.marker}${p.seriesName}: <b>${compact(p.value)}</b> (${signedPct((p.value ?? 0) / r.y[i] - 1)})`);
        return [head, ...lines].join("<br/>");
      },
    },
    xAxis: { type: "category", data: r.dates, ...ax, splitLine: { show: false }, axisLabel: { ...ax.axisLabel, formatter: (v: string) => jalaliOf(v) } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      { name: "ثبت‌شده در origin", type: "bar", stack: "a", barWidth: "60%", itemStyle: { color: C.name === "dark" ? "rgba(106,120,230,0.55)" : "rgba(85,99,214,0.45)" }, data: r.obs },
      { name: "واقعی (بقیه)", type: "bar", stack: "a", itemStyle: { color: C.name === "dark" ? "rgba(106,120,230,0.2)" : "rgba(85,99,214,0.16)", borderRadius: [3, 3, 0, 0] }, data: r.y.map((y, i) => y - r.obs[i]) },
      ...shown.map((m) => ({
        name: modelName(m),
        type: "line" as const,
        symbol: "circle",
        symbolSize: m === FINAL ? 6 : 4,
        lineStyle: { width: m === FINAL ? 2.6 : 1.6, color: modelColor(C, m), type: m === "lightgbm" ? ("dashed" as const) : ("solid" as const) },
        itemStyle: { color: modelColor(C, m), borderColor: C.panel, borderWidth: 1 },
        data: r.models[m],
      })),
    ],
  };
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-1" role="radiogroup" aria-label="fold">
        {replay.map((x) => (
          <button
            key={x.fold}
            type="button"
            role="radio"
            aria-checked={x.fold === fold}
            onClick={() => setFold(x.fold)}
            className={`rounded-lg border px-2.5 py-1 text-xs transition-colors ${
              x.fold === fold ? "border-transparent bg-panel-2 text-ink" : "border-hairline text-muted hover:text-ink"
            }`}
          >
            {monthFa(x.fold)}
            {x.holdout ? <span className="mr-1 text-saffron-bright">●</span> : null}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-2">
        {[FINAL, "multiplicative_pickup", "yoy_seasonal"].map((m) => {
          const w = wape(m);
          return w ? (
            <span key={m}>
              <span className="inline-block h-2 w-3 rounded-sm align-middle" style={{ background: modelColor(C, m) }} /> {modelName(m)}: WAPE{" "}
              <b className="num text-ink">{pct(w.wape)}</b> · bias <span className="num">{signedPct(w.bias, 1)}</span>
            </span>
          ) : null;
        })}
      </div>
      <EChart option={option} height={380} ariaLabel={`پیش‌بینی در برابر واقعیت برای ${monthFa(fold)}`} />
    </div>
  );
}

/** Hold-out WAPE by horizon h for the final model and the strongest baselines. */
export function HorizonChart({ horizon }: { horizon: ModelPayload["horizon"] }) {
  const { C, ax } = useChartKit();
  const option: EChartsOption = {
    legend: { top: 0, right: 0 },
    tooltip: { trigger: "axis", valueFormatter: (v) => pct(v as number) },
    grid: { left: 56, right: 16, top: 70, bottom: 40 },
    xAxis: { type: "category", data: Array.from({ length: 31 }, (_, i) => String(i + 1)), name: "افق h (روز)", nameLocation: "middle", nameGap: 26, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: FOCUS.map((k) => ({
      name: modelName(k),
      type: "line" as const,
      symbol: "none",
      lineStyle: { width: k === FINAL ? 3 : 1.8, color: modelColor(C, k) },
      itemStyle: { color: modelColor(C, k) },
      data: Array.from({ length: 31 }, (_, h) => horizon.find((r) => r.model === k && r.h === h + 1)?.wape ?? null),
    })),
  };
  return <EChart option={option} height={340} ariaLabel="WAPE بر حسب افق" />;
}

/** Hold-out WAPE by check-in weekday. */
export function WeekdayErrorChart({ weekday }: { weekday: ModelPayload["weekday"] }) {
  const { C, ax } = useChartKit();
  const models = [FINAL, "multiplicative_pickup"];
  const option: EChartsOption = {
    legend: { top: 0, right: 0 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } }, valueFormatter: (v) => pct(v as number) },
    grid: { left: 48, right: 16, top: 36, bottom: 30 },
    xAxis: { type: "category", data: [...WEEKDAYS_FA], ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: models.map((m) => ({
      name: modelName(m),
      type: "bar" as const,
      barWidth: 12,
      itemStyle: { color: modelColor(C, m), borderRadius: [3, 3, 0, 0] },
      data: Array.from({ length: 7 }, (_, d) => weekday.find((r) => r.model === m && r.dow === d)?.wape ?? null),
    })),
  };
  return <EChart option={option} height={300} ariaLabel="WAPE بر حسب روز هفته" />;
}

export function ImportanceChart({ importance }: { importance: ModelPayload["importance"] }) {
  const { C, ax } = useChartKit();
  const imp = [...importance].slice(0, 18).reverse();
  const option: EChartsOption = {
    grid: { left: 140, right: 50, top: 10, bottom: 24 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } }, valueFormatter: (v) => pct(v as number) },
    xAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: { type: "category", data: imp.map((r) => r.feature), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2, fontFamily: "ui-monospace, Consolas, monospace", fontSize: 11 } },
    series: [
      {
        type: "bar",
        barWidth: 10,
        itemStyle: { color: C.turquoise, borderRadius: [0, 3, 3, 0] },
        data: imp.map((r) => r.share),
        label: { show: true, position: "right", color: C.muted, fontSize: 10, formatter: (p) => pct(p.value as number) },
      },
    ],
  };
  return <EChart option={option} height={460} ariaLabel="اهمیت ویژگی‌ها" />;
}

/** Share of volume vs share of error per city-size tier (final model, hold-out). */
export function TiersChart({ tiers }: { tiers: ModelPayload["tiers"] }) {
  const { C, ax } = useChartKit();
  const rows = tiers.filter((t) => t.model === FINAL);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["سهم از حجم", "سهم از خطا"] },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (p: unknown) => {
        const t = rows[(p as { dataIndex: number }[])[0].dataIndex];
        return `<b>${t.tier}</b><br/>WAPE: ${pct(t.wape)} · bias ${signedPct(t.bias, 1)}<br/>سهم حجم: ${pct(t.volume_share, 0)} · سهم خطا: ${pct(t.error_share, 0)}`;
      },
    },
    grid: { left: 48, right: 16, top: 36, bottom: 30 },
    xAxis: { type: "category", data: rows.map((t) => t.tier), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2 } },
    yAxis: { type: "value", max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      { name: "سهم از حجم", type: "bar", barWidth: 18, itemStyle: { color: C.lapis, borderRadius: [3, 3, 0, 0] }, data: rows.map((t) => t.volume_share) },
      {
        name: "سهم از خطا",
        type: "bar",
        barWidth: 18,
        itemStyle: { color: C.pomegranate, borderRadius: [3, 3, 0, 0] },
        data: rows.map((t) => t.error_share),
        label: { show: true, position: "top", color: C.ink, fontSize: 11, formatter: (p) => `WAPE ${pct(rows[p.dataIndex].wape)}` },
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="خطا بر حسب اندازه‌ی شهر" />;
}

/** Leave-one-fold-out coverage of the P10–P90 band (target 80 %). */
export function CoverageChart({ coverage }: { coverage: ModelPayload["coverage"] }) {
  const { C, ax } = useChartKit();
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["سهم سلول‌ها", "وزن‌دار با حجم"] },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } }, valueFormatter: (v) => pct(v as number, 1) },
    grid: { left: 48, right: 16, top: 36, bottom: 30 },
    xAxis: { type: "category", data: coverage.map((c) => monthFa(c.fold)), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2 } },
    yAxis: { type: "value", min: 0.5, max: 1, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      {
        name: "سهم سلول‌ها",
        type: "bar",
        barWidth: 18,
        itemStyle: { color: C.turquoise, borderRadius: [3, 3, 0, 0] },
        data: coverage.map((c) => c.coverage_cells),
        label: { show: true, position: "top", color: C.ink, fontSize: 11, formatter: (p) => pct(p.value as number, 0) },
        markLine: { silent: true, symbol: "none", lineStyle: { color: C.highlight, type: "dashed" }, label: { color: C.highlight, formatter: "هدف ۸۰٪" }, data: [{ yAxis: 0.8 }] },
      },
      { name: "وزن‌دار با حجم", type: "bar", barWidth: 18, itemStyle: { color: C.lapis, borderRadius: [3, 3, 0, 0] }, data: coverage.map((c) => c.coverage_volume) },
    ],
  };
  return <EChart option={option} height={280} ariaLabel="پوشش بازه‌ی P10–P90" />;
}

/** WAPE falls mechanically as outputs are pooled into fewer units. */
export function AggregationChart({ aggregation }: { aggregation: NonNullable<ModelPayload["aggregation"]> }) {
  const { C, ax } = useChartKit();
  const rows = [...aggregation].sort((a, b) => a.n_clusters - b.n_clusters);
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const a = rows[(p as { dataIndex: number }).dataIndex];
        return `${fa(a.keep_top)} شهر جدا + بقیه در استان<br/>${fa(a.n_clusters)} واحد خروجی<br/>WAPE: <b>${pct(a.wape)}</b>`;
      },
    },
    grid: { left: 56, right: 30, top: 20, bottom: 44 },
    xAxis: { type: "log", logBase: 10, min: 5, max: 400, name: "تعداد واحد خروجی (لگاریتمی)", nameLocation: "middle", nameGap: 26, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => String(v) } },
    yAxis: { type: "value", min: 0.07, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 1) } },
    series: [
      {
        type: "line",
        symbol: "circle",
        symbolSize: 9,
        lineStyle: { color: C.magenta, width: 2.4 },
        itemStyle: { color: C.magenta, borderColor: C.panel, borderWidth: 2 },
        label: { show: true, position: "top", color: C.ink, fontSize: 11, formatter: (p) => pct((p.value as number[])[1]) },
        data: rows.map((a) => [a.n_clusters, a.wape]),
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="اثر تجمیع خروجی بر WAPE" />;
}

/** The scale factor k that minimised WAPE on each tuning fold; the median is applied. */
export function CalibrationChart({ calibration, folds }: { calibration: ModelPayload["calibration"]; folds: FoldMeta[] }) {
  const { C, ax } = useChartKit();
  const order = folds.filter((f) => f.fold in calibration.per_fold).sort((a, b) => a.fold_start.localeCompare(b.fold_start));
  const option: EChartsOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: C.hoverShade } },
      formatter: (p: unknown) => {
        const f = order[(p as { dataIndex: number }[])[0].dataIndex];
        const k = calibration.per_fold[f.fold];
        return `${monthFa(f.fold)}<br/>k بهینه: <b>${k.toFixed(2)}</b> (${k > 1 ? "مدل R را کم‌برآورد کرده" : k < 1 ? "مدل R را بیش‌برآورد کرده" : "بدون تغییر"})`;
      },
    },
    grid: { left: 48, right: 24, top: 24, bottom: 56 },
    xAxis: { type: "category", data: order.map((f) => monthFa(f.fold)), ...ax, splitLine: { show: false }, axisLabel: { ...ax.axisLabel, rotate: 30, fontSize: 10 } },
    yAxis: { type: "value", min: 0.7, max: 1.3, ...ax },
    series: [
      {
        type: "bar",
        barWidth: 16,
        data: order.map((f) => {
          const k = calibration.per_fold[f.fold];
          return { value: k, itemStyle: { color: k >= 1 ? C.lapis : C.saffron, borderRadius: 3 } };
        }),
        label: { show: true, position: "top", color: C.ink2, fontSize: 10, formatter: (p) => (p.value as number).toFixed(2) },
        markLine: {
          silent: true,
          symbol: "none",
          data: [
            { yAxis: calibration.factor, lineStyle: { color: C.turquoise, width: 2 }, label: { color: C.turquoise, formatter: isolate(`میانه = ${calibration.factor}`) } },
            { yAxis: 1, lineStyle: { color: C.muted, type: "dashed" }, label: { color: C.muted, formatter: "k = 1" } },
          ],
        },
      },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="ضریب کالیبراسیون هر fold" />;
}

/** Ablation heatmap: variant × tuning fold WAPE, plus volume-weighted totals with and without the war fold. */
export function AblationChart({ ablation }: { ablation: Ablation }) {
  const { C, ax } = useChartKit();
  const folds = ["Dey 1403", "Esfand 1403", "Ordibehesht 1404", "Tir 1404", "Shahrivar 1404"];
  const cols = [...folds.map(monthFa), "بدون تیر (جنگ)", "هر ۵ fold"];
  const variants = ABLATION_ORDER.filter((v) => ablation.summary.some((s) => s.variant === v));
  const cells: [number, number, number][] = [];
  variants.forEach((v, y) => {
    folds.forEach((f, x) => {
      const r = ablation.rows.find((a) => a.variant === v && a.fold === f);
      if (r) cells.push([x, y, r.wape]);
    });
    const s = ablation.summary.find((a) => a.variant === v)!;
    cells.push([folds.length, y, s.wape_no_war], [folds.length + 1, y, s.wape_all]);
  });
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const v = (p as { value: [number, number, number] }).value;
        return `${ABLATION_FA[variants[v[1]]]}<br/>${cols[v[0]]}: <b>${pct(v[2])}</b>`;
      },
    },
    // right-to-left reading: labels on the right, months from right (Dey) to left, totals last
    grid: { left: 16, right: 250, top: 10, bottom: 52 },
    xAxis: { type: "category", inverse: true, data: cols, position: "bottom", ...ax, splitLine: { show: false }, axisLabel: { ...ax.axisLabel, interval: 0, fontSize: 10, rotate: -20 } },
    yAxis: {
      type: "category",
      inverse: true,
      position: "right",
      data: variants,
      ...ax,
      splitLine: { show: false },
      axisLabel: {
        color: C.ink2,
        fontSize: 11,
        align: "right",
        margin: 236,
        formatter: (v: string) => (v === ABLATION_CHOSEN ? `{ours|${isolate(ABLATION_FA[v])}}` : isolate(ABLATION_FA[v])),
        rich: { ours: { color: C.ink, fontWeight: "bold" } },
      },
    },
    visualMap: { min: 0.12, max: 0.4, show: false, inRange: { color: C.name === "dark" ? [C.seq[1], C.seq[3], C.pomegranate] : [C.seq[0], C.seq[3], C.pomegranate] } },
    series: [
      {
        type: "heatmap",
        data: cells,
        label: { show: true, color: C.ink, fontSize: 10, formatter: (p) => ((p.value as number[])[2] * 100).toFixed(1) },
        itemStyle: { borderColor: C.panel, borderWidth: 2, borderRadius: 3 },
      },
    ],
  };
  return <EChart option={option} height={460} ariaLabel="آزمایش‌های ablation" />;
}

/** Conformal band: relative-residual quantiles per horizon bucket and city size. */
export function ConformalChart({ conformal }: { conformal: Conformal }) {
  const { C, ax } = useChartKit();
  const buckets = [...new Set(conformal.groups.map((g) => g.h_bucket))];
  const tierNames = ["شهر کوچک (base < 100)", "متوسط (100–1000)", "بزرگ (≥ 1000)"];
  const colors = [C.magenta, C.lapis, C.turquoise];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: tierNames },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const { value, seriesIndex } = p as { value: number[]; seriesIndex: number };
        return `افق ${buckets[value[0]]} روز · ${tierNames[seriesIndex]}<br/>بازه = ŷ + [${value[1].toFixed(2)} ، ${value[2].toFixed(2)}] × R̂`;
      },
    },
    grid: { left: 48, right: 16, top: 48, bottom: 40 },
    xAxis: { type: "category", data: buckets.map((b) => `h ${b}`), ...ax, splitLine: { show: false }, axisLabel: { color: C.ink2 } },
    yAxis: { type: "value", min: -0.8, max: 1.2, name: "z = (y − ŷ) / R̂", ...ax },
    series: [0, 1, 2].map((tier) => ({
      name: tierNames[tier],
      type: "custom" as const,
      itemStyle: { color: colors[tier] },
      renderItem: (_: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI) => {
        const x = api.coord([api.value(0), 0])[0];
        const band = (api.size?.([1, 0]) as number[])[0];
        const w = band * 0.18;
        const cx = x + (tier - 1) * w * 1.25;
        const lo = api.coord([api.value(0), api.value(1)])[1];
        const hi = api.coord([api.value(0), api.value(2)])[1];
        return { type: "rect" as const, shape: { x: cx - w / 2, y: hi, width: w, height: lo - hi, r: 3 }, style: { fill: api.visual("color") as string } };
      },
      encode: { x: 0, y: [1, 2] },
      data: conformal.groups.filter((g) => g.tier === tier).map((g) => [buckets.indexOf(g.h_bucket), g.z_lo, g.z_hi]),
      markLine: tier === 0 ? { silent: true, symbol: "none", lineStyle: { color: C.muted }, label: { show: false }, data: [{ yAxis: 0 }] } : undefined,
    })),
  };
  return <EChart option={option} height={320} ariaLabel="پهنای بازه‌ی conformal بر حسب افق و اندازه‌ی شهر" />;
}
