import Link from "next/link";
import { TriangulationChart } from "@/components/charts/forecast";
import {
  AblationChart,
  AggregationChart,
  BacktestReplay,
  CalibrationChart,
  ConformalChart,
  CoverageChart,
  FoldsChart,
  FoldTimeline,
  HorizonChart,
  ImportanceChart,
  LadderChart,
  TiersChart,
  WeekdayErrorChart,
} from "@/components/charts/model";
import { Panel } from "@/components/charts/Panel";
import { SectionNav } from "@/components/SectionNav";
import { loadModel, loadOverview } from "@/lib/data";
import { faPct } from "@/lib/format";

export const metadata = { title: "مدل و ارزیابی" };

const SECTIONS = [
  { id: "ladder", label: "مقایسه" },
  { id: "backtest", label: "backtest" },
  { id: "errors", label: "خطا کجاست" },
  { id: "decisions", label: "تصمیم‌ها" },
  { id: "uncertainty", label: "عدم‌قطعیت" },
  { id: "output", label: "خروجی" },
  { id: "leakage", label: "نشت داده" },
];

const LEAKAGE = [
  ["جست‌وجوی بعد از origin در ویژگی‌ها", "همه‌ی ویژگی‌ها فقط از AsOfView خوانده می‌شوند؛ هر خواندن آینده LeakageError می‌دهد و تست invariance آن را ثابت می‌کند."],
  ["برچسب آینده یا ناقص در آموزش", "هر fold فقط سطرهای checkin ≤ origin را می‌بیند؛ برچسب‌ها جدا در LabelBuilder ساخته می‌شوند."],
  ["آماره‌های fit‌شده روی کل داده", "منحنی تکمیل، سطح، رشد و shrinkage برای هر origin از نو حساب می‌شوند."],
  ["split تصادفی", "فقط rolling-origin زمانی، یک fold برای هر ماه جلالی."],
  ["tuning روی تست", "تصمیم‌ها روی ۹ fold؛ آذر ۱۴۰۳، مهر و آبان ۱۴۰۴ فقط برای گزارش."],
  ["رویدادهای آینده", "فقط تقویم رسمی از پیش معلوم؛ تعطیلی‌های آلودگی آذر ۱۴۰۴ استفاده نشد."],
  ["کالیبره کردن روی هدف", "ضریب k از foldهای tuning و بازه از خطای out-of-sample؛ هیچ عددی روی آذر ۱۴۰۴ تنظیم نشد."],
  ["دوبار شمردن O", "اعتبارسنجی ثابت می‌کند evaluation.csv و search_data.csv هیچ هم‌پوشانی ندارند."],
];

