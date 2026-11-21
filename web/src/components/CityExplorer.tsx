"use client";

import type { EChartsOption } from "echarts";
import { useEffect, useMemo, useState } from "react";
import { EChart, useChartKit } from "@/components/EChart";
import type { CitiesPayload, City } from "@/lib/data";
import { compact, fa, jalaliOf, pct, signedPct } from "@/lib/format";

type Sort = "forecast" | "growth" | "name";

function codeFromUrl(cities: City[]): number | null {
  const q = Number(new URLSearchParams(window.location.search).get("c"));
  return cities.some((c) => c.city_code === q) ? q : null;
}

/** Daily Azar forecast of one city as CSV (UTF-8 with BOM so Excel shows Persian correctly). */
function downloadCsv(city: City, dates: string[], jalali: string[]) {
  const rows = dates.map((d, i) =>
    [d, jalali[i], city.daily.obs[i], city.daily.y_hat[i], city.daily.q_lo[i], city.daily.q_hi[i]].join(","),
  );
  const csv = "﻿" + ["checkin,jalali,observed_by_cutoff,predicted_demand,p10,p90", ...rows].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `forecast_${city.city_code}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export function CityExplorer({ data }: { data: CitiesPayload }) {
  const { C, ax } = useChartKit();
  const { cities, dates, jalali, history_start } = data;
  const [code, setCode] = useState(cities[0].city_code);
  useEffect(() => {
    const fromUrl = codeFromUrl(cities);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sync once from the URL after hydration
    if (fromUrl != null) setCode(fromUrl);
  }, [cities]);
  // the quick search (CommandPalette) switches city in place while this page is open
  useEffect(() => {
    const onSelect = (e: Event) => setCode((e as CustomEvent<number>).detail);
    window.addEventListener("select-city", onSelect);
    return () => window.removeEventListener("select-city", onSelect);
  }, []);
  const [query, setQuery] = useState("");
  const [province, setProvince] = useState("همه");
  const [sort, setSort] = useState<Sort>("forecast");
  const city = cities.find((c) => c.city_code === code) ?? cities[0];
  const rank = cities.findIndex((c) => c.city_code === city.city_code) + 1;
  const provinces = useMemo(() => ["همه", ...new Set(cities.map((c) => c.province_fa))], [cities]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = cities.filter(
      (c) =>
        (province === "همه" || c.province_fa === province) &&
        (!q || c.name_fa.includes(q) || c.name_en.toLowerCase().includes(q) || String(c.city_code).includes(q)),
    );
    const sorted =
      sort === "growth"
        ? [...list].filter((c) => c.yoy != null && c.forecast >= 5000).sort((a, b) => (b.yoy ?? 0) - (a.yoy ?? 0))
        : sort === "name"
          ? [...list].sort((a, b) => a.name_fa.localeCompare(b.name_fa, "fa"))
          : list;
    return sorted.slice(0, 80);
  }, [cities, query, province, sort]);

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
  const pad = (arr: (number | null)[], before: number, after: number) => [...Array(before).fill(null), ...arr, ...Array(after).fill(null)];
  const hist = city.history.y ?? [];
  const lastYear = city.history.y_last_year ?? [];

  const BAND = "بازه‌ی P10–P90";
  type AxisParam = { dataIndex: number; seriesName: string; marker: string; value: number | null };
  const tooltipFormatter = (raw: unknown) => {
    const params = raw as AxisParam[];
    const i = params[0]?.dataIndex ?? 0;
    const rows = params.filter((p) => p.seriesName !== BAND && p.value != null).map((p) => `${p.marker}${p.seriesName}: <b>${compact(p.value)}</b>`);
    const k = i - nHist;
    if (k >= 0) rows.push(`<span style="color:${C.muted}">${BAND}: ${compact(city.daily.q_lo[k])} تا ${compact(city.daily.q_hi[k])}</span>`);
    return [jalaliOf(axisDates[i]), ...rows].join("<br/>");
  };

  const option: EChartsOption = {
    grid: { left: 56, right: 20, top: 44, bottom: 60 },
    legend: { top: 0, right: 0, data: ["تقاضای واقعی", "پارسال (همان روز هفته)", "ثبت‌شده تا ۳۰ آبان", "پیش‌بینی", BAND] },
    tooltip: { trigger: "axis", formatter: tooltipFormatter },
    dataZoom: [
      { type: "inside", start: 45, end: 100 },
      {
        type: "slider",
        height: 18,
        bottom: 8,
        start: 45,
        end: 100,
        borderColor: C.hairline,
        textStyle: { color: C.muted },
        fillerColor: C.name === "dark" ? "rgba(106,120,230,0.18)" : "rgba(85,99,214,0.14)",
        dataBackground: { lineStyle: { color: C.muted }, areaStyle: { color: C.panel2 } },
        labelFormatter: (_: number, v: string) => jalaliOf(v),
      },
    ],
    xAxis: { type: "category", data: axisDates, ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: string) => jalaliOf(v) }, splitLine: { show: false } },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      { name: BAND, type: "line", stack: "band", symbol: "none", lineStyle: { opacity: 0 }, itemStyle: { color: C.bandStroke }, data: pad(city.daily.q_lo, nHist, 0) },
      {
        name: BAND,
        type: "line",
        stack: "band",
        symbol: "none",
        lineStyle: { opacity: 0 },
        itemStyle: { color: C.bandStroke },
        areaStyle: { color: C.bandFill },
        data: pad(city.daily.q_hi.map((v, i) => v - city.daily.q_lo[i]), nHist, 0),
      },
      { name: "پارسال (همان روز هفته)", type: "line", symbol: "none", lineStyle: { color: C.lapis, width: 1.4, opacity: 0.8 }, itemStyle: { color: C.lapis }, data: lastYear.slice(0, nHist + dates.length) },
      { name: "تقاضای واقعی", type: "line", symbol: "none", lineStyle: { color: C.ink2, width: 1.6 }, itemStyle: { color: C.ink2 }, data: pad(hist, 0, dates.length) },
      { name: "ثبت‌شده تا ۳۰ آبان", type: "bar", barWidth: "55%", itemStyle: { color: C.turquoise, borderRadius: [2, 2, 0, 0] }, data: pad(city.daily.obs, nHist, 0) },
      {
        name: "پیش‌بینی",
        type: "line",
        symbol: "circle",
        symbolSize: 5,
        lineStyle: { color: C.pomegranate, width: 2.2 },
        itemStyle: { color: C.pomegranate, borderColor: C.panel, borderWidth: 1.5 },
        data: pad(city.daily.y_hat, nHist, 0),
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: C.highlight, type: "solid", width: 1 },
          label: { formatter: "۳۰ آبان", color: C.highlight },
          data: [{ xAxis: nHist - 1 }],
        },
      },
    ],
  };

  const chip = (active: boolean) =>
    `shrink-0 rounded-lg px-2.5 py-1 text-xs transition-colors ${active ? "bg-panel-2 text-ink" : "text-muted hover:text-ink"}`;

  return (
    <div className="grid gap-8 xl:grid-cols-[19rem_1fr]">
      <aside className="flex flex-col gap-3">
        <label className="text-sm text-muted" htmlFor="city-search">
          جست‌وجوی شهر
        </label>
        <input
          id="city-search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="نام فارسی یا انگلیسی، یا کد شهر"
          className="rounded-xl border border-hairline bg-panel px-3 py-2 text-ink placeholder:text-muted"
        />
        <div role="radiogroup" aria-label="استان" className="flex flex-wrap gap-1">
          {provinces.map((p) => (
            <button key={p} type="button" role="radio" aria-checked={province === p} onClick={() => setProvince(p)} className={chip(province === p)}>
              {p}
            </button>
          ))}
        </div>
        <div role="radiogroup" aria-label="مرتب‌سازی" className="flex items-center gap-1 text-xs text-muted">
          <span className="ml-1">مرتب‌سازی:</span>
          {(
            [
              ["forecast", "پیش‌بینی"],
              ["growth", "رشد سالانه"],
              ["name", "نام"],
            ] as const
          ).map(([k, label]) => (
            <button key={k} type="button" role="radio" aria-checked={sort === k} onClick={() => setSort(k)} className={chip(sort === k)}>
              {label}
            </button>
          ))}
        </div>
        <ul className="max-h-[60vh] overflow-y-auto rounded-xl border border-hairline bg-panel/50 p-1 text-sm" role="listbox" aria-label="شهرها">
          {filtered.length === 0 ? <li className="px-3 py-4 text-muted">شهری با این مشخصات پیدا نشد؛ عبارت دیگری امتحان کنید.</li> : null}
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
                <span className="flex shrink-0 items-baseline gap-2">
                  {sort === "growth" ? (
                    <span className={`num text-xs ${(c.yoy ?? 0) >= 0 ? "text-turquoise-text" : "text-pomegranate-text"}`}>{signedPct(c.yoy)}</span>
                  ) : null}
                  <span className="num text-xs text-muted">{compact(c.forecast)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        {sort === "growth" ? <p className="text-xs text-muted">فقط شهرهای با بیش از ۵ هزار جست‌وجوی پیش‌بینی‌شده.</p> : null}
      </aside>

      <section className="min-w-0">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-serif text-3xl font-bold text-ink">{city.name_fa}</h2>
            <div className="text-sm text-muted">
              {city.province_fa} · <span className="ltr">{city.name_en}</span> · کد <span className="num">{city.city_code}</span> · رتبه‌ی{" "}
              {fa(rank)} از {fa(cities.length)}
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-x-8 gap-y-1 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-muted">پیش‌بینی آذر</dt>
              <dd className="num text-xl font-bold text-pomegranate-text">{compact(city.forecast)}</dd>
            </div>
            <div>
              <dt className="text-muted">ثبت‌شده تا ۳۰ آبان</dt>
              <dd className="num text-xl font-bold text-turquoise-text">{pct(city.observed / city.forecast, 0)}</dd>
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
        <div className="mt-6 rounded-3xl border border-hairline bg-panel/70 p-4 shadow-[var(--shadow)]">
          <EChart option={option} height={430} ariaLabel={`تاریخچه و پیش‌بینی ${city.name_fa}`} />
        </div>
        <div className="mt-3 flex flex-wrap items-start justify-between gap-3">
          <p className="max-w-3xl text-sm leading-7 text-muted">
            سمت چپ خط {fa(30)} آبان تقاضای واقعی {fa(120)} روز اخیر است و سمت راست آذر {fa(1404)}: ستون فیروزه‌ای آنچه تا حالا ثبت
            شده، خط اناری پیش‌بینی کل و نوار کم‌رنگ بازه‌ی {fa(80)} درصدی هر روز (conformal، از خطای واقعی backtest). خط لاجوردی
            همان روز هفته در سال قبل است.
          </p>
          <button
            type="button"
            onClick={() => downloadCsv(city, dates, jalali)}
            className="shrink-0 rounded-xl border border-hairline bg-panel px-3 py-2 text-sm text-ink-2 hover:bg-panel-2 hover:text-ink"
          >
            دانلود پیش‌بینی روزانه (CSV)
          </button>
        </div>
      </section>
    </div>
  );
}
