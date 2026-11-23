"use client";

import * as echarts from "echarts";
import type { EChartsOption } from "echarts";
import { useMemo, useState } from "react";
import { Segmented } from "@/components/charts/Panel";
import { EChart, useChartKit } from "@/components/EChart";
import type { Geo, GeoFeatureCollection, Quality } from "@/lib/data";
import { compact, fa, faPct, isolate, jalaliOf, pct, signedPct } from "@/lib/format";
import type { Palette } from "@/lib/theme";
import { useNarrow } from "@/lib/useNarrow";

type City = Geo["cities"][number];
type Metric = "early" | "growth" | "error";

const METRIC_FA: Record<Metric, string> = {
  early: "زودرزروی",
  growth: "رشد نسبت به پارسال",
  error: "خطای مدل",
};
const METRIC_NOTE: Record<Metric, string> = {
  early: "سهم تقاضا که ۱۴ روز قبل از ورود دیده می‌شود (۳۶۵ شب اخیر)",
  growth: "۹۰ شب اخیر نسبت به همان شب‌های پارسال",
  error: "WAPE مدل نهایی روی سه ماه hold-out",
};
const metricOf = (c: City, m: Metric): number | null => (m === "early" ? c.early_share : m === "growth" ? c.growth : c.holdout_wape);
const fmtMetric = (v: number | null, m: Metric) => (v == null ? "—" : m === "growth" ? signedPct(v, 0) : pct(v, 0));

/** ECharts needs every map registered under a name before an option can use it; registering twice is harmless. */
function useRegisteredMap(name: string, collection: GeoFeatureCollection): string {
  return useMemo(() => {
    echarts.registerMap(name, collection as never);
    return name;
  }, [name, collection]);
}

const size = (share: number) => 4 + 70 * Math.sqrt(Math.max(share, 0));

// Iran is wider than tall, so on a phone a map fills only part of a desktop-height frame and desktop-sized
// bubbles cover the Caspian coast: phones get a shorter frame and smaller bubbles (useNarrow).

function visualFor(C: Palette, metric: Metric): EChartsOption["visualMap"] {
  const common = { dimension: 3, seriesIndex: 0, calculable: false, orient: "horizontal" as const, left: "center", bottom: 0, itemHeight: 140, textStyle: { color: C.muted } };
  // ramps start from a real colour (not the panel), so small values stay visible in both themes; the
  // diverging midpoint is the map's neutral grey, not divergingMid, which is almost the light panel colour
  if (metric === "growth")
    return { ...common, min: -0.5, max: 0.5, text: ["+۵۰٪", "−۵۰٪"], inRange: { color: [C.pomegranate, `rgb(${C.mapNeutral.join(",")})`, C.turquoise] } };
  if (metric === "error") return { ...common, min: 0, max: 0.4, text: ["۴۰٪", "۰"], inRange: { color: [C.turquoise, C.highlight, C.pomegranate] } };
  return { ...common, min: 0.1, max: 0.5, text: ["زود: ۵۰٪", "دیر: ۱۰٪"], inRange: { color: [C.highlight, C.lapis] } };
}

function cityTooltip(c: City, metric?: Metric) {
  const lines = [
    `<b>${c.name_fa}</b> · ${c.province_fa}`,
    `شهرستان: <span dir="ltr">${c.county}</span>`,
    `${compact(c.volume)} جست‌وجو در ۳۶۵ شب (${pct(c.volume_share, 1)})`,
  ];
  if (metric) lines.push(`${METRIC_FA[metric]}: <b>${fmtMetric(metricOf(c, metric), metric)}</b>`);
  return lines.join("<br/>");
}

function geoBase(C: Palette, map: string, highlight: string[] = []): EChartsOption["geo"] {
  return {
    map,
    roam: false,
    aspectScale: 0.85,
    layoutCenter: ["50%", "50%"],
    layoutSize: "96%",
    silent: true,
    // the light hairline almost vanishes on white, so light borders are the muted ink at a third
    itemStyle: {
      areaColor: C.name === "dark" ? "rgba(255,255,255,0.03)" : "rgba(22,26,54,0.03)",
      borderColor: C.name === "dark" ? C.hairline : "rgba(95,102,136,0.35)",
      borderWidth: 0.8,
    },
    regions: highlight.map((name) => ({ name, itemStyle: { areaColor: C.name === "dark" ? "rgba(106,120,230,0.12)" : "rgba(85,99,214,0.10)" } })),
    label: { show: false },
  };
}

