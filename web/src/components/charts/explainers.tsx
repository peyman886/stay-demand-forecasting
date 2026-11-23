"use client";

/**
 * Explanatory figures for the method and engineering chapters: one data chart (the whole demand history with
 * the forecast) and hand-drawn SVG diagrams. Diagram colours are CSS theme variables, so they follow the theme.
 */
import type { EChartsOption } from "echarts";
import { EChart, useChartKit } from "@/components/EChart";
import type { DailyRow, Eda } from "@/lib/data";
import { compact, isolate, jalaliOf } from "@/lib/format";

const MONO = "ui-monospace, Consolas, monospace";
const WAR: [string, string] = ["2025-06-12", "2025-07-05"];

// ------------------------------------------------------------------------------------------------ history
/** Demand of every check-in date since Aban 1402 (daily and 7-day mean), then the Azar 1404 forecast. */
export function DailyHistory({ daily, forecast }: { daily: Eda["daily"]; forecast: DailyRow[] }) {
  const { C, ax } = useChartKit();
  const hist = daily.filter((d) => d.y != null);
  const dates = [...hist.map((d) => d.checkin), ...forecast.map((d) => d.checkin)];
  const y = hist.map((d) => d.y as number);
  const mean7 = y.map((_, i) => (i < 6 ? null : y.slice(i - 6, i + 1).reduce((s, v) => s + v, 0) / 7));
  const pad = (n: number) => Array<null>(n).fill(null);
  const holidays = hist.filter((d) => d.is_holiday).map((d) => [d.checkin, d.y as number]);
  const option: EChartsOption = {
    legend: { top: 0, right: 0, data: ["تقاضای هر شب ورود", "میانگین ۷ روزه", "پیش‌بینی آذر ۱۴۰۴", "تعطیل رسمی"] },
    tooltip: {
      trigger: "axis",
      formatter: (raw: unknown) => {
        const ps = raw as { axisValue: string; seriesName: string; value: unknown; marker: string }[];
        const rows = ps
          .filter((p) => p.value != null && p.seriesName !== "تعطیل رسمی")
          .map((p) => `${p.marker}${p.seriesName}: <b>${compact(Array.isArray(p.value) ? (p.value[1] as number) : (p.value as number))}</b>`);
        return [jalaliOf(ps[0].axisValue, true), ...rows].join("<br/>");
      },
    },
    grid: { left: 56, right: 16, top: 44, bottom: 78 },
    xAxis: {
      type: "category",
      data: dates,
      ...ax,
      splitLine: { show: false },
      axisLabel: { ...ax.axisLabel, formatter: (v: string) => jalaliOf(v, true).replace(/^⁧\d+\s|^⁧[۰-۹]+\s/, "⁧"), interval: 60 },
    },
    yAxis: { type: "value", ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => compact(v, 0) } },
    dataZoom: [
      { type: "inside", startValue: dates[dates.length - 240] },
      { type: "slider", height: 22, bottom: 12, startValue: dates[dates.length - 240], borderColor: C.hairline, textStyle: { color: C.muted } },
    ],
    series: [
      {
        name: "تقاضای هر شب ورود",
        type: "line",
        symbol: "none",
        lineStyle: { color: C.lapis, width: 1, opacity: 0.55 },
        itemStyle: { color: C.lapis },
        data: [...y, ...pad(forecast.length)],
        markArea: {
          silent: true,
          itemStyle: { color: C.bandFill },
          label: { color: C.pomegranate, fontSize: 11, formatter: isolate("جنگ خرداد") },
          data: [[{ xAxis: WAR[0] }, { xAxis: WAR[1] }]] as never,
        },
      },
      { name: "میانگین ۷ روزه", type: "line", symbol: "none", lineStyle: { color: C.ink2, width: 2 }, itemStyle: { color: C.ink2 }, data: [...mean7, ...pad(forecast.length)] },
      {
        name: "پیش‌بینی آذر ۱۴۰۴",
        type: "line",
        symbol: "none",
        lineStyle: { color: C.pomegranate, width: 2 },
        itemStyle: { color: C.pomegranate },
        data: [...pad(hist.length), ...forecast.map((d) => d.y_hat)],
      },
      { name: "تعطیل رسمی", type: "scatter", symbolSize: 6, itemStyle: { color: C.highlight }, data: holidays },
    ],
  };
  return <EChart option={option} height={380} ariaLabel="تقاضای هر شب ورود از آبان ۱۴۰۲ تا آذر ۱۴۰۴" />;
}

