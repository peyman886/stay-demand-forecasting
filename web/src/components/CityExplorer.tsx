"use client";

import type { EChartsOption } from "echarts";
import { useEffect, useMemo, useState } from "react";
import { axis, EChart } from "@/components/EChart";
import type { CitiesPayload, City } from "@/lib/data";
import { COLORS, compact, fa, jalaliOf, pct, signedPct } from "@/lib/format";

function codeFromUrl(cities: City[]): number | null {
  const q = Number(new URLSearchParams(window.location.search).get("c"));
  return cities.some((c) => c.city_code === q) ? q : null;
}

export function CityExplorer({ data }: { data: CitiesPayload }) {
  const { cities, dates, jalali, history_start } = data;
  const [code, setCode] = useState(cities[0].city_code);
  useEffect(() => {
    const fromUrl = codeFromUrl(cities);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sync once from the URL after hydration
    if (fromUrl != null) setCode(fromUrl);
  }, [cities]);
  const [query, setQuery] = useState("");
  const city = cities.find((c) => c.city_code === code) ?? cities[0];

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q
      ? cities.filter((c) => c.name_fa.includes(q) || c.name_en.toLowerCase().includes(q) || String(c.city_code).includes(q))
      : cities;
    return list.slice(0, 60);
  }, [cities, query]);

  const select = (c: number) => {
    setCode(c);
    window.history.replaceState(null, "", `?c=${c}`);
  };

  // history (last 120 days) followed by the 30 forecast days on one time axis
  const histDates = useMemo(() => {
    const start = new Date(history_start + "T00:00:00Z");
    return Array.from({ length: 120 }, (_, i) => new Date(start.getTime() + i * 864e5).toISOString().slice(0, 10));
  }, [history_start]);
  const axisDates = [...histDates, ...dates];
  const nHist = histDates.length;
  const pad = (arr: (number | null)[], before: number, after: number) => [
    ...Array(before).fill(null),
    ...arr,
    ...Array(after).fill(null),
  ];
  const hist = city.history.y ?? [];
  const lastYear = city.history.y_last_year ?? [];

  const BAND = "بازه‌ی P10–P90";
  const BAND_FILL = "rgba(225,74,98,0.16)";
  type AxisParam = { dataIndex: number; seriesName: string; marker: string; value: number | null };
  const tooltipFormatter = (raw: unknown) => {
    const params = raw as AxisParam[];
    const i = params[0]?.dataIndex ?? 0;
    const rows = params
      .filter((p) => p.seriesName !== BAND && p.value != null)
      .map((p) => `${p.marker}${p.seriesName}: <b>${compact(p.value)}</b>`);
    const k = i - nHist;
    if (k >= 0) rows.push(`<span style="color:${COLORS.muted}">${BAND}: ${compact(city.daily.q_lo[k])} تا ${compact(city.daily.q_hi[k])}</span>`);
    return [jalaliOf(axisDates[i]), ...rows].join("<br/>");
  };

  const option: EChartsOption = {
    grid: { left: 56, right: 20, top: 44, bottom: 60 },
    legend: {
      top: 0,
      right: 0,
      data: ["تقاضای واقعی", "پارسال (همان روز هفته)", "ثبت‌شده تا ۳۰ آبان", "پیش‌بینی", BAND],
    },
    tooltip: { trigger: "axis", formatter: tooltipFormatter },
    dataZoom: [{ type: "inside", start: 45, end: 100 }, { type: "slider", height: 18, bottom: 8, start: 45, end: 100, borderColor: COLORS.hairline, textStyle: { color: COLORS.muted }, labelFormatter: (_: number, v: string) => jalaliOf(v) }],
    xAxis: { type: "category", data: axisDates, ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: string) => jalaliOf(v) }, splitLine: { show: false } },
    yAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      {
        name: BAND,
        type: "line",
        stack: "band",
        symbol: "none",
        lineStyle: { opacity: 0 },
        itemStyle: { color: "rgba(225,74,98,0.45)" }, // legend swatch
        data: pad(city.daily.q_lo, nHist, 0),
      },
      {
        name: BAND,
        type: "line",
        stack: "band",
        symbol: "none",
        lineStyle: { opacity: 0 },
        itemStyle: { color: "rgba(225,74,98,0.45)" },
        areaStyle: { color: BAND_FILL },
        data: pad(city.daily.q_hi.map((v, i) => v - city.daily.q_lo[i]), nHist, 0),
      },
      {
        name: "پارسال (همان روز هفته)",
        type: "line",
        symbol: "none",
        lineStyle: { color: COLORS.lapis, width: 1.4, opacity: 0.8 },
        itemStyle: { color: COLORS.lapis },
        data: lastYear.slice(0, nHist + dates.length),
      },
      {
        name: "تقاضای واقعی",
        type: "line",
        symbol: "none",
        lineStyle: { color: COLORS.ink2, width: 1.6 },
        itemStyle: { color: COLORS.ink2 },
        data: pad(hist, 0, dates.length),
      },
      {
        name: "ثبت‌شده تا ۳۰ آبان",
        type: "bar",
        barWidth: "55%",
        itemStyle: { color: COLORS.turquoise, borderRadius: [2, 2, 0, 0] },
        data: pad(city.daily.obs, nHist, 0),
      },
      {
        name: "پیش‌بینی",
        type: "line",
        symbol: "circle",
        symbolSize: 5,
        lineStyle: { color: COLORS.pomegranate, width: 2.2 },
        itemStyle: { color: COLORS.pomegranate, borderColor: COLORS.panel, borderWidth: 1.5 },
        data: pad(city.daily.y_hat, nHist, 0),
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: COLORS.saffronBright, type: "solid", width: 1 },
          label: { formatter: "۳۰ آبان", color: COLORS.saffronBright },
          data: [{ xAxis: nHist - 1 }],
        },
      },
    ],
  };

  return (
    <div className="grid gap-8 xl:grid-cols-[18rem_1fr]">
      <aside className="flex flex-col gap-3">
        <label className="text-sm text-muted" htmlFor="city-search">
          جست‌وجوی شهر
        </label>
        <input
          id="city-search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="نام یا کد شهر"
          className="rounded-xl border border-hairline bg-panel px-3 py-2 text-ink placeholder:text-muted"
        />
        <ul className="max-h-[60vh] overflow-y-auto rounded-xl border border-hairline bg-panel/50 p-1 text-sm" role="listbox" aria-label="شهرها">
          {filtered.map((c) => (
            <li key={c.city_code}>
              <button
                role="option"
                aria-selected={c.city_code === code}
                onClick={() => select(c.city_code)}
                className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-start ${
                  c.city_code === code ? "bg-panel-2 text-ink" : "text-ink-2 hover:bg-panel-2/60"
                }`}
              >
                <span className="truncate">{c.name_fa}</span>
                <span className="num shrink-0 text-xs text-muted">{compact(c.forecast)}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <section className="min-w-0">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-serif text-3xl font-bold text-ink">{city.name_fa}</h2>
            <div className="text-sm text-muted">
              {city.province_fa} · <span className="ltr">{city.name_en}</span> · کد <span className="num">{city.city_code}</span>
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-x-8 gap-y-1 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-muted">پیش‌بینی آذر</dt>
              <dd className="num text-xl font-bold text-pomegranate">{compact(city.forecast)}</dd>
            </div>
            <div>
              <dt className="text-muted">ثبت‌شده</dt>
              <dd className="num text-xl font-bold text-turquoise">{pct(city.observed / city.forecast, 0)}</dd>
            </div>
            <div>
              <dt className="text-muted">آذر ۱۴۰۳</dt>
              <dd className="num text-xl font-bold text-lapis">{compact(city.azar_1403)}</dd>
            </div>
            <div>
              <dt className="text-muted">تغییر سالانه</dt>
              <dd className="num text-xl font-bold text-ink">{signedPct(city.yoy)}</dd>
            </div>
          </dl>
        </div>
        <div className="mt-6 rounded-3xl border border-hairline bg-panel/70 p-4">
          <EChart option={option} height={430} ariaLabel={`تاریخچه و پیش‌بینی ${city.name_fa}`} />
        </div>
        <p className="mt-3 text-sm leading-7 text-muted">
          سمت چپ خط {fa(30)} آبان تقاضای واقعی {fa(120)} روز اخیر است و سمت راست آذر {fa(1404)}: ستون فیروزه‌ای آنچه تا حالا ثبت
          شده، خط اناری پیش‌بینی کل و نوار کم‌رنگ بازه‌ی {fa(80)} درصدی هر روز (conformal، از خطای واقعی backtest). خط لاجوردی
          همان روز هفته در سال قبل است.
        </p>
        <p className="sr-only">{jalali.join(" ")}</p>
      </section>
    </div>
  );
}