/** The boundaries are ODbL (OpenStreetMap): every map that draws them says so. */
function MapCredit({ geo }: { geo: Geo }) {
  return (
    <p className="text-[11px] text-muted" dir="ltr">
      {geo.attribution}
    </p>
  );
}

function cityPoints(cities: City[], metric: Metric, scale = 1) {
  const withValue = cities.filter((c) => metricOf(c, metric) != null);
  const missing = cities.filter((c) => metricOf(c, metric) == null);
  const toPoint = (c: City) => ({ name: c.name_fa, value: [c.long, c.lat, size(c.volume_share) * scale, metricOf(c, metric) ?? 0], city: c });
  return { withValue: withValue.sort((a, b) => b.volume - a.volume).map(toPoint), missing: missing.map(toPoint) };
}

/** Iran: every city as a circle (area ∝ volume), coloured by a chosen metric, on the province outlines. */
export function DemandMap({ geo }: { geo: Geo }) {
  const { C } = useChartKit();
  const [metric, setMetric] = useState<Metric>("early");
  const narrow = useNarrow();
  const map = useRegisteredMap("ir-provinces", geo.provinces);
  const pts = cityPoints(geo.cities, metric, narrow ? 0.55 : 1);
  const highlight = geo.province_summary.map((p) => p.province_en);
  const option: EChartsOption = {
    tooltip: { trigger: "item", formatter: (p: unknown) => cityTooltip((p as { data: { city: City } }).data.city, metric) },
    geo: geoBase(C, map, highlight),
    visualMap: visualFor(C, metric),
    series: [
      { type: "scatter", coordinateSystem: "geo", data: pts.withValue, symbolSize: (v: number[]) => v[2], itemStyle: { borderColor: C.panel, borderWidth: 0.6, opacity: 0.9 } },
      { type: "scatter", coordinateSystem: "geo", data: pts.missing, symbolSize: (v: number[]) => v[2], itemStyle: { color: C.muted, opacity: 0.5 } },
    ],
  };
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="رنگ" value={metric} onChange={setMetric} options={(Object.keys(METRIC_FA) as Metric[]).map((m) => [m, METRIC_FA[m]] as const)} />
      <p className="text-xs text-muted">{METRIC_NOTE[metric]}. اندازه‌ی هر دایره حجم جست‌وجوی آن شهر است؛ خاکستری یعنی داده‌ی کافی نیست.</p>
      <EChart option={option} height={narrow ? 340 : 520} ariaLabel="نقشه‌ی تقاضای شهرها" />
      <MapCredit geo={geo} />
    </div>
  );
}

const PROVINCE_GROUPS: [string, string, string[]][] = [
  ["Tehran+Alborz", "تهران و البرز", ["Tehran", "Alborz"]],
  ["Mazandaran", "مازندران", ["Mazandaran"]],
  ["Gilan", "گیلان", ["Gilan"]],
  ["Hormozgan", "هرمزگان", ["Hormozgan"]],
  ["Razavi Khorasan", "خراسان رضوی", ["Razavi Khorasan"]],
  ["Isfahan", "اصفهان", ["Isfahan"]],
];

/** Width and height in degrees of a collection's outlines (walks the nested coordinates of any geometry). */
function spanOf(collection: GeoFeatureCollection): [number, number] {
  let [x0, x1, y0, y1] = [Infinity, -Infinity, Infinity, -Infinity];
  const walk = (a: unknown): void => {
    if (!Array.isArray(a)) return;
    if (typeof a[0] === "number") {
      [x0, x1, y0, y1] = [Math.min(x0, a[0]), Math.max(x1, a[0]), Math.min(y0, a[1]), Math.max(y1, a[1])];
      return;
    }
    a.forEach(walk);
  };
  collection.features.forEach((f) => walk((f.geometry as { coordinates?: unknown }).coordinates));
  return [x1 - x0, y1 - y0];
}