// ------------------------------------------------------------------------------------------------ helpers
type Box = { x: number; y: number; w: number; h?: number; title: string; sub?: string; tone?: "core" | "out" | "guard" | "muted"; mono?: boolean };

/** Persian (or mixed) labels need a right-to-left isolate inside the LTR svg; pure Latin labels must not get one. */
const bidi = (t: string) => (/[؀-ۿ]/.test(t) ? isolate(t) : t);

function Node({ b }: { b: Box }) {
  const h = b.h ?? 56;
  const stroke =
    b.tone === "guard" ? "var(--pomegranate)" : b.tone === "out" ? "var(--turquoise)" : b.tone === "core" ? "var(--lapis)" : "var(--hairline)";
  return (
    <g>
      <rect x={b.x} y={b.y} width={b.w} height={h} rx={12} style={{ fill: "var(--panel)", stroke, strokeWidth: b.tone && b.tone !== "muted" ? 1.8 : 1.2 }} />
      <text
        x={b.x + b.w / 2}
        y={b.y + (b.sub ? h / 2 - 5 : h / 2 + 5)}
        textAnchor="middle"
        style={{ fill: "var(--ink)", fontSize: 13.5, fontWeight: 600, fontFamily: b.mono ? MONO : undefined }}
      >
        {bidi(b.title)}
      </text>
      {b.sub ? (
        <text x={b.x + b.w / 2} y={b.y + h / 2 + 15} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 12 }}>
          {bidi(b.sub)}
        </text>
      ) : null}
    </g>
  );
}

function ArrowDefs({ id }: { id: string }) {
  return (
    <defs>
      <marker id={id} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0,0 L10,5 L0,10 z" style={{ fill: "var(--muted)" }} />
      </marker>
    </defs>
  );
}

const Arrow = ({ d, id }: { d: string; id: string }) => (
  <path d={d} markerEnd={`url(#${id})`} style={{ fill: "none", stroke: "var(--muted)", strokeWidth: 1.4 }} />
);

