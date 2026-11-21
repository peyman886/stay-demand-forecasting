/**
 * Hand-drawn SVG diagrams for the docs. Colours come from the CSS theme variables (style={{ fill }}),
 * so they follow light/dark without JavaScript.
 */

type Box = { x: number; y: number; w: number; code: string; fa: string; tone?: "core" | "out" | "guard"; tip: string };

const H = 54;

function Node({ b }: { b: Box }) {
  const stroke = b.tone === "guard" ? "var(--pomegranate)" : b.tone === "out" ? "var(--turquoise)" : b.tone === "core" ? "var(--lapis)" : "var(--hairline)";
  return (
    <g>
      <title>{b.tip}</title>
      <rect x={b.x} y={b.y} width={b.w} height={H} rx={12} style={{ fill: "var(--panel)", stroke, strokeWidth: b.tone ? 1.8 : 1.2 }} />
      <text x={b.x + b.w / 2} y={b.y + 22} textAnchor="middle" style={{ fill: "var(--ink)", fontSize: 13, fontFamily: "ui-monospace, Consolas, monospace", fontWeight: 600 }}>
        {b.code}
      </text>
      <text x={b.x + b.w / 2} y={b.y + 41} textAnchor="middle" direction="rtl" style={{ fill: "var(--muted)", fontSize: 12 }}>
        {b.fa}
      </text>
    </g>
  );
}

function Arrow({ d, dashed = false }: { d: string; dashed?: boolean }) {
  return <path d={d} markerEnd="url(#arrow)" style={{ fill: "none", stroke: "var(--muted)", strokeWidth: 1.4, strokeDasharray: dashed ? "4 4" : undefined }} />;
}

function Lane({ y, h, label }: { y: number; h: number; label: string }) {
  return (
    <g>
      <rect x={8} y={y} width={944} height={h} rx={16} style={{ fill: "var(--panel-2)", opacity: 0.45 }} />
      <text x={940} y={y + 18} textAnchor="start" direction="rtl" style={{ fill: "var(--muted)", fontSize: 12, fontWeight: 600 }}>
        {label}
      </text>
    </g>
  );
}

/** The whole pipeline: data → as-of features → backtest & calibration → outputs. */
export function PipelineDiagram() {
  const boxes: Record<string, Box> = {
    csv: { x: 24, y: 34, w: 140, code: "3 × CSV", fa: "داده‌ی خام", tip: "search_data.csv, evaluation.csv, cities.csv" },
    loader: { x: 200, y: 34, w: 150, code: "CsvDataLoader", fa: "خواندن با schema", tip: "Polars با نوع ستون صریح" },
    valid: { x: 386, y: 34, w: 150, code: "DataValidator", fa: "۱۵ فرض داده", tip: "اگر یکی رد شود اجرا متوقف می‌شود", tone: "guard" },
    cube: { x: 572, y: 34, w: 170, code: "SearchCube", fa: "[شهر × ورود × lead]", tip: "۳۲۱ × ۷۸۲ × ۶۰ با جمع تجمعی lead", tone: "core" },
    asof: { x: 572, y: 154, w: 170, code: "AsOfView(o)", fa: "فقط لاگ تا origin", tip: "هر خواندن آینده LeakageError می‌دهد", tone: "guard" },
    feats: { x: 352, y: 154, w: 180, code: "FeatureBuilder × 8", fa: "ویژگی‌های نسبی", tip: "observed, curve, pickup, level, season, market, calendar, static" },
    label: { x: 778, y: 154, w: 160, code: "LabelBuilder", fa: "y و R (کامل‌ها)", tip: "برچسب فقط برای check-inهای کامل" },
    snap: { x: 132, y: 154, w: 180, code: "SnapshotBuilder", fa: "۲٫۵M سطر، ۲۵۲ origin", tip: "یک سطر برای هر (origin، شهر، افق)" },
    store: { x: 24, y: 274, w: 150, code: "SnapshotStore", fa: "سطرهای آموزش", tip: "checkin ≤ origin، بدون بازه‌ی جنگ" },
    bt: { x: 208, y: 274, w: 160, code: "Backtester", fa: "۱۲ fold ماهانه", tip: "۹ tuning + ۳ hold-out، آموزش از نو در هر fold", tone: "core" },
    model: { x: 402, y: 274, w: 170, code: "MeanEnsemble", fa: "LightGBM L1 + Tweedie", tip: "هدف R/base، وزن base" },
    calib: { x: 606, y: 274, w: 150, code: "Calibration", fa: "k = ۱٫۰۵ + conformal", tip: "ضریب از tuning؛ بازه از خطای out-of-sample" },
    out: { x: 790, y: 274, w: 150, code: "results.csv", fa: "گزارش + داشبورد", tip: "۹٬۶۳۰ سطر، report.pdf، JSON داشبورد", tone: "out" },
  };
  const b = boxes;
  const mid = (k: string) => b[k].y + H / 2;
  return (
    <svg viewBox="0 0 960 360" className="h-auto w-full" role="img" aria-label="نمودار جریان pipeline" direction="ltr">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" style={{ fill: "var(--muted)" }} />
        </marker>
      </defs>
      <Lane y={14} h={96} label="۱. داده" />
      <Lane y={134} h={96} label="۲. ویژگی‌های as-of" />
      <Lane y={254} h={96} label="۳. مدل، ارزیابی، خروجی" />
      <Arrow d={`M${b.csv.x + b.csv.w} ${mid("csv")} H${b.loader.x - 4}`} />
      <Arrow d={`M${b.loader.x + b.loader.w} ${mid("loader")} H${b.valid.x - 4}`} />
      <Arrow d={`M${b.valid.x + b.valid.w} ${mid("valid")} H${b.cube.x - 4}`} />
      <Arrow d={`M${b.cube.x + b.cube.w / 2} ${b.cube.y + H} V${b.asof.y - 4}`} />
      <Arrow d={`M${b.cube.x + b.cube.w} ${mid("cube")} H${b.label.x + b.label.w / 2} V${b.label.y - 4}`} />
      <Arrow d={`M${b.asof.x} ${mid("asof")} H${b.feats.x + b.feats.w + 4}`} />
      <Arrow d={`M${b.feats.x} ${mid("feats")} H${b.snap.x + b.snap.w + 4}`} />
      <Arrow d={`M${b.label.x + b.label.w / 2} ${b.label.y + H} V${b.label.y + H + 12} H${b.snap.x + b.snap.w / 2 + 30} V${b.snap.y + H + 4}`} dashed />
      <Arrow d={`M${b.snap.x + 30} ${b.snap.y + H} V${b.store.y - 4}`} />
      <Arrow d={`M${b.store.x + b.store.w} ${mid("store")} H${b.bt.x - 4}`} />
      <Arrow d={`M${b.bt.x + b.bt.w} ${mid("bt")} H${b.model.x - 4}`} />
      <Arrow d={`M${b.model.x + b.model.w} ${mid("model")} H${b.calib.x - 4}`} />
      <Arrow d={`M${b.calib.x + b.calib.w} ${mid("calib")} H${b.out.x - 4}`} />
      {Object.entries(boxes).map(([k, box]) => (
        <Node key={k} b={box} />
      ))}
      <text x={480} y={356} textAnchor="middle" direction="rtl" style={{ fill: "var(--muted)", fontSize: 11 }}>
        قاب قرمز = محافظ (اعتبارسنجی، ضد نشت) · لاجوردی = هسته‌ی محاسبه · فیروزه‌ای = خروجی · خط‌چین = برچسب‌ها جدا از ویژگی‌ها
      </text>
    </svg>
  );
}