/** One province (Tehran and Alborz together) with its counties and cities. */
export function ProvinceMap({ geo }: { geo: Geo }) {
  const { C } = useChartKit();
  const [key, setKey] = useState(PROVINCE_GROUPS[1][0]);
  const [metric, setMetric] = useState<Metric>("early");
  const group = PROVINCE_GROUPS.find((g) => g[0] === key)!;
  const collection = useMemo<GeoFeatureCollection>(
    () => ({ type: "FeatureCollection", features: geo.counties.features.filter((f) => group[2].includes(f.properties.province ?? "")) }),
    [geo.counties, group],
  );
  const map = useRegisteredMap(`ir-counties-${key}`, collection);
  const cities = geo.cities.filter((c) => group[2].includes(c.province_point));
  const narrow = useNarrow();
  const pts = cityPoints(cities, metric, narrow ? 0.7 : 1);
  const labelled = new Set(cities.sort((a, b) => b.volume - a.volume).slice(0, narrow ? 5 : 8).map((c) => c.city_code));
  // on a phone the frame follows the province's shape (Tehran and Alborz are wide, Gilan is tall), plus
  // room for the colour scale; the map is drawn at aspectScale 0.85 into ~300 px of width
  const [lonSpan, latSpan] = useMemo(() => spanOf(collection), [collection]);
  const height = narrow ? Math.round(Math.min(440, Math.max(240, (300 * latSpan) / (lonSpan * 0.85) + 70))) : 480;
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const d = (p as { data?: { city?: City }; name?: string }).data;
        return d?.city ? cityTooltip(d.city, metric) : "";
      },
    },
    geo: { ...geoBase(C, map), silent: false, emphasis: { disabled: true }, select: { disabled: true }, tooltip: { show: false } },
    visualMap: visualFor(C, metric),
    series: [
      {
        type: "scatter",
        coordinateSystem: "geo",
        data: pts.withValue,
        symbolSize: (v: number[]) => v[2] * 1.4,
        itemStyle: { borderColor: C.panel, borderWidth: 0.8, opacity: 0.92 },
        labelLayout: { moveOverlap: "shiftY" as const },
        label: {
          show: true,
          position: "right",
          color: C.ink,
          fontSize: 11,
          formatter: (p: unknown) => {
            const c = (p as { data: { city: City } }).data.city;
            return labelled.has(c.city_code) ? isolate(c.name_fa) : "";
          },
        },
      },
      { type: "scatter", coordinateSystem: "geo", data: pts.missing, symbolSize: (v: number[]) => v[2] * 1.4, itemStyle: { color: C.muted, opacity: 0.5 } },
    ],
  };
  const summary = geo.province_summary.filter((p) => group[2].includes(p.province_en));
  const share = summary.reduce((a, p) => a + p.volume_share, 0);
  return (
    <div className="flex flex-col gap-2">
      <Segmented label="استان" value={key} onChange={setKey} options={PROVINCE_GROUPS.map((g) => [g[0], g[1]] as const)} />
      <Segmented label="رنگ" value={metric} onChange={setMetric} options={(Object.keys(METRIC_FA) as Metric[]).map((m) => [m, METRIC_FA[m]] as const)} />
      <p className="text-xs text-muted">
        {fa(cities.length)} شهر در {fa(new Set(cities.map((c) => c.county)).size)} شهرستان؛ {faPct(share, 0)} کل جست‌وجوها. {METRIC_NOTE[metric]}.
      </p>
      <EChart option={option} height={height} ariaLabel={`نقشه‌ی ${group[1]}`} />
      <MapCredit geo={geo} />
    </div>
  );
}

const PROVINCE_COLORS = (C: Palette) => [C.turquoise, C.pomegranate, C.lapis, C.saffron, C.magenta, C.highlight, C.ink2];

/** How early demand arrives against the distance from Tehran, one circle per city. */
export function DistanceScatter({ geo }: { geo: Geo }) {
  const { C, ax } = useChartKit();
  const provinces = geo.province_summary.map((p) => p.province_en);
  const colors = PROVINCE_COLORS(C);
  const cities = geo.cities.filter((c) => c.early_share != null && c.volume > 20000);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: geo.province_summary.map((p) => p.province_fa) },
    tooltip: { trigger: "item", formatter: (p: unknown) => `${cityTooltip((p as { data: { city: City } }).data.city, "early")}<br/>فاصله تا تهران: ${fa(Math.round((p as { data: { city: City } }).data.city.dist_tehran))} کیلومتر` },
    grid: { left: 52, right: 16, top: 56, bottom: 48 },
    xAxis: { type: "value", name: "فاصله‌ی هوایی تا تهران (کیلومتر)", nameLocation: "middle", nameGap: 30, ...ax },
    yAxis: { type: "value", min: 0, max: 0.6, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: provinces.map((prov, i) => ({
      name: geo.province_summary[i].province_fa,
      type: "scatter" as const,
      itemStyle: { color: colors[i % colors.length], opacity: 0.75, borderColor: C.panel, borderWidth: 0.6 },
      symbolSize: (v: number[]) => v[2],
      data: cities
        .filter((c) => c.province_en === prov)
        .map((c) => ({ value: [c.dist_tehran, c.early_share as number, 4 + 50 * Math.sqrt(c.volume_share)], city: c })),
    })),
  };
  return <EChart option={option} height={360} ariaLabel="زودرزروی بر حسب فاصله تا تهران" />;
}