function Wide({ children, min = 680 }: { children: React.ReactNode; min?: number }) {
  // dir=ltr: an RTL scroll box would open scrolled to the far end and hide the start of the diagram
  return (
    <div className="overflow-x-auto" dir="ltr">
      <div style={{ minWidth: min }}>{children}</div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ cube
/** The search cube: one layer per city, check-in date across, lead up; one column split into O and R. */
export function CubeDiagram() {
  const cols = 18;
  const rows = 10;
  const cw = 30;
  const ch = 22;
  const x0 = 170;
  const y0 = 70;
  const h = 4; // horizon of the highlighted column
  const col = 11; // highlighted check-in
  const x = (c: number) => x0 + c * cw;
  const y = (r: number) => y0 + (rows - 1 - r) * ch; // lead 0 at the bottom
  const layers = [2, 1];
  const xb = x0 + cols * cw + 12; // bracket column
  return (
    <Wide>
      <svg viewBox="0 0 960 380" className="h-auto w-full" role="img" aria-label="مکعب جست‌وجو: شهر × تاریخ ورود × lead">
        {layers.map((k) => (
          <rect
            key={k}
            x={x0 + k * 22}
            y={y0 - k * 16}
            width={cols * cw}
            height={rows * ch}
            rx={4}
            style={{ fill: "var(--panel-2)", stroke: "var(--hairline)", strokeWidth: 1.2, opacity: 0.9 }}
          />
        ))}
        {Array.from({ length: cols }, (_, c) =>
          Array.from({ length: rows }, (_, r) => {
            const inColumn = c === col;
            const onDiagonal = c - r === 3; // one log day: t − ℓ constant
            const fill = inColumn ? (r >= h ? "var(--turquoise)" : "var(--pomegranate)") : "var(--panel)";
            return (
              <rect
                key={`${c}-${r}`}
                x={x(c) + 1}
                y={y(r) + 1}
                width={cw - 2}
                height={ch - 2}
                rx={3}
                style={{
                  fill,
                  opacity: inColumn ? 0.85 : 1,
                  stroke: onDiagonal ? "var(--saffron-bright)" : "var(--hairline)",
                  strokeWidth: onDiagonal ? 1.6 : 0.8,
                  strokeDasharray: onDiagonal && !inColumn ? "3 2" : undefined,
                }}
              />
            );
          }),
        )}
        {/* axes */}
        <text x={x0 + (cols * cw) / 2} y={y0 + rows * ch + 26} textAnchor="middle" style={{ fill: "var(--ink-2)", fontSize: 13 }}>
          {isolate("تاریخ ورود t (۷۸۲ روز) ←")}
        </text>
        <text x={x0 - 14} y={y(0) + 16} textAnchor="end" style={{ fill: "var(--muted)", fontSize: 12, fontFamily: MONO }}>
          ℓ = 0
        </text>
        <text x={x0 - 14} y={y(rows - 1) + 16} textAnchor="end" style={{ fill: "var(--muted)", fontSize: 12, fontFamily: MONO }}>
          ℓ = 59
        </text>
        <text x={x0 - 14} y={y(5) + 16} textAnchor="end" style={{ fill: "var(--ink-2)", fontSize: 13 }}>
          {isolate("lead ↑")}
        </text>
        <text x={x0 + cols * cw + 56} y={y0 - 34} textAnchor="start" style={{ fill: "var(--ink-2)", fontSize: 13 }}>
          {isolate("شهر c (۳۲۱ لایه) ↗")}
        </text>
        {/* the highlighted column */}
        <line x1={x(col) + cw / 2} x2={x(col) + cw / 2} y1={y0 + rows * ch + 4} y2={y0 + rows * ch + 10} style={{ stroke: "var(--ink)" }} />
        {/* brackets to the right of the grid, tied to the highlighted column by a thin guide */}
        <path d={`M ${x(col + 1)} ${y(h) + ch / 2} H ${xb - 4}`} style={{ stroke: "var(--hairline)", strokeDasharray: "2 3" }} />
        <path d={`M ${xb} ${y(rows - 1) + 2} h 8 V ${y(h) + ch - 2} h -8`} style={{ fill: "none", stroke: "var(--turquoise)", strokeWidth: 1.6 }} />
        <path d={`M ${xb} ${y(h - 1) + 2} h 8 V ${y(0) + ch - 2} h -8`} style={{ fill: "none", stroke: "var(--pomegranate)", strokeWidth: 1.6 }} />
        <text x={x0 + cols * cw + 40} y={y(7) + 10} style={{ fill: "var(--turquoise-text)", fontSize: 13, fontFamily: MONO }}>
          O = tail[c, t, h]
        </text>
        <text x={x0 + cols * cw + 40} y={y(7) + 30} style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("ℓ ≥ h: تا امروز ثبت شده")}
        </text>
        <text x={x0 + cols * cw + 40} y={y(1) + 6} style={{ fill: "var(--pomegranate-text)", fontSize: 13, fontFamily: MONO }}>
          R = tail[c, t, 0] − O
        </text>
        <text x={x0 + cols * cw + 40} y={y(1) + 26} style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("ℓ < h: هنوز نیامده")}
        </text>
        <text x={x0} y={y0 + rows * ch + 52} textAnchor="start" style={{ fill: "var(--saffron-bright)", fontSize: 12.5 }}>
          {isolate("خط‌چین زرد: یک روز جست‌وجو = یک قطر")}
        </text>
      </svg>
    </Wide>
  );
}

