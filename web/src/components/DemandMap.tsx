"use client";

import { ColumnLayer, GeoJsonLayer } from "@deck.gl/layers";
import { DeckGL } from "@deck.gl/react";
import { setWorkerUrl } from "maplibre-gl";
import { useMemo, useState } from "react";
import { Map as MapLibre } from "react-map-gl/maplibre";
import { feature } from "topojson-client";
import countries from "world-atlas/countries-50m.json";
import type { MapCity as City } from "@/lib/data";
import { COLORS, compact, signedPct } from "@/lib/format";

type Metric = "yoy" | "share";
type RGB = [number, number, number];

// Copied to /public by scripts/copy-maplibre-worker.mjs: the bundled default URL does not resolve under Turbopack.
setWorkerUrl("/vendor/maplibre-gl-worker.mjs");

const BASEMAP = "https://basemaps.cartocdn.com/gl/dark-matter-nolabels-gl-style/style.json";
const VIEW = { longitude: 53.6, latitude: 32.0, zoom: 4.9, pitch: 50, bearing: -8 };

/** Zoom that keeps all of Iran (and its tallest columns) in view: 4.9 fits a ~900 × 720 px map at this pitch. */
function fitZoom(width: number, height: number): number {
  const z = VIEW.zoom + Math.log2(Math.min(width / 900, height / 720));
  return Math.max(3.6, Math.min(5.2, z));
}

const hex = (h: string): RGB => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as RGB;
const LAPIS = hex(COLORS.lapis);
const POM = hex(COLORS.pomegranate);
const NEUTRAL: RGB = [150, 156, 180];

/** Diverging lapis ↔ grey ↔ pomegranate for YoY change (±60 % saturates). */
function divergingColor(x: number | null): RGB {
  if (x == null) return [90, 96, 125];
  const t = Math.max(-1, Math.min(1, x / 0.6));
  const target = t < 0 ? LAPIS : POM;
  const a = Math.abs(t);
  return NEUTRAL.map((n, i) => Math.round(n + (target[i] - n) * a)) as RGB;
}

// Iran outline from Natural Earth (world-atlas), so the map stays meaningful even without basemap tiles.
const iran = (() => {
  const topo = countries as unknown as Parameters<typeof feature>[0];
  const fc = feature(topo, (topo as unknown as { objects: { countries: never } }).objects.countries) as unknown as {
    features: { id: string }[];
  };
  return { type: "FeatureCollection", features: fc.features.filter((f) => f.id === "364") };
})();

export function DemandMap({ cities }: { cities: City[] }) {
  const [metric, setMetric] = useState<Metric>("yoy");
  const [hover, setHover] = useState<City | null>(null);
  const [view, setView] = useState<typeof VIEW | null>(null);
  const max = useMemo(() => Math.max(...cities.map((c) => c.forecast)), [cities]);
  // measure the box once, then mount the map with a zoom that fits it
  const measure = (el: HTMLDivElement | null) => {
    if (el && !view) setView({ ...VIEW, zoom: fitZoom(el.clientWidth, el.clientHeight) });
  };

  const layers = [
    new GeoJsonLayer({
      id: "iran",
      data: iran as never,
      stroked: true,
      filled: true,
      getFillColor: [30, 38, 80, 90],
      getLineColor: [242, 181, 70, 160],
      lineWidthMinPixels: 1.2,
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
      getFillColor: (c) =>
        metric === "yoy"
          ? [...divergingColor(c.yoy), 235]
          : [...hex(COLORS.saffronBright), Math.round(90 + 165 * Math.sqrt(c.share / (cities[0]?.share || 1)))],
      updateTriggers: { getFillColor: metric },
      onHover: ({ object }) => setHover((object as City) ?? null),
    }),
  ];

  return (
    <div className="flex flex-col gap-3 xl:relative">
      {/* legend: above the map on narrow screens; on wide ones it floats over the empty west (Iraq/Turkey) */}
      <div className="flex flex-col gap-3 rounded-2xl border border-hairline bg-night/85 p-4 backdrop-blur xl:absolute xl:left-4 xl:top-4 xl:z-10 xl:max-w-xs">
        <div className="text-sm text-ink">ارتفاع ستون = پیش‌بینی آذر ۱۴۰۴</div>
        <div role="radiogroup" aria-label="رنگ ستون‌ها" className="flex gap-1 rounded-xl bg-panel p-1 text-xs">
          {(
            [
              ["yoy", "تغییر نسبت به آذر ۱۴۰۳"],
              ["share", "سهم از کل"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              role="radio"
              aria-checked={metric === key}
              onClick={() => setMetric(key)}
              className={`flex-1 rounded-lg px-2 py-1.5 ${metric === key ? "bg-panel-2 text-ink" : "text-muted hover:text-ink"}`}
            >
              {label}
            </button>
          ))}
        </div>
        {metric === "yoy" ? (
          <div>
            <div
              className="h-2 rounded-full"
              style={{ background: `linear-gradient(to left, ${COLORS.pomegranate}, rgb(${NEUTRAL.join(",")}), ${COLORS.lapis})` }}
            />
            <div className="mt-1 flex justify-between text-[11px] text-muted">
              <span className="num">+60%</span>
              <span>بدون تغییر</span>
              <span className="num">−60%</span>
            </div>
          </div>
        ) : null}
        <p className="text-[11px] leading-5 text-muted">بکشید تا بچرخد، اسکرول برای زوم. نقشه‌ی پایه از CARTO و مرز از Natural Earth.</p>
      </div>

      <div
        ref={measure}
        className="relative overflow-hidden rounded-3xl border border-hairline"
        style={{ height: "min(72vh, 130vw)", minHeight: 420 }}
      >
        {view ? (
          <DeckGL initialViewState={view} controller layers={layers} getCursor={({ isHovering }) => (isHovering ? "pointer" : "grab")}>
            <MapLibre mapStyle={BASEMAP} attributionControl={{ compact: true }} />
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
              <dd className="num text-left text-turquoise">{compact(hover.observed)}</dd>
              <dt className="text-muted">آذر ۱۴۰۳</dt>
              <dd className="num text-left text-lapis">{compact(hover.azar_1403)}</dd>
              <dt className="text-muted">تغییر سالانه</dt>
              <dd className="num text-left text-ink">{signedPct(hover.yoy)}</dd>
            </dl>
          </div>
        ) : null}
      </div>
    </div>
  );
}