/** Every city coloured by whether its coordinates agree with its province code. */
export function MappingQualityMap({ geo }: { geo: Geo }) {
  const { C } = useChartKit();
  const narrow = useNarrow();
  const map = useRegisteredMap("ir-provinces", geo.provinces);
  const kinds: [City["geo_status"], string, string, number][] = [
    ["ok", "مختصات و کد استان سازگارند", C.turquoise, 5],
    ["near_border", "در استان همسایه، کمتر از ۱۰ کیلومتر از مرز", C.saffron, 11],
    ["other_province", "در استانی دیگر، دور از مرز", C.pomegranate, 13],
  ];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: kinds.map((k) => k[1]) },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const c = (p as { data: { city: City } }).data.city;
        const where = c.geo_status === "ok" ? "" : `<br/>کد استان: ${c.province_fa} · مختصات در: <b>${c.province_point_fa}</b> (${fa(Math.round(Math.abs(c.border_km)))} کیلومتر از مرز)`;
        return `<b>${c.name_fa}</b> (کد ${fa(c.city_code)})${where}`;
      },
    },
    geo: geoBase(C, map, geo.province_summary.map((p) => p.province_en)),
    series: kinds.map(([kind, label, color, s]) => ({
      name: label,
      type: "scatter" as const,
      coordinateSystem: "geo",
      symbolSize: s,
      itemStyle: { color, borderColor: C.panel, borderWidth: kind === "ok" ? 0.4 : 1.5 },
      z: kind === "ok" ? 2 : 3,
      labelLayout: { moveOverlap: "shiftY" as const },
      label:
        kind === "ok"
          ? { show: false }
          : {
              show: true,
              position: "right" as const,
              color: C.ink,
              fontSize: 11,
              backgroundColor: C.panel,
              padding: [1, 3],
              borderRadius: 3,
              formatter: (p: unknown) => isolate((p as { data: { city: City } }).data.city.name_fa),
            },
      data: geo.cities.filter((c) => c.geo_status === kind).map((c) => ({ name: c.name_fa, value: [c.long, c.lat], city: c })),
    })),
  };
  return (
    <div className="flex flex-col gap-2">
      <EChart option={option} height={narrow ? 340 : 480} ariaLabel="سازگاری مختصات با کد استان" />
      <MapCredit geo={geo} />
    </div>
  );
}

/** City-day spikes over time: bot-like (one city) vs events (many cities the same day). */
export function SpikesChart({ quality }: { quality: Quality }) {
  const { C, ax } = useChartKit();
  const narrow = useNarrow();
  const kinds: [Quality["spikes"][number]["kind"], string, string][] = [
    ["single_city", "فقط یک شهر (شبیه ربات)", C.pomegranate],
    ["event", "چند شهر در یک روز (رویداد)", C.lapis],
  ];
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: kinds.map((k) => k[1]) },
    tooltip: {
      trigger: "item",
      formatter: (p: unknown) => {
        const s = (p as { data: { s: Quality["spikes"][number] } }).data.s;
        return `<b>${s.name_fa ?? s.city_code}</b> · ${jalaliOf(s.log_date, true)}<br/>${compact(s.n)} جست‌وجو در برابر ${compact(s.med)} در روز معمول (${fa(Math.round(s.ratio))}×)<br/>سهم دو ردیف بزرگ: ${pct(s.concentration, 0)}`;
      },
    },
    grid: { left: 52, right: 16, top: 40, bottom: 36 },
    // Jalali dates are long ("۹ تیر ۱۴۰۳"): fewer ticks on a phone, and labels that would touch are dropped
    xAxis: {
      type: "time",
      ...ax,
      axisLabel: { ...ax.axisLabel, hideOverlap: true, formatter: (v: number) => jalaliOf(new Date(v).toISOString().slice(0, 10), true) },
      splitNumber: narrow ? 3 : 5,
    },
    yAxis: { type: "log", min: 4, name: "چند برابر روز معمول", ...ax, nameTextStyle: { color: C.muted }, axisLabel: { ...ax.axisLabel, formatter: (v: number) => `${fa(v)}×` } },
    series: kinds.map(([kind, label, color]) => ({
      name: label,
      type: "scatter" as const,
      itemStyle: { color, opacity: 0.7, borderColor: C.panel, borderWidth: 0.6 },
      symbolSize: (v: number[]) => 5 + Math.sqrt(v[2]) / 12,
      data: quality.spikes.filter((s) => s.kind === kind).map((s) => ({ value: [s.log_date, s.ratio, s.excess], s })),
    })),
  };
  return <EChart option={option} height={320} ariaLabel="جهش‌های روزانه‌ی جست‌وجو" />;
}