// ------------------------------------------------------------------------------------------------ model flow
/** From a snapshot row to the final number and its interval. */
export function ModelFlow() {
  const id = "arrow-model";
  const boxes: Record<string, Box> = {
    row: { x: 16, y: 102, w: 150, title: "سطر snapshot", sub: "ویژگی‌های as-of", tone: "muted" },
    l1: { x: 214, y: 40, w: 168, title: "LightGBM با L1", sub: "میانه‌ی r را می‌خواهد", tone: "core" },
    tw: { x: 214, y: 164, w: 168, title: "LightGBM با Tweedie", sub: "ساختار ضربی، log-link", tone: "core" },
    mean: { x: 428, y: 102, w: 130, title: "میانگین ساده", sub: "r̂ = R̂ / base", tone: "core" },
    cal: { x: 600, y: 102, w: 150, title: "R̂ = r̂ × base × k", sub: "k: ضریب کالیبراسیون", tone: "core" },
    out: { x: 792, y: 64, w: 152, title: "ŷ = O + R̂", sub: "results.csv", tone: "out" },
    band: { x: 792, y: 156, w: 152, title: "بازه‌ی ۸۰٪", sub: "ŷ + z·R̂ (conformal)", tone: "out" },
  };
  return (
    <Wide>
      <svg viewBox="0 0 960 250" className="h-auto w-full" role="img" aria-label="از سطر snapshot تا پیش‌بینی نهایی و بازه">
        <ArrowDefs id={id} />
        <Arrow id={id} d="M 166 122 C 190 122 190 68 212 68" />
        <Arrow id={id} d="M 166 138 C 190 138 190 192 212 192" />
        <Arrow id={id} d="M 382 68 C 405 68 405 122 426 122" />
        <Arrow id={id} d="M 382 192 C 405 192 405 138 426 138" />
        <Arrow id={id} d="M 558 130 L 598 130" />
        <Arrow id={id} d="M 750 122 C 770 122 770 92 790 92" />
        <Arrow id={id} d="M 750 138 C 770 138 770 184 790 184" />
        {Object.values(boxes).map((b) => (
          <Node key={b.title} b={b} />
        ))}
        <text x={480} y={232} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("O از قبل معلوم است و دست نمی‌خورد؛ هر دو مدل فقط سهم R را نسبت به اندازه‌ی شهر (r = R / base) یاد می‌گیرند")}
        </text>
      </svg>
    </Wide>
  );
}

