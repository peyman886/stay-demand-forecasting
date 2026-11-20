"use client";

import type { EChartsOption } from "echarts";
import { axis, EChart } from "@/components/EChart";
import type { ModelPayload } from "@/lib/data";
import { COLORS, monthFa, pct, SERIES, signedPct } from "@/lib/format";

const FINAL = "lightgbm_calibrated";
const FOCUS = [FINAL, "multiplicative_pickup", "additive_pickup", "yoy_seasonal", "seasonal_naive"];

function Panel({ title, note, children }: { title: string; note: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-hairline bg-panel/60 p-4 sm:p-6">
      <h2 className="font-serif text-2xl font-bold text-ink">{title}</h2>
      <p className="mb-3 mt-1 max-w-3xl text-sm leading-7 text-muted">{note}</p>
      {children}
    </section>
  );
}

export function ModelCharts({ m }: { m: ModelPayload }) {
  const label = (k: string) => m.labels[k] ?? k;
  const color = (k: string) => SERIES[FOCUS.indexOf(k)] ?? COLORS.muted;

  const lb = [...m.leaderboard].sort((a, b) => b.wape_holdout - a.wape_holdout);
  const ladder: EChartsOption = {
    grid: { left: 200, right: 64, top: 30, bottom: 24 },
    legend: { top: 0, right: 0, data: ["tuning (۹ fold)", "hold-out (۳ fold)"] },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v) => pct(v as number) },
    xAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: {
      type: "category",
      data: lb.map((r) => r.label),
      ...axis,
      splitLine: { show: false },
      // our models are marked by a bold label, not by recolouring bars (colours stay = legend)
      axisLabel: {
        color: COLORS.ink2,
        formatter: (v: string) => (lb.find((r) => r.label === v)?.model.startsWith("lightgbm") ? `{ours|${v}}` : v),
        rich: { ours: { color: COLORS.ink, fontWeight: "bold" } },
      },
    },
    series: [
      { name: "tuning (۹ fold)", type: "bar", barWidth: 8, barGap: "30%", itemStyle: { color: COLORS.lapis, borderRadius: [0, 3, 3, 0] }, data: lb.map((r) => r.wape_tuning) },
      { name: "hold-out (۳ fold)", type: "bar", barWidth: 8, itemStyle: { color: COLORS.turquoise, borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: "right", color: COLORS.ink, fontSize: 11, formatter: (p) => pct(p.value as number) },
        data: lb.map((r) => r.wape_holdout) },
    ],
  };

  const foldNames = [...new Map(m.folds.map((f) => [f.fold, f])).values()].sort((a, b) => a.fold_start.localeCompare(b.fold_start));
  const HOLDOUT = "hold-out";
  const foldLines = FOCUS.slice(0, 4).map((k, i) => ({
    name: label(k),
    type: "line" as const,
    symbol: "circle",
    symbolSize: 7,
    lineStyle: { width: k === FINAL ? 3 : 1.8, color: SERIES[i] },
    itemStyle: { color: SERIES[i], borderColor: COLORS.panel, borderWidth: 1.5 },
    z: 3,
    data: foldNames.map((f) => m.folds.find((r) => r.model === k && r.fold === f.fold)?.wape ?? null),
  }));
  const foldMax = Math.ceil(Math.max(...foldLines.flatMap((s) => s.data.filter((v): v is number => v != null))) * 10) / 10;
  const folds: EChartsOption = {
    legend: { top: 0, right: 0 },
    tooltip: {
      trigger: "axis",
      formatter: (raw: unknown) => {
        const ps = raw as { seriesName: string; marker: string; value: number | null; dataIndex: number }[];
        const f = foldNames[ps[0]?.dataIndex ?? 0];
        const rows = ps.filter((p) => p.seriesName !== HOLDOUT && p.value != null).map((p) => `${p.marker}${p.seriesName}: <b>${pct(p.value)}</b>`);
        return [`${monthFa(f.fold)}${f.holdout ? " · hold-out" : ""}`, ...rows].join("<br/>");
      },
    },
    grid: { left: 56, right: 16, top: 70, bottom: 56 },
    xAxis: { type: "category", data: foldNames.map((f) => f.fold), ...axis, axisLabel: { ...axis.axisLabel, rotate: 35, fontSize: 10, formatter: (v: string) => monthFa(v) }, splitLine: { show: false } },
    yAxis: { type: "value", max: foldMax, ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [
      // full-height band behind the hold-out months
      { name: HOLDOUT, type: "bar", silent: true, barWidth: "86%", z: 1, itemStyle: { color: "rgba(242,181,70,0.13)" },
        data: foldNames.map((f) => (f.holdout ? foldMax : null)) },
      ...foldLines,
    ],
  };

  const horizon: EChartsOption = {
    legend: { top: 0, right: 0 },
    tooltip: { trigger: "axis", valueFormatter: (v) => pct(v as number) },
    grid: { left: 56, right: 16, top: 70, bottom: 40 },
    xAxis: { type: "category", data: Array.from({ length: 31 }, (_, i) => String(i + 1)), name: "افق h (روز)", nameLocation: "middle", nameGap: 26, ...axis, splitLine: { show: false } },
    yAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: FOCUS.slice(0, 4).map((k, i) => ({
      name: label(k),
      type: "line" as const,
      symbol: "none",
      lineStyle: { width: k === FINAL ? 3 : 1.8, color: SERIES[i] },
      itemStyle: { color: SERIES[i] },
      data: Array.from({ length: 31 }, (_, h) => m.horizon.find((r) => r.model === k && r.h === h + 1)?.wape ?? null),
    })),
  };

  const imp = [...m.importance].slice(0, 18).reverse();
  const importance: EChartsOption = {
    grid: { left: 140, right: 50, top: 10, bottom: 24 },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v) => pct(v as number) },
    xAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => pct(v, 0) } },
    yAxis: { type: "category", data: imp.map((r) => r.feature), ...axis, splitLine: { show: false }, axisLabel: { color: COLORS.ink2, fontFamily: "ui-monospace, Consolas, monospace", fontSize: 11 } },
    series: [{ type: "bar", barWidth: 10, itemStyle: { color: COLORS.turquoise, borderRadius: [0, 3, 3, 0] }, data: imp.map((r) => r.share),
      label: { show: true, position: "right", color: COLORS.muted, fontSize: 10, formatter: (p) => pct(p.value as number) } }],
  };

  const agg = m.aggregation ?? [];
  const tiers = m.tiers.filter((t) => t.model === FINAL);

  return (
    <div className="flex flex-col gap-8">
      <Panel title="نردبان مدل‌ها" note="WAPE هر روش روی foldهای tuning (برای تصمیم‌گیری) و hold-out (فقط برای گزارش). هر روش در هر fold فقط داده‌ی تا آخرین روز ماه قبل را دیده است.">
        <EChart option={ladder} height={320} ariaLabel="مقایسه‌ی مدل‌ها" />
      </Panel>
      <div className="grid gap-8 xl:grid-cols-2">
        <Panel title="در هر ماه" note="WAPE در هر fold ماهانه. foldهای hold-out: آذر ۱۴۰۳، مهر و آبان ۱۴۰۴. قله‌ی تیر ۱۴۰۴ همان ماه جنگ است.">
          <EChart option={folds} height={340} ariaLabel="WAPE در هر fold" />
        </Panel>
        <Panel title="بر حسب افق" note="روی foldهای hold-out. خطا با افق رشد می‌کند چون سهم O کم می‌شود؛ فاصله‌ی مدل با روش‌های کلاسیک در افق‌های بلند بیشتر است.">
          <EChart option={horizon} height={340} ariaLabel="WAPE بر حسب افق" />
        </Panel>
      </div>
      <div className="grid gap-8 xl:grid-cols-[1.2fr_1fr]">
        <Panel title="مدل به چه نگاه می‌کند" note="سهم gain هر ویژگی (میانگین ۱۲ fold). منحنی تکمیل و آنچه ثبت شده در صدرند؛ سطح شهر، فصل و تقویم بقیه را می‌سازند.">
          <EChart option={importance} height={460} ariaLabel="اهمیت ویژگی‌ها" />
        </Panel>
        <div className="flex flex-col gap-8">
          <Panel title="شهرهای بزرگ و کوچک" note="خطا و سهم از کل خطای مدل نهایی روی foldهای hold-out، به تفکیک اندازه‌ی شهر.">
            <table className="w-full text-sm">
              <thead><tr className="border-b border-hairline text-muted"><th className="py-2 text-start font-medium">گروه</th><th className="py-2 text-left font-medium">WAPE</th><th className="py-2 text-left font-medium">سهم حجم</th><th className="py-2 text-left font-medium">سهم خطا</th></tr></thead>
              <tbody>
                {tiers.map((t) => (
                  <tr key={t.tier} className="border-b border-hairline/60"><td className="py-2 text-start text-ink">{t.tier}</td><td className="num py-2 text-left">{pct(t.wape)}</td><td className="num py-2 text-left">{pct(t.volume_share, 0)}</td><td className="num py-2 text-left">{pct(t.error_share, 0)}</td></tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <Panel title="پوشش بازه‌ی P10–P90" note="بازه‌ی conformal از خطاهای واقعی backtest ساخته شده؛ هر fold با بازه‌ای سنجیده شده که بدون همان fold کالیبره شده (هدف ۸۰٪).">
            <table className="w-full text-sm">
              <thead><tr className="border-b border-hairline text-muted"><th className="py-2 text-start font-medium">fold</th><th className="py-2 text-left font-medium">سلول‌ها</th><th className="py-2 text-left font-medium">وزن‌دار با حجم</th></tr></thead>
              <tbody>
                {m.coverage.map((c) => (
                  <tr key={c.fold} className="border-b border-hairline/60"><td className="py-2 text-start">{monthFa(c.fold)}</td><td className="num py-2 text-left">{pct(c.coverage_cells, 0)}</td><td className="num py-2 text-left">{pct(c.coverage_volume, 0)}</td></tr>
                ))}
              </tbody>
            </table>
          </Panel>
          {agg.length ? (
            <Panel title="اگر شهرها را خوشه می‌کردیم" note="WAPE همان پیش‌بینی‌ها وقتی K شهر بزرگ جدا می‌مانند و بقیه در استان ادغام می‌شوند. کاهش خطا مکانیکی است؛ برای همین خروجی در سطح شهر است.">
              <table className="w-full text-sm">
                <thead><tr className="border-b border-hairline text-muted"><th className="py-2 text-start font-medium">شهرهای جدا</th><th className="py-2 text-left font-medium">واحد خروجی</th><th className="py-2 text-left font-medium">WAPE</th></tr></thead>
                <tbody>
                  {agg.map((a) => (
                    <tr key={a.keep_top} className="border-b border-hairline/60"><td className="num py-2 text-start">{a.keep_top}</td><td className="num py-2 text-left">{a.n_clusters}</td><td className="num py-2 text-left">{pct(a.wape)}</td></tr>
                  ))}
                </tbody>
              </table>
            </Panel>
          ) : null}
        </div>
      </div>
      <p className="text-xs text-muted">bias مدل نهایی روی hold-out: <span className="num">{signedPct(m.leaderboard.find((r) => r.model === FINAL)?.bias_holdout, 1)}</span>. رنگ هر مدل در همه‌ی نمودارها ثابت است: {FOCUS.slice(0, 4).map((k) => (
        <span key={k} className="mx-1 inline-flex items-center gap-1"><span className="inline-block h-2 w-3 rounded-sm" style={{ background: color(k) }} />{label(k)}</span>
      ))}</p>
    </div>
  );
}
