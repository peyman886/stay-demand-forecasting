import type { FigureId } from "@/components/Figure";
import { type Eda, loadEda, loadModel, loadOverview, type ModelPayload, type Overview, triangleGrid } from "@/lib/data";

export type AllData = { overview: Overview; eda: Eda; model: ModelPayload };

export const loadAll = async (): Promise<AllData> => {
  const [overview, eda, model] = await Promise.all([loadOverview(), loadEda(), loadModel()]);
  return { overview, eda, model };
};

type Spec = {
  title: string;
  /** how to read it: what each mark is and what it shows */
  caption: string;
  /** the same chart, interactive and in context, on a dashboard page */
  page?: { href: string; label: string };
  select: (d: AllData) => unknown;
};

const FORECAST = { href: "/", label: "در صفحه‌ی آذر در یک نگاه" };
const DATA = { href: "/data/", label: "در صفحه‌ی داده و EDA" };
const MODEL = { href: "/model/", label: "در صفحه‌ی مدل و ارزیابی" };

/** Every chart the docs can embed with `{{figure:id}}`; pages use the same components directly. */
export const FIGURES: Record<FigureId, Spec> = {
  "azar-nights": {
    title: "سی شب آذر ۱۴۰۴: ثبت‌شده + پیش‌بینی",
    caption: "هر ستون یک تاریخ ورود است. بخش فیروزه‌ای O (ثبت‌شده تا ۳۰ آبان) و بخش اناری R̂ (پیش‌بینی باقی‌مانده) است؛ خط عمودی بازه‌ی P10–P90 و خط لاجوردی مقدار واقعی همان روز هفته در آذر ۱۴۰۳.",
    page: FORECAST,
    select: (d) => d.overview.daily,
  },
  "observed-split": {
    title: "چقدر از هر شب از قبل معلوم است",
    caption: "سهم O از پیش‌بینی کل برای چند روز آذر ۱۴۰۴. روزهای اول تقریباً کامل ثبت شده‌اند و اواخر ماه بیشترش هنوز در راه است؛ برای همین خطا با افق رشد می‌کند.",
    page: FORECAST,
    select: (d) => d.overview.daily,
  },
  provinces: {
    title: "پیش‌بینی هر استان در برابر آذر ۱۴۰۳",
    caption: "میله‌ی اناری پیش‌بینی آذر ۱۴۰۴ و میله‌ی لاجوردی مقدار واقعی آذر ۱۴۰۳ است؛ عدد کنار هر میله تغییر سالانه.",
    page: FORECAST,
    select: (d) => d.overview.provinces,
  },
  "pace-by-day": {
    title: "pace هر روز آذر: O امسال و پارسال در افق یکسان",
    caption: "جست‌وجوهای ثبت‌شده‌ی هر روز آذر در cutoff همان سال (۳۰ آبان ۱۴۰۴ و ۳۰ آبان ۱۴۰۳). چهار روز اول (آخر هفته‌ی بلند تا تعطیلی ۳ آذر) بسیار جلوترند ولی نیمه‌ی دوم ماه تقریباً هم‌پای پارسال است؛ برای همین پیش‌بینی کل محتاط‌تر از pace کل (۲۸٪+) است.",
    page: DATA,
    select: (d) => d.eda.pace_by_h,
  },
  triangulation: {
    title: "کل آذر ۱۴۰۴ از هر روش، کنار سابقه‌اش",
    caption: "هر میله عدد یک روش در همان cutoff است و برچسبش WAPE همان روش روی سه fold hold-out. نوار زرد دامنه‌ی محتمل بین مدل نهایی و بالاترین روش کلاسیک است.",
    page: MODEL,
    select: (d) => d.model.triangulation,
  },
  pace: {
    title: "امسال جلوتر از پارسال",
    caption: "مجموع تقاضای آذر که تا هر روز قبل از شروع ماه ثبت شده بود، برای سه سال. در ۳۰ آبان، آذر ۱۴۰۴ حدود ۲۸٪ از آذر ۱۴۰۳ در همان نقطه جلوتر است.",
    page: DATA,
    select: (d) => d.eda.pace,
  },
  lead: {
    title: "بیشتر جست‌وجوها در روزهای آخر می‌آیند",
    caption: "سهم جست‌وجوها بر حسب فاصله تا روز ورود (۳۶۵ روز اخیر). خطوط عمودی سهم تجمعی تا ۷، ۱۴ و ۳۰ روز را نشان می‌دهند.",
    page: DATA,
    select: (d) => d.eda.lead_profile,
  },
  monthly: {
    title: "فصلی بودن: میانگین جست‌وجو برای هر روز ورود",
    caption: "اوج‌ها نوروز و آخر تابستان‌اند؛ آذر (اناری) از ماه‌های آرام است.",
    page: DATA,
    select: (d) => d.eda.monthly,
  },
  "completion-curves": {
    title: "منحنی تکمیل: چه سهمی h روز قبل دیده شده",
    caption: "برای هر ماه، سهم تقاضای نهایی که h روز قبل از ورود ثبت شده بود. دو آذر تقریباً روی هم‌اند (پایداری = قوت pickup ضربی)؛ فروردین زودتر برنامه‌ریزی می‌شود و بعد از جنگ (تیر، خط‌چین) افق کوتاه‌تر شد.",
    page: DATA,
    select: (d) => d.eda.completion,
  },
  "completion-heatmap": {
    title: "منحنی تکمیل همه‌ی ماه‌ها",
    caption: "هر ردیف یک ماه ورود و هر ستون یک افق h؛ رنگ سهم دیده‌شده. الگو از ماهی به ماه دیگر پایدار است، به‌جز نوروز و ماه‌های بعد از جنگ.",
    page: DATA,
    select: (d) => d.eda.completion,
  },
  "search-triangle": {
    title: "مثلث جست‌وجو و قاعده‌ی as-of",
    caption: "هر خانه جست‌وجوهای ملی برای یک تاریخ ورود (افقی) در یک lead (عمودی) است. با لغزنده origin را جابه‌جا کنید: خانه‌هایی که بعد از origin ثبت شده‌اند کم‌رنگ می‌شوند؛ این دقیقاً همان چیزی است که AsOfView از ویژگی‌ها پنهان می‌کند. برای ورودهای بعد از origin، بخش بالای خط‌چین O است و بخش پایین R.",
    page: DATA,
    select: (d) => triangleGrid(d.eda.triangle),
  },
  "weekday-province": {
    title: "اثر روز هفته در هر استان",
    caption: "تقاضای هر روز ورود نسبت به میانگین هفته. پنجشنبه همه‌جا اوج است؛ شدیدتر در البرز، اصفهان و تهران و تقریباً صاف در هرمزگان.",
    page: DATA,
    select: (d) => d.eda.weekday,
  },
  concentration: {
    title: "تمرکز تقاضا",
    caption: "سهم تجمعی جست‌وجوها بر حسب رتبه‌ی شهر. چون WAPE وزن‌دار به حجم است، دقت روی چند ده شهر اول تقریباً کل نمره است.",
    page: DATA,
    select: (d) => d.eda.concentration,
  },
  "log-activity": {
    title: "شوک‌ها روی محور تاریخ جست‌وجو",
    caption: "جست‌وجوی روزانه‌ی کل پلتفرم؛ نقاط اناری روزهای غیرعادی‌اند: افت ۲۳ خرداد و جهش ۲۵ تا ۲۷ خرداد ۱۴۰۴ (جنگ) و افت ۱۵ شهریور (شبیه قطعی لاگ). برای زوم اسکرول کنید.",
    page: DATA,
    select: (d) => d.eda.log_activity,
  },
  validation: {
    title: "فرض‌هایی که DataValidator چک می‌کند",
    caption: "اگر هر کدام رد شود اجرا متوقف می‌شود؛ مهم‌ترینش lead ∈ [0, 59] است که یعنی هر check-in تا ۳۰ آبان کامل است.",
    page: DATA,
    select: (d) => d.eda.validation,
  },
  ladder: {
    title: "نردبان مدل‌ها",
    caption: "WAPE هر روش روی ۹ fold tuning (لاجوردی، برای تصمیم‌گیری) و ۳ fold hold-out (فیروزه‌ای، فقط برای گزارش).",
    page: MODEL,
    select: (d) => d.model.leaderboard,
  },
  folds: {
    title: "خطا در هر ماه backtest",
    caption: "WAPE یا bias هر روش در هر fold ماهانه؛ ستون‌های زرد hold-out هستند. قله‌ی تیر ۱۴۰۴ ماه جنگ است.",
    page: MODEL,
    select: (d) => d.model.folds,
  },
  "fold-timeline": {
    title: "طراحی backtest روی محور زمان",
    caption: "برای هر fold: آموزش از آذر ۱۴۰۲ تا origin (پنجره‌ی رو به رشد) و تست روی کل ماه بعد. ماه‌های زرد hold-out هستند و نوار قرمز بازه‌ی جنگ که از آموزش کنار گذاشته شد.",
    page: MODEL,
    select: (d) => d.model.fold_meta,
  },
  "backtest-replay": {
    title: "بازپخش هر ماه backtest",
    caption: "یک fold را انتخاب کنید: ستون‌ها تقاضای ملی واقعی هر روز (بخش پررنگ = آنچه در origin ثبت شده بود) و خطوط پیش‌بینی هر روش در همان origin. با کلیک روی legend روش‌های دیگر را روشن کنید.",
    page: MODEL,
    select: (d) => ({ replay: d.model.backtest_daily, folds: d.model.folds }),
  },
  horizon: {
    title: "خطا بر حسب افق",
    caption: "WAPE روی foldهای hold-out برای هر افق h. خطا با افق رشد می‌کند چون سهم O کم می‌شود، ولی فاصله‌ی مدل با روش‌های کلاسیک در افق‌های بلند بیشتر است.",
    page: MODEL,
    select: (d) => d.model.horizon,
  },
  "weekday-error": {
    title: "خطا بر حسب روز هفته",
    caption: "WAPE روی foldهای hold-out برای هر روز هفته‌ی ورود. مدل در هر هفت روز از pickup ضربی بهتر است؛ سخت‌ترین روز برایش چهارشنبه است (۱۱٫۹٪).",
    page: MODEL,
    select: (d) => d.model.weekday,
  },
  importance: {
    title: "مدل به چه نگاه می‌کند",
    caption: "سهم gain هر ویژگی (میانگین ۱۲ fold). pickup نسبی و شناسه‌ی شهر در صدرند؛ تقویم، فصل و سطح بقیه را می‌سازند.",
    page: MODEL,
    select: (d) => d.model.importance,
  },
  tiers: {
    title: "خطا بر حسب اندازه‌ی شهر",
    caption: "سهم هر گروه از حجم و از کل خطای مدل نهایی روی hold-out. ده شهر اول ۶۳٪ حجم را دارند و فقط ۵۱٪ خطا را.",
    page: MODEL,
    select: (d) => d.model.tiers,
  },
  coverage: {
    title: "پوشش بازه‌ی P10–P90",
    caption: "هر fold hold-out با بازه‌ای سنجیده شده که بدون همان fold کالیبره شده. هدف ۸۰٪ سلول‌هاست؛ وزن‌دار با حجم بالاتر است چون شهرهای بزرگ پیش‌بینی دقیق‌تری دارند.",
    page: MODEL,
    select: (d) => d.model.coverage,
  },
  aggregation: {
    title: "اثر خوشه کردن روی WAPE",
    caption: "همان پیش‌بینی‌ها، وقتی K شهر بزرگ جدا می‌مانند و بقیه در استان ادغام می‌شوند. کاهش WAPE مکانیکی است (خنثی‌شدن خطاها)؛ برای همین خروجی در سطح شهر است.",
    page: MODEL,
    select: (d) => d.model.aggregation ?? [],
  },
  calibration: {
    title: "ضریب کالیبراسیون k در هر fold tuning",
    caption: "ضریبی که WAPE پیش‌بینی O + k·R̂ را در هر fold کمینه کرده. شش fold از نه بالای ۱ هستند (مدل R را کمی کم‌برآورد می‌کند) و سه fold شوک (تیر، اسفند، مرداد) زیر ۱؛ میانه (۱٫۰۵) به این سه حساس نیست.",
    page: MODEL,
    select: (d) => ({ calibration: d.model.calibration, folds: d.model.fold_meta }),
  },
  ablation: {
    title: "آزمایش‌ها: هر تغییر چقدر کمک کرد",
    caption: "WAPE (درصد) هر نسخه روی ۵ fold tuning و دو جمع وزن‌دار با حجم. حذف بازه‌ی جنگ خطای تیر را نصف کرد؛ نسخه‌ی انتخابی (پررنگ) در ماه‌های عادی بهترین است.",
    page: MODEL,
    select: (d) => d.model.ablation,
  },
  conformal: {
    title: "پهنای بازه‌ی conformal",
    caption: "صدک‌های ۱۰ و ۹۰ خطای نسبی z = (y − ŷ)/R̂ برای هر افق و اندازه‌ی شهر؛ بازه = ŷ + z·R̂. شهرهای بزرگ بازه‌ی باریک‌تر دارند و افق بلند بازه‌ی پهن‌تر.",
    page: MODEL,
    select: (d) => d.model.conformal,
  },
  pipeline: {
    title: "جریان داده در کد",
    caption: "از سه فایل CSV تا results.csv. هر جعبه یک کلاس است؛ نشانگر را روی هر جعبه نگه دارید تا توضیح کوتاهش را ببینید.",
    select: () => null,
  },
  snapshot: {
    title: "یک snapshot در origin",
    caption: "برای هر origin گذشته، ویژگی‌ها فقط از داده‌ی تا همان روز ساخته می‌شوند و برچسب R برای ۳۱ روز بعد از داده‌ی کامل.",
    select: () => null,
  },
};

export const isFigureId = (id: string): id is FigureId => id in FIGURES;
