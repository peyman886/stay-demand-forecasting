"use client";

import { ColumnLayer, GeoJsonLayer } from "@deck.gl/layers";
import { DeckGL } from "@deck.gl/react";
import { setWorkerUrl } from "maplibre-gl";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { Map as MapLibre } from "react-map-gl/maplibre";
import { feature } from "topojson-client";
import countries from "world-atlas/countries-50m.json";
import type { MapCity as City } from "@/lib/data";
import { compact, pct, signedPct } from "@/lib/format";
import { type Palette, usePalette } from "@/lib/theme";

type Metric = "yoy" | "observed" | "share";
type RGB = [number, number, number];

// Copied to /public by scripts/copy-maplibre-worker.mjs: the bundled default URL does not resolve under Turbopack.
setWorkerUrl("/vendor/maplibre-gl-worker.mjs");

const VIEW = { longitude: 53.6, latitude: 32.0, zoom: 4.9, pitch: 50, bearing: -8 };

/** Zoom that keeps all of Iran (and its tallest columns) in view: 4.9 fits a ~900 × 720 px map at this pitch. */
function fitZoom(width: number, height: number): number {
  const z = VIEW.zoom + Math.log2(Math.min(width / 900, height / 720));
  return Math.max(3.6, Math.min(5.2, z));
}

const hex = (h: string): RGB => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as RGB;
const mix = (a: RGB, b: RGB, t: number): RGB => a.map((v, i) => Math.round(v + (b[i] - v) * t)) as RGB;

/** Diverging lapis ↔ neutral ↔ pomegranate around 0 (±limit saturates). */
function diverging(C: Palette, x: number | null, center: number, limit: number): RGB {
  if (x == null) return C.mapNeutral.map((v) => v - 40) as RGB;
  const t = Math.max(-1, Math.min(1, (x - center) / limit));
  return mix(C.mapNeutral, hex(t < 0 ? C.lapis : C.pomegranate), Math.abs(t));
}

// Iran outline from Natural Earth (world-atlas), so the map stays meaningful even without basemap tiles.
const iran = (() => {
  const topo = countries as unknown as Parameters<typeof feature>[0];
  const fc = feature(topo, (topo as unknown as { objects: { countries: never } }).objects.countries) as unknown as {
    features: { id: string }[];
  };
  return { type: "FeatureCollection", features: fc.features.filter((f) => f.id === "364") };
})();

const METRICS: { key: Metric; label: string }[] = [
  { key: "yoy", label: "تغییر سالانه" },
  { key: "observed", label: "سهم ثبت‌شده" },
  { key: "share", label: "سهم از کل" },
];