/** One snapshot: features from the known past at origin o, one row per horizon h = 1…31. */
export function SnapshotDiagram() {
  const x0 = 60;
  const xo = 470;
  const step = 13;
  const days = 31;
  return (
    <svg viewBox="0 0 960 230" className="h-auto w-full" role="img" aria-label="یک snapshot در origin" direction="ltr">
      <rect x={x0} y={70} width={xo - x0} height={56} rx={10} style={{ fill: "var(--turquoise)", opacity: 0.18 }} />
      <text x={(x0 + xo) / 2} y={96} textAnchor="middle" direction="rtl" style={{ fill: "var(--ink)", fontSize: 14, fontWeight: 600 }}>
        گذشته‌ی معلوم: هر ویژگی فقط از اینجا
      </text>
      <text x={(x0 + xo) / 2} y={116} textAnchor="middle" direction="rtl" style={{ fill: "var(--muted)", fontSize: 12 }}>
        O، سرعت ورود، منحنی تکمیل، سطح، پارسال، بازار، تقویم
      </text>
      {Array.from({ length: days }, (_, i) => (
        <g key={i}>
          <rect
            x={xo + 10 + i * step}
            y={70}
            width={step - 3}
            height={56}
            rx={3}
            style={{ fill: "var(--pomegranate)", opacity: 0.25 + 0.6 * (i / days) }}
          />
        </g>
      ))}
      <text x={xo + 10 + (days * step) / 2} y={60} textAnchor="middle" direction="rtl" style={{ fill: "var(--ink)", fontSize: 13, fontWeight: 600 }}>
        ۳۱ تاریخ ورود بعدی = ۳۱ سطر برای هر شهر (h = 1…31)
      </text>
      <text x={xo + 10 + (days * step) / 2} y={146} textAnchor="middle" direction="rtl" style={{ fill: "var(--muted)", fontSize: 12 }}>
        برچسب: R = جست‌وجوهایی که بعد از origin برای همان تاریخ می‌آیند (پررنگ‌تر = افق بلندتر، R بزرگ‌تر)
      </text>
      <line x1={xo + 4} x2={xo + 4} y1={36} y2={176} style={{ stroke: "var(--saffron-bright)", strokeWidth: 2.5 }} />
      <text x={xo + 4} y={196} textAnchor="middle" style={{ fill: "var(--saffron-bright)", fontSize: 13, fontWeight: 700 }}>
        origin o
      </text>
      <text x={xo + 4} y={216} textAnchor="middle" direction="rtl" style={{ fill: "var(--muted)", fontSize: 12 }}>
        هر ۳ روز از آذر ۱۴۰۲ + آخر هر ماه (۲۵۲ origin)
      </text>
      <line x1={x0} x2={xo + 14 + days * step} y1={164} y2={164} style={{ stroke: "var(--hairline)", strokeWidth: 1.5 }} />
      <text x={xo + 14 + days * step} y={182} textAnchor="end" style={{ fill: "var(--muted)", fontSize: 12 }}>
        time →
      </text>
    </svg>
  );
}