// ------------------------------------------------------------------------------------------------ tree
/** A schematic regression tree and the boosting sum (not the real trees: an illustration of the idea). */
export function TreeSketch() {
  const id = "arrow-tree";
  const q = (x: number, y: number, text: string) => <Node b={{ x, y, w: 190, h: 46, title: text, tone: "core", mono: true }} />;
  const leaf = (x: number, y: number, text: string) => <Node b={{ x, y, w: 112, h: 40, title: text, tone: "out" }} />;
  const label = (x: number, y: number, text: string) => (
    <text x={x} y={y} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 12 }}>
      {text}
    </text>
  );
  return (
    <Wide>
      <svg viewBox="0 0 960 300" className="h-auto w-full" role="img" aria-label="طرحواره‌ی یک درخت تصمیم و جمع درخت‌ها در boosting">
        <ArrowDefs id={id} />
        {q(170, 20, "pickup_rem_rel < 0.6 ?")}
        <Arrow id={id} d="M 220 66 C 200 90 140 96 130 112" />
        <Arrow id={id} d="M 310 66 C 330 90 390 96 400 112" />
        {label(150, 92, "بله")}
        {label(380, 92, "خیر")}
        {q(40, 114, "h < 8 ?")}
        {q(310, 114, "trend_28_56 < 0.8 ?")}
        <Arrow id={id} d="M 90 160 L 70 196" />
        <Arrow id={id} d="M 190 160 L 210 196" />
        <Arrow id={id} d="M 360 160 L 340 196" />
        <Arrow id={id} d="M 460 160 L 480 196" />
        {leaf(14, 198, "r̂ = 0.35")}
        {leaf(156, 198, "r̂ = 0.55")}
        {leaf(284, 198, "r̂ = 0.62")}
        {leaf(426, 198, "r̂ = 0.95")}
        {label(270, 272, isolate("یک درخت: چند سؤال بله/خیر و یک عدد در هر برگ (طرحواره، نه درخت واقعی)"))}

        <line x1={576} x2={576} y1={20} y2={280} style={{ stroke: "var(--hairline)" }} />
        {[0, 1, 2].map((i) => (
          <g key={i} transform={`translate(${610 + i * 92}, 96)`}>
            <path d="M 30 0 L 8 34 M 30 0 L 52 34 M 8 34 L 0 62 M 8 34 L 16 62 M 52 34 L 44 62 M 52 34 L 60 62" style={{ stroke: "var(--lapis)", strokeWidth: 1.6, fill: "none" }} />
            <circle cx={30} cy={0} r={5} style={{ fill: "var(--lapis)" }} />
            <text x={30} y={88} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 12, fontFamily: MONO }}>
              {`tree ${i + 1}`}
            </text>
            {i < 2 ? (
              <text x={76} y={38} textAnchor="middle" style={{ fill: "var(--ink)", fontSize: 20 }}>
                +
              </text>
            ) : null}
          </g>
        ))}
        <text x={892} y={134} textAnchor="middle" style={{ fill: "var(--ink)", fontSize: 18 }}>
          + … + tree 350
        </text>
        {label(768, 44, isolate("boosting: صدها درخت کوچک پشت سر هم"))}
        {label(768, 226, isolate("هر درخت روی خطای باقی‌مانده‌ی درخت‌های قبلی آموزش می‌بیند"))}
        {label(768, 248, isolate("و پیش‌بینی نهایی جمع جواب همه‌ی آن‌هاست"))}
      </svg>
    </Wide>
  );
}

