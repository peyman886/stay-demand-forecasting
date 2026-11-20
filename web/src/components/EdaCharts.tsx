"use client";

import type { EChartsOption } from "echarts";
import { axis, EChart } from "@/components/EChart";
import type { Eda } from "@/lib/data";
import { COLORS, compact, jalaliOf, monthFa, pct } from "@/lib/format";

const WEEK = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];
const PROVINCES_FA: Record<string, string> = {
  Tehran: "تهران", Mazandaran: "مازندران", Gilan: "گیلان", Hormozgan: "هرمزگان",
  "Razavi Khorasan": "خراسان رضوی", Alborz: "البرز", Isfahan: "اصفهان", All: "کل کشور",
};
const BLUES = ["#1a2150", "#24357a", "#2f4aa3", "#4466cc", "#6a8ae6", "#9db4f2", "#d7e2fb"];

function Panel({ title, note, children }: { title: string; note: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-hairline bg-panel/60 p-4 sm:p-6">
      <h2 className="font-serif text-2xl font-bold text-ink">{title}</h2>
      <p className="mb-3 mt-1 max-w-3xl text-sm leading-7 text-muted">{note}</p>
      {children}
    </section>
  );
}

export function EdaCharts({ eda }: { eda: Eda }) {
  const pace = [1402, 1403, 1404].map((y) => eda.pace.filter((p) => p.year === y).sort((a, b) => b.days_before - a.days_before));
  const paceOption: EChartsOption = {
    legend: { data: ["آذر ۱۴۰۲", "آذر ۱۴۰۳", "آذر ۱۴۰۴"], right: 0 },
    tooltip: { trigger: "axis", valueFormatter: (v) => compact(v as number) },
    xAxis: { type: "category", data: pace[2].map((p) => `${p.days_before}`), name: "روز مانده به ۱ آذر", nameLocation: "middle", nameGap: 28, ...axis, splitLine: { show: false } },
    yAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: pace.map((rows, i) => ({
      name: `آذر ${["۱۴۰۲", "۱۴۰۳", "۱۴۰۴"][i]}`,
      type: "line" as const,
      symbol: "none",
      lineStyle: { width: i === 2 ? 3 : 2, color: [COLORS.lapis, COLORS.turquoise, COLORS.pomegranate][i] },
      itemStyle: { color: [COLORS.lapis, COLORS.turquoise, COLORS.pomegranate][i] },
      data: pace[2].map((p) => rows.find((r) => r.days_before === p.days_before)?.observed ?? null),
    })),
  };

  const monthly = eda.monthly.filter((m) => m.days >= 28);
  const monthlyOption: EChartsOption = {
    tooltip: { trigger: "axis", valueFormatter: (v) => compact(v as number) },
    grid: { left: 56, right: 16, top: 20, bottom: 64 },
    xAxis: { type: "category", data: monthly.map((m) => monthFa(m.jalali_month)), ...axis, axisLabel: { ...axis.axisLabel, rotate: 45, fontSize: 10 }, splitLine: { show: false } },
    yAxis: { type: "value", name: "جست‌وجو در هر روز ورود", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [{
      type: "bar",
      barWidth: "62%",
      data: monthly.map((m) => ({ value: m.y_per_day, itemStyle: { color: m.jalali_month.startsWith("Azar") ? COLORS.pomegranate : COLORS.lapis, borderRadius: [3, 3, 0, 0] } })),
    }],
  };

  const lead = eda.lead_profile;
  const leadOption: EChartsOption = {
    tooltip: { trigger: "axis", formatter: (p: unknown) => {
      const i = (p as { dataIndex: number }[])[0].dataIndex;
      return `lead ${lead[i].lead} روز<br/>سهم: ${pct(lead[i].share_last_365)}<br/>تجمعی: ${pct(lead[i].cum_last_365, 0)}`;
    } },
    xAxis: { type: "category", data: lead.map((l) => String(l.lead)), name: "lead time (روز)", nameLocation: "middle", nameGap: 28, ...axis, splitLine: { show: false } },
    yAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [{ type: "bar", barWidth: "70%", itemStyle: { color: COLORS.turquoise, borderRadius: [2, 2, 0, 0] }, data: lead.map((l) => l.share_last_365),
      markLine: { silent: true, symbol: "none", lineStyle: { color: COLORS.saffronBright, type: "solid" }, label: { color: COLORS.saffronBright, formatter: (p) => String(p.name) },
        data: [7, 30].map((k) => ({ xAxis: String(k), name: `${pct(lead[k - 1].cum_last_365, 0)} تا ${k} روز` })) } }],
  };

  const months = eda.completion.months;
  const comp = eda.completion.rows;
  const compOption: EChartsOption = {
    tooltip: { trigger: "item", formatter: (p: unknown) => {
      const v = (p as { value: [number, number, number] }).value;
      return `${monthFa(months[v[1]])} · h=${v[0] + 1}<br/>دیده‌شده: <b>${pct(v[2], 0)}</b>`;
    } },
    grid: { left: 120, right: 70, top: 10, bottom: 40 },
    xAxis: { type: "category", data: Array.from({ length: 30 }, (_, i) => String(i + 1)), name: "h (روز قبل از ورود)", nameLocation: "middle", nameGap: 26, ...axis, splitLine: { show: false } },
    yAxis: { type: "category", data: months.map(monthFa), ...axis, axisLabel: { ...axis.axisLabel, fontSize: 10 }, splitLine: { show: false } },
    visualMap: { min: 0, max: 1, calculable: false, orient: "vertical", right: 0, top: "middle", itemHeight: 140, text: ["100%", "0%"], inRange: { color: [...BLUES].reverse() }, textStyle: { color: COLORS.muted } },
    series: [{ type: "heatmap", data: comp.map((r) => [r.h - 1, months.indexOf(r.month), r.share_observed]), itemStyle: { borderColor: COLORS.panel, borderWidth: 1 } }],
  };

  const tri = eda.triangle;
  const triDates = [...new Set(tri.map((t) => t.checkin))];
  const maxTri = Math.max(...tri.map((t) => t.searches));
  const triOption: EChartsOption = {
    tooltip: { trigger: "item" },
    grid: { left: 50, right: 70, top: 10, bottom: 50 },
    xAxis: { type: "category", data: triDates, ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, fontSize: 10, formatter: (v: string) => jalaliOf(v) } },
    yAxis: { type: "category", data: Array.from({ length: 60 }, (_, i) => String(i)), name: "lead", ...axis, splitLine: { show: false } },
    visualMap: { min: 0, max: Math.log1p(maxTri), show: false, inRange: { color: [COLORS.panel, "#2f4aa3", "#6a8ae6", COLORS.saffronBright] } },
    series: [{ type: "heatmap", data: tri.map((t) => [triDates.indexOf(t.checkin), t.lead, Math.log1p(t.searches)]), progressive: 0,
      tooltip: { formatter: (p: unknown) => {
        const v = (p as { value: [number, number, number] }).value;
        return `ورود ${jalaliOf(triDates[v[0]])}<br/>lead ${v[1]} روز<br/>${compact(Math.expm1(v[2]))} جست‌وجو`;
      } } }],
  };

  const provinces = [...new Set(eda.weekday.map((w) => w.province))];
  const wkOption: EChartsOption = {
    tooltip: { trigger: "item", formatter: (p: unknown) => {
      const v = (p as { value: [number, number, number] }).value;
      return `${PROVINCES_FA[provinces[v[1]]] ?? provinces[v[1]]} · ${WEEK[v[0]]}<br/>${v[2].toFixed(2)}× میانگین هفته`;
    } },
    grid: { left: 100, right: 70, top: 10, bottom: 30 },
    xAxis: { type: "category", data: WEEK, ...axis, splitLine: { show: false } },
    yAxis: { type: "category", data: provinces.map((p) => PROVINCES_FA[p] ?? p), ...axis, splitLine: { show: false } },
    visualMap: { min: 0.6, max: 1.6, orient: "vertical", right: 0, top: "middle", itemHeight: 120, text: ["1.6×", "0.6×"], inRange: { color: [COLORS.lapis, "#3a4378", COLORS.pomegranate] }, textStyle: { color: COLORS.muted } },
    series: [{ type: "heatmap", data: eda.weekday.map((w) => [w.dow, provinces.indexOf(w.province), w.ratio]),
      label: { show: true, color: COLORS.ink, fontSize: 10, formatter: (p) => (p.value as number[])[2].toFixed(2) }, itemStyle: { borderColor: COLORS.panel, borderWidth: 2, borderRadius: 4 } }],
  };

  const act = eda.log_activity;
  const actOption: EChartsOption = {
    tooltip: { trigger: "axis", formatter: (p: unknown) => {
      const a = act[(p as { dataIndex: number }[])[0].dataIndex];
      return `${jalaliOf(a.log_date, true)}<br/>${compact(a.searches)} جست‌وجو${a.anomaly ? " · روز غیرعادی" : ""}`;
    } },
    dataZoom: [{ type: "inside" }],
    xAxis: { type: "category", data: act.map((a) => a.log_date), ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: string) => jalaliOf(v, true) }, splitLine: { show: false } },
    yAxis: { type: "value", ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => compact(v, 0) } },
    series: [
      { name: "جست‌وجو در روز", type: "line", symbol: "none", lineStyle: { color: COLORS.lapis, width: 1.3 }, itemStyle: { color: COLORS.lapis }, data: act.map((a) => a.searches) },
      { name: "روز غیرعادی", type: "scatter", symbolSize: 8, itemStyle: { color: COLORS.pomegranate, borderColor: COLORS.panel, borderWidth: 1.5 },
        data: act.map((a) => (a.anomaly ? a.searches : null)) },
    ],
  };

  const conc = eda.concentration;
  const concOption: EChartsOption = {
    tooltip: { trigger: "axis", formatter: (p: unknown) => {
      const i = (p as { dataIndex: number }[])[0].dataIndex;
      return `${conc[i].rank}. ${conc[i].name_fa}<br/>سهم: ${pct(conc[i].share)}<br/>تجمعی: ${pct(conc[i].cum_share, 0)}`;
    } },
    xAxis: { type: "category", data: conc.map((c) => String(c.rank)), name: "رتبه‌ی شهر", nameLocation: "middle", nameGap: 28, ...axis, splitLine: { show: false } },
    yAxis: { type: "value", max: 1, ...axis, axisLabel: { ...axis.axisLabel, formatter: (v: number) => pct(v, 0) } },
    series: [{ type: "line", symbol: "none", areaStyle: { color: "rgba(28,154,142,0.15)" }, lineStyle: { color: COLORS.turquoise, width: 2 }, data: conc.map((c) => c.cum_share) }],
  };

  return (
    <div className="flex flex-col gap-8">
      <Panel title="امسال جلوتر از پارسال" note="آنچه از کل تقاضای آذر تا هر روز قبل از شروع ماه ثبت شده بود. در ۳۰ آبان، آذر ۱۴۰۴ حدود ۲۸٪ از آذر ۱۴۰۳ جلوتر است؛ این «pace» یکی از ویژگی‌های مدل است.">
        <EChart option={paceOption} height={340} ariaLabel="pace آذر سه سال" />
      </Panel>
      <div className="grid gap-8 xl:grid-cols-2">
        <Panel title="بیشتر جست‌وجوها دیر می‌رسند" note="سهم جست‌وجوها بر حسب فاصله تا روز ورود (۳۶۵ روز اخیر). بیش از نیمی در هفته‌ی آخر می‌آیند؛ پس برای اواخر آذر بیشتر تقاضا هنوز ثبت نشده است.">
          <EChart option={leadOption} height={320} ariaLabel="توزیع lead time" />
        </Panel>
        <Panel title="فصل‌ها" note="میانگین جست‌وجو برای هر روز ورود در هر ماه جلالی. اوج نوروز و آخر تابستان؛ آذر (اناری) از ماه‌های آرام است.">
          <EChart option={monthlyOption} height={320} ariaLabel="فصلی بودن ماهانه" />
        </Panel>
      </div>
      <Panel title="منحنی تکمیل در هر ماه" note="چند درصد تقاضای نهایی h روز قبل از ورود دیده شده بود. الگو از ماهی به ماه دیگر پایدار است — دلیل قوت روش‌های pickup — به‌جز نوروز (برنامه‌ریزی زودتر) و ماه‌های بعد از جنگ خرداد ۱۴۰۴ (افق کوتاه‌تر).">
        <EChart option={compOption} height={560} ariaLabel="heatmap منحنی تکمیل" />
      </Panel>
      <Panel title="مثلث جست‌وجو" note="هر خانه: جست‌وجوهای ملی برای یک تاریخ ورود (محور افقی، ۱۲۰ روز اخیر) در یک lead مشخص (محور عمودی). نوارهای عمودی روشن پنجشنبه‌ها و شب‌های قبل از تعطیلی‌اند.">
        <EChart option={triOption} height={420} ariaLabel="مثلث تاریخ ورود در lead" />
      </Panel>
      <div className="grid gap-8 xl:grid-cols-2">
        <Panel title="روز هفته در هر استان" note="تقاضای هر روز ورود نسبت به میانگین هفته. پنجشنبه همه‌جا اوج است ولی شدتش فرق می‌کند: در البرز ۲٫۱ برابر میانگین و در اصفهان و تهران حدود ۱٫۶ تا ۱٫۷؛ در هرمزگان (کیش و قشم) الگوی هفتگی تقریباً صاف است.">
          <EChart option={wkOption} height={340} ariaLabel="اثر روز هفته به تفکیک استان" />
        </Panel>
        <Panel title="تمرکز تقاضا" note="سهم تجمعی جست‌وجوها بر حسب رتبه‌ی شهر (۸۰ شهر اول). WAPE وزن‌دار است؛ پس دقت روی همین چند ده شهر تقریباً کل نمره است.">
          <EChart option={concOption} height={340} ariaLabel="منحنی تمرکز" />
        </Panel>
      </div>
      <Panel title="شوک‌ها روی محور تاریخ جست‌وجو" note="جست‌وجوی روزانه‌ی کل پلتفرم. روز ۲۳ خرداد ۱۴۰۴ (شروع جنگ) افت و ۲۵ تا ۲۷ خرداد جهش ۲ تا ۳ برابری (موج خروج از تهران) دیده می‌شود؛ افت ۱۵ شهریور شبیه قطعی لاگ است. برای زوم اسکرول کنید.">
        <EChart option={actOption} height={320} ariaLabel="جست‌وجوی روزانه و روزهای غیرعادی" />
      </Panel>
    </div>
  );
}