export function DemandMap({ cities }: { cities: City[] }) {
  const C = usePalette();
  const router = useRouter();
  const [metric, setMetric] = useState<Metric>("yoy");
  const [hover, setHover] = useState<City | null>(null);
  const [view, setView] = useState<typeof VIEW | null>(null);
  const max = useMemo(() => Math.max(...cities.map((c) => c.forecast)), [cities]);
  const meanObserved = useMemo(() => cities.reduce((s, c) => s + c.observed, 0) / cities.reduce((s, c) => s + c.forecast, 0), [cities]);
  // measure the box once, then mount the map with a zoom that fits it
  const measure = (el: HTMLDivElement | null) => {
    if (el && !view) setView({ ...VIEW, zoom: fitZoom(el.clientWidth, el.clientHeight) });
  };

  const colour = (c: City): [number, number, number, number] => {
    if (metric === "yoy") return [...diverging(C, c.yoy, 0, 0.6), 235];
    if (metric === "observed") return [...diverging(C, c.forecast ? c.observed / c.forecast : null, meanObserved, 0.2), 235];
    return [...hex(C.highlight), Math.round(90 + 165 * Math.sqrt(c.share / (cities[0]?.share || 1)))];
  };

  const layers = [
    new GeoJsonLayer({
      id: "iran",
      data: iran as never,
      stroked: true,
      filled: true,
      getFillColor: C.mapLand,
      getLineColor: C.mapBorder,
      lineWidthMinPixels: 1.2,
      updateTriggers: { getFillColor: C.name, getLineColor: C.name },
    }),
    new ColumnLayer<City>({
      id: "cities",
      data: cities.filter((c) => c.forecast > 0),
      diskResolution: 18,
      radius: 8000,
      extruded: true,
      pickable: true,
      elevationScale: 1,
      getPosition: (c) => [c.long, c.lat],
      getElevation: (c) => 520_000 * Math.sqrt(c.forecast / max),
      getFillColor: colour,
      updateTriggers: { getFillColor: [metric, C.name] },
      onHover: ({ object }) => setHover((object as City) ?? null),
      onClick: ({ object }) => {
        if (object) router.push(`/cities/?c=${(object as City).city_code}`);
      },
    }),
  ];

  const gradient = (a: string, b: string) => `linear-gradient(to left, ${b}, rgb(${C.mapNeutral.join(",")}), ${a})`;

  return (
    <div className="flex flex-col gap-3 xl:relative">
      {/* legend: above the map on narrow screens; on wide ones it floats over the empty west (Iraq/Turkey) */}
      <div className="flex flex-col gap-3 rounded-2xl border border-hairline bg-night/85 p-4 backdrop-blur xl:absolute xl:left-4 xl:top-4 xl:z-10 xl:max-w-xs">
        <div className="text-sm text-ink">ارتفاع ستون = پیش‌بینی آذر ۱۴۰۴</div>
        <div role="radiogroup" aria-label="رنگ ستون‌ها" className="flex gap-1 rounded-xl bg-panel p-1 text-xs">
          {METRICS.map(({ key, label }) => (
            <button
              key={key}
              type="button"
              role="radio"
              aria-checked={metric === key}
              onClick={() => setMetric(key)}
              className={`flex-1 rounded-lg px-2 py-1.5 ${metric === key ? "bg-panel-2 text-ink" : "text-muted hover:text-ink"}`}
            >
              {label}
            </button>
          ))}
        </div>
        {metric === "share" ? (
          <p className="text-[11px] leading-5 text-muted">پررنگ‌تر = سهم بیشتر از کل تقاضای آذر.</p>
        ) : (
          <div>
            <div className="h-2 rounded-full" style={{ background: gradient(C.lapis, C.pomegranate) }} />
            <div className="mt-1 flex justify-between text-[11px] text-muted">
              {metric === "yoy" ? (
                <>
                  <span className="num">+60%</span>
                  <span>بدون تغییر</span>
                  <span className="num">−60%</span>
                </>
              ) : (
                <>
                  <span>جلوتر از میانگین</span>
                  <span className="num">{pct(meanObserved, 0)}</span>
                  <span>عقب‌تر</span>
                </>
              )}
            </div>
          </div>
        )}
        <p className="text-[11px] leading-5 text-muted">
          بکشید تا بچرخد، اسکرول برای زوم، کلیک روی ستون برای صفحه‌ی همان شهر. نقشه‌ی پایه از CARTO و مرز از Natural Earth.
        </p>
      </div>

      <div ref={measure} className="relative overflow-hidden rounded-3xl border border-hairline" style={{ height: "min(72vh, 130vw)", minHeight: 420 }}>
        {view ? (
          <DeckGL initialViewState={view} controller layers={layers} getCursor={({ isHovering }) => (isHovering ? "pointer" : "grab")}>
            <MapLibre key={C.name} mapStyle={C.basemap} attributionControl={{ compact: true }} />
          </DeckGL>
        ) : null}

        {hover ? (
          <div className="pointer-events-none absolute bottom-4 left-4 min-w-60 rounded-2xl border border-hairline bg-night/90 p-4 text-sm backdrop-blur">
            <div className="font-serif text-xl font-bold text-ink">{hover.name_fa}</div>
            <div className="text-xs text-muted">
              {hover.province_fa} <span className="num">· {hover.city_code}</span>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1">
              <dt className="text-muted">پیش‌بینی آذر</dt>
              <dd className="num text-left text-ink">{compact(hover.forecast)}</dd>
              <dt className="text-muted">ثبت‌شده تا ۳۰ آبان</dt>
              <dd className="num text-left text-turquoise-text">
                {compact(hover.observed)} ({pct(hover.forecast ? hover.observed / hover.forecast : null, 0)})
              </dd>
              <dt className="text-muted">آذر ۱۴۰۳</dt>
              <dd className="num text-left text-lapis">{compact(hover.azar_1403)}</dd>
              <dt className="text-muted">تغییر سالانه</dt>
              <dd className="num text-left text-ink">{signedPct(hover.yoy)}</dd>
            </dl>
            <div className="mt-2 text-[11px] text-muted">برای جزئیات کلیک کنید</div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