/** Searches per lead near the cut-off: the data stops at lead 59, the decay does not. */
export function LeadTailChart({ quality }: { quality: Quality }) {
  const { C, ax } = useChartKit();
  const rows = quality.lead_tail;
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["در داده", "ادامه‌ی منحنی (برآورد)"] },
    tooltip: { trigger: "axis", valueFormatter: (v) => (v == null ? "—" : compact(v as number)) },
    grid: { left: 52, right: 16, top: 40, bottom: 44 },
    xAxis: { type: "category", data: rows.map((r) => String(r.lead)), name: isolate("lead (روز قبل از ورود)"), nameLocation: "middle", nameGap: 28, ...ax, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v) } },
    series: [
      {
        name: "در داده",
        type: "bar",
        barWidth: "70%",
        itemStyle: { color: C.turquoise, borderRadius: [2, 2, 0, 0] },
        data: rows.map((r) => r.search_count),
        markArea: {
          silent: true,
          itemStyle: { color: C.name === "dark" ? "rgba(225,74,98,0.08)" : "rgba(214,58,82,0.07)" },
          label: { show: true, color: C.muted, fontSize: 11, formatter: "در داده نیست" },
          data: [[{ xAxis: "60" }, { xAxis: String(rows[rows.length - 1].lead) }]],
        },
      },
      { name: "ادامه‌ی منحنی (برآورد)", type: "line", symbol: "none", itemStyle: { color: C.pomegranate }, lineStyle: { color: C.pomegranate, width: 2, type: "dashed" }, data: rows.map((r) => r.fit) },
    ],
  };
  return <EChart option={option} height={300} ariaLabel="دنباله‌ی lead" />;
}

const CHECK_FA: Record<string, string> = {
  log_gaps: "روزهای لاگ بدون هیچ جست‌وجو",
  lead_truncation: "جست‌وجوهای بیش از ۵۹ روز قبل از ورود",
  row_outliers: "ردیف‌های تکی بیش از ۵ برابر صدک ۹۹٫۹۹",
  bot_spikes: "جهش‌های یک‌شهره (شبیه ربات)",
  event_spikes: "جهش‌های هم‌زمان چند شهر (رویداد)",
  platform_drops: "افت سراسری (کمتر از ۰٫۶ روز معمول)",
  late_cities: "شهرهایی که از نیمه‌ی ۱۴۰۳ فعال شدند",
  no_search: "شهرهای بدون هیچ جست‌وجو",
  no_eval: "شهرهای بدون جست‌وجوی آذر ۱۴۰۴ تا ۳۰ آبان",
  coords_bbox: "مختصات داخل محدوده‌ی ایران",
  coords_dup: "شهرهای با مختصات یکسان",
};
const STATUS_FA: Record<string, [string, string]> = {
  ok: ["سالم", "text-turquoise-text"],
  note: ["توجه", "text-ink-2"],
  warn: ["هشدار", "text-pomegranate-text"],
};

/** The audit's checks with a Persian label and the value computed from the data. */
export function QualityTable({ quality }: { quality: Quality }) {
  return (
    // values are short ("≈ 1.1%", "321 / 321"), so the three columns fit a phone without a minimum width
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-hairline text-muted">
            <th className="py-2 pl-3 text-start font-medium">بررسی</th>
            <th className="py-2 pl-3 text-left font-medium">نتیجه</th>
            <th className="py-2 text-start font-medium">وضعیت</th>
          </tr>
        </thead>
        <tbody>
          {quality.summary.map((r) => (
            <tr key={r.id} className="border-b border-hairline/60">
              <td className="py-2 pl-3 text-ink">{CHECK_FA[r.id] ?? r.check}</td>
              <td className="num whitespace-nowrap py-2 pl-3 text-left text-ink" dir="ltr">
                {r.value}
              </td>
              <td className={`py-2 ${STATUS_FA[r.status][1]}`}>{STATUS_FA[r.status][0]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