// ------------------------------------------------------------------------------------------------ splits
/** Random k-fold vs rolling origin, on 24 months. */
export function SplitCompare() {
  const months = 24;
  const w = 30;
  const x0 = 60;
  const cell = (x: number, y: number, kind: "train" | "test" | "none", key: string) => (
    <rect
      key={key}
      x={x}
      y={y}
      width={w - 4}
      height={18}
      rx={4}
      style={{ fill: kind === "train" ? "var(--turquoise)" : kind === "test" ? "var(--pomegranate)" : "var(--panel-2)", opacity: kind === "train" ? 0.55 : 1 }}
    />
  );
  const randomTest = new Set([3, 8, 13, 17, 21]);
  const folds = [16, 18, 20, 22];
  return (
    <Wide>
      <svg viewBox="0 0 960 290" className="h-auto w-full" role="img" aria-label="تقسیم تصادفی در برابر rolling-origin">
        <text x={x0 + months * w} y={24} textAnchor="end" style={{ fill: "var(--ink)", fontSize: 14, fontWeight: 600 }}>
          {isolate("تقسیم تصادفی (k-fold معمولی): غلط برای این مسئله")}
        </text>
        {Array.from({ length: months }, (_, m) => cell(x0 + m * w, 36, randomTest.has(m) ? "test" : "train", `r${m}`))}
        <text x={x0 + months * w} y={78} textAnchor="end" style={{ fill: "var(--pomegranate-text)", fontSize: 12.5 }}>
          {isolate("مدل برای پیش‌بینی یک ماه، ماه‌های بعد از آن را هم دیده؛ عدد ارزیابی خوش‌بینانه می‌شود")}
        </text>

        <text x={x0 + months * w} y={120} textAnchor="end" style={{ fill: "var(--ink)", fontSize: 14, fontWeight: 600 }}>
          {isolate("rolling-origin (روش ما): هر fold فقط گذشته را می‌بیند")}
        </text>
        {folds.map((f, i) =>
          Array.from({ length: months }, (_, m) => cell(x0 + m * w, 132 + i * 26, m < f ? "train" : m === f ? "test" : "none", `f${i}-${m}`)),
        )}
        {folds.map((f, i) => (
          <line key={`o${i}`} x1={x0 + f * w - 2} x2={x0 + f * w - 2} y1={130 + i * 26} y2={152 + i * 26} style={{ stroke: "var(--saffron-bright)", strokeWidth: 2 }} />
        ))}
        <text x={x0 - 8} y={262} textAnchor="end" style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("زمان →")}
        </text>
        <rect x={x0} y={252} width={14} height={10} rx={2} style={{ fill: "var(--turquoise)", opacity: 0.55 }} />
        <text x={x0 + 20} y={262} style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("آموزش")}
        </text>
        <rect x={x0 + 80} y={252} width={14} height={10} rx={2} style={{ fill: "var(--pomegranate)" }} />
        <text x={x0 + 100} y={262} style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("تست")}
        </text>
        <line x1={x0 + 160} x2={x0 + 160} y1={250} y2={264} style={{ stroke: "var(--saffron-bright)", strokeWidth: 2 }} />
        <text x={x0 + 168} y={262} style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("origin: آخرین روز معلوم")}
        </text>
      </svg>
    </Wide>
  );
}

// ------------------------------------------------------------------------------------------------ run steps
/** The steps of `sdf all` and what each one writes. */
export function RunSteps() {
  const id = "arrow-run";
  const steps = [
    // seven boxes in 960 px: each output is named by its file; the folders are in the run chapter table
    { cmd: "sdf validate", fa: "چک فرض‌های داده", out: "validation.md" },
    { cmd: "sdf eda", fa: "جدول‌های EDA", out: "eda/*.parquet" },
    { cmd: "sdf backtest", fa: "۱۲ fold + کالیبراسیون", out: "backtest/*" },
    { cmd: "sdf evaluate", fa: "نگاه کسب‌وکاری", out: "business_*" },
    { cmd: "sdf forecast", fa: "مدل نهایی، آذر ۱۴۰۴", out: "results.csv" },
    { cmd: "sdf export", fa: "داده‌ی این سایت", out: "data/*.json" },
    { cmd: "sdf report", fa: "گزارش HTML و PDF", out: "report.html/pdf" },
  ];
  const w = 122;
  const gap = 14;
  return (
    <Wide>
      <svg viewBox="0 0 960 170" className="h-auto w-full" role="img" aria-label="مرحله‌های اجرای pipeline و خروجی هر کدام">
        <ArrowDefs id={id} />
        {steps.map((s, i) => {
          const x = 10 + i * (w + gap);
          return (
            <g key={s.cmd}>
              <Node b={{ x, y: 30, w, title: s.cmd, sub: s.fa, tone: s.cmd === "sdf forecast" ? "out" : "core", mono: true }} />
              {i < steps.length - 1 ? <Arrow id={id} d={`M ${x + w + 2} 58 L ${x + w + gap - 2} 58`} /> : null}
              <text x={x + w / 2} y={112} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 11, fontFamily: MONO }}>
                {s.out}
              </text>
            </g>
          );
        })}
        <text x={480} y={150} textAnchor="middle" style={{ fill: "var(--muted)", fontSize: 12 }}>
          {isolate("sdf all همه را به ترتیب اجرا می‌کند؛ هر مرحله خروجی مرحله‌ی قبل را از روی دیسک می‌خواند")}
        </text>
      </svg>
    </Wide>
  );
}