export default async function ModelPage() {
  const [m, o] = await Promise.all([loadModel(), loadOverview()]);
  return (
    <div className="flex flex-col gap-8">
      <header className="max-w-3xl">
        <h1 className="font-serif text-4xl font-bold text-ink">مدل چقدر خوب است؟</h1>
        <p className="mt-3 leading-8 text-ink-2">
          برای جواب صادقانه، موقعیت «۳۰ آبان» را دوازده بار در گذشته بازسازی کردیم: آخرین روز هر ماه ایستادیم، فقط با داده‌ی تا
          آن روز آموزش دادیم و کل ماه بعد را پیش‌بینی کردیم. مدل نهایی روی ماه‌های کنار گذاشته‌شده{" "}
          <span className="text-ink">{faPct(o.kpis.wape_holdout)}</span> <span className="ltr">WAPE</span> دارد و روی آذر ۱۴۰۳
          به‌تنهایی <span className="text-ink">{faPct(o.kpis.wape_azar_1403)}</span>.{" "}
          <Link href="/docs/validation/" className="underline decoration-hairline underline-offset-4 hover:text-ink">
            جزئیات طراحی ارزیابی
          </Link>
        </p>
      </header>
      <SectionNav sections={SECTIONS} />

      <Panel id="ladder" title="نردبان مدل‌ها" note="WAPE هر روش روی foldهای tuning (برای تصمیم‌گیری) و hold-out (فقط برای گزارش). هر روش در هر fold فقط داده‌ی تا آخرین روز ماه قبل را دیده است." more={{ href: "/docs/models/", label: "مدل‌ها در مستندات" }}>
        <LadderChart leaderboard={m.leaderboard} />
      </Panel>

      <div id="backtest" className="flex scroll-mt-24 flex-col gap-8">
        <Panel title="طراحی backtest روی محور زمان" note="برای هر fold: آموزش از آذر ۱۴۰۲ تا origin (پنجره‌ی رو به رشد، مدل از نو) و تست روی کل ماه بعد. ماه‌های زرد hold-out هستند و نوار قرمز بازه‌ی جنگ که از آموزش کنار گذاشته شد.">
          <FoldTimeline folds={m.fold_meta} />
        </Panel>
        <Panel title="بازپخش هر ماه" note="یک ماه را انتخاب کنید (نقطه‌ی زرد = hold-out). ستون‌ها تقاضای ملی واقعی‌اند و بخش پررنگشان آنچه در origin ثبت شده بود؛ خطوط پیش‌بینی هر روش در همان origin. روش‌های دیگر را از legend روشن کنید.">
          <BacktestReplay replay={m.backtest_daily} folds={m.folds} />
        </Panel>
        <Panel title="خطا در هر ماه" note="WAPE یا bias هر fold. ستون‌های زرد hold-out هستند؛ قله‌ی تیر ۱۴۰۴ ماه جنگ است و صادقانه در جدول مانده.">
          <FoldsChart folds={m.folds} />
        </Panel>
      </div>

      <div id="errors" className="grid scroll-mt-24 gap-8 xl:grid-cols-2">
        <Panel title="بر حسب افق" note="روی foldهای hold-out. خطا با افق رشد می‌کند چون سهم O کم می‌شود؛ فاصله‌ی مدل با روش‌های کلاسیک در افق‌های بلند بیشتر است.">
          <HorizonChart horizon={m.horizon} />
        </Panel>
        <Panel title="بر حسب روز هفته" note="مدل در هر هفت روز از pickup ضربی بهتر است؛ چهارشنبه برایش سخت‌ترین روز است.">
          <WeekdayErrorChart weekday={m.weekday} />
        </Panel>
        <Panel title="شهرهای بزرگ و کوچک" note="سهم هر گروه از حجم و از خطای مدل نهایی (hold-out). شهرهای کوچک خطای نسبی بالاتری دارند ولی سهمشان از نمره کم است.">
          <TiersChart tiers={m.tiers} />
        </Panel>
        <Panel title="مدل به چه نگاه می‌کند" note="سهم gain هر ویژگی (میانگین ۱۲ fold). pickup نسبی و شناسه‌ی شهر در صدرند.">
          <ImportanceChart importance={m.importance} />
        </Panel>
      </div>

      <div id="decisions" className="flex scroll-mt-24 flex-col gap-8">
        <Panel title="آزمایش‌ها: هر تغییر چقدر کمک کرد" note="WAPE (درصد) هر نسخه روی ۵ fold tuning، و جمع وزن‌دار با حجم با و بدون fold جنگ. حذف بازه‌ی جنگ از آموزش خطای تیر را نصف کرد؛ نسخه‌ی انتخابی (پررنگ) در ماه‌های عادی بهترین است." more={{ href: "/docs/models/", label: "چرا این نسخه؟" }}>
          <AblationChart ablation={m.ablation} />
        </Panel>
        <Panel title="ضریب کالیبراسیون" note="ضریب k که WAPE پیش‌بینی O + k·R̂ را در هر fold tuning کمینه کرده. میانه اعمال می‌شود تا foldهای شوک (تیر، اسفند، مرداد) تصمیم را نکشند.">
          <CalibrationChart calibration={m.calibration} folds={m.fold_meta} />
        </Panel>
      </div>

      <div id="uncertainty" className="grid scroll-mt-24 gap-8 xl:grid-cols-2">
        <Panel title="پهنای بازه‌ی P10–P90" note="بازه از صدک‌های خطای نسبی out-of-sample ساخته می‌شود (Mondrian conformal): برای هر افق و اندازه‌ی شهر جدا. بازه = ŷ + z·R̂.">
          <ConformalChart conformal={m.conformal} />
        </Panel>
        <Panel title="پوشش بازه" note="هر fold hold-out با بازه‌ای سنجیده شده که بدون همان fold کالیبره شده؛ هدف ۸۰٪.">
          <CoverageChart coverage={m.coverage} />
        </Panel>
      </div>

      <div id="output" className="grid scroll-mt-24 gap-8 xl:grid-cols-2">
        <Panel title="عدد آذر ۱۴۰۴ از هر روش" note="مدل نهایی محتاط‌ترین عدد را می‌دهد؛ با سابقه‌ی bias هر روش در backtest سازگار است. دامنه‌ی محتمل بین مدل نهایی و بالاترین روش کلاسیک است.">
          <TriangulationChart rows={m.triangulation} />
        </Panel>
        <Panel title="اگر شهرها را خوشه می‌کردیم" note="WAPE همان پیش‌بینی‌ها وقتی K شهر بزرگ جدا می‌مانند و بقیه در استان ادغام می‌شوند. کاهش مکانیکی است؛ برای همین خروجی در سطح شهر است.">
          {m.aggregation ? <AggregationChart aggregation={m.aggregation} /> : null}
        </Panel>
      </div>

      <section id="leakage" className="scroll-mt-24 rounded-3xl border border-hairline bg-panel/60 p-4 shadow-[var(--shadow)] sm:p-6">
        <h2 className="font-serif text-2xl font-bold text-ink">نشت داده: کجاها ممکن بود و چه کردیم</h2>
        <dl className="mt-4 grid gap-x-8 gap-y-4 sm:grid-cols-2">
          {LEAKAGE.map(([risk, guard]) => (
            <div key={risk} className="border-r-2 border-turquoise pr-3">
              <dt className="font-medium text-ink">{risk}</dt>
              <dd className="mt-1 text-sm leading-7 text-ink-2">{guard}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}
