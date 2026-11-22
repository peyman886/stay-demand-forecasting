import type { FigureId } from "@/components/Figure";
import {
  type Eda,
  type FeaturesPayload,
  loadEda,
  loadFeatures,
  loadModel,
  loadOverview,
  type ModelPayload,
  type Overview,
  triangleGrid,
} from "@/lib/data";
import { GROUP_FA, type FeatureGroup } from "@/lib/featureInfo";

export type AllData = { overview: Overview; eda: Eda; model: ModelPayload; features: FeaturesPayload };

export const loadAll = async (): Promise<AllData> => {
  const [overview, eda, model, features] = await Promise.all([loadOverview(), loadEda(), loadModel(), loadFeatures()]);
  return { overview, eda, model, features };
};

const EXAMPLE_NOTE =
  "همه‌ی اعداد از داده‌ی واقعی تا ۳۰ آبان‌اند. sdf export این سطر را قدم‌به‌قدم دوباره حساب می‌کند و با خروجی SnapshotBuilder (همان چیزی که مدل می‌بیند) مقایسه می‌کند؛ اگر یک رقم فرق کند export خطا می‌دهد.";

const example = (group: FeatureGroup): Spec => ({
  title: `مثال عددی: گروه «${GROUP_FA[group]}»`,
  caption: EXAMPLE_NOTE,
  select: (d) => d.features,
});

type Spec = {
  title: string;
  /** how to read it: what each mark is and what it shows */
  caption: string;
  select: (d: AllData) => unknown;
};


/** Every chart the docs can embed with `{{figure:id}}`; pages use the same components directly. */
export const FIGURES: Record<FigureId, Spec> = {
  "azar-nights": {
    title: "سی شب آذر ۱۴۰۴: ثبت‌شده + پیش‌بینی",
    caption: "هر ستون یک تاریخ ورود است. بخش فیروزه‌ای O (ثبت‌شده تا ۳۰ آبان) و بخش اناری R̂ (پیش‌بینی باقی‌مانده) است؛ خط عمودی بازه‌ی P10–P90 و خط لاجوردی مقدار واقعی همان روز هفته در آذر ۱۴۰۳.",
    select: (d) => d.overview.daily,
  },
  "observed-split": {
    title: "چقدر از هر شب از قبل معلوم است",
    caption: "سهم O از پیش‌بینی کل برای چند روز آذر ۱۴۰۴. روزهای اول تقریباً کامل ثبت شده‌اند و اواخر ماه بیشترش هنوز در راه است؛ برای همین خطا با افق رشد می‌کند.",
    select: (d) => d.overview.daily,
  },
  provinces: {
    title: "پیش‌بینی هر استان در برابر آذر ۱۴۰۳",
    caption: "میله‌ی اناری پیش‌بینی آذر ۱۴۰۴ و میله‌ی لاجوردی مقدار واقعی آذر ۱۴۰۳ است؛ عدد کنار هر میله تغییر سالانه.",
    select: (d) => d.overview.provinces,
  },
  "pace-by-day": {
    title: "pace هر روز آذر: O امسال و پارسال در افق یکسان",
    caption: "جست‌وجوهای ثبت‌شده‌ی هر روز آذر در cutoff همان سال (۳۰ آبان ۱۴۰۴ و ۳۰ آبان ۱۴۰۳). چهار روز اول (آخر هفته‌ی بلند تا تعطیلی ۳ آذر) بسیار جلوترند ولی نیمه‌ی دوم ماه تقریباً هم‌پای پارسال است؛ برای همین پیش‌بینی کل محتاط‌تر از pace کل (۲۸٪+) است.",
    select: (d) => d.eda.pace_by_h,
  },
  triangulation: {
    title: "کل آذر ۱۴۰۴ از هر روش، کنار سابقه‌اش",
    caption: "هر میله عدد یک روش در همان cutoff است و برچسبش WAPE همان روش روی سه fold hold-out. نوار زرد دامنه‌ی محتمل بین مدل نهایی و بالاترین روش کلاسیک است.",
    select: (d) => d.model.triangulation,
  },
  pace: {
    title: "امسال جلوتر از پارسال",
    caption: "مجموع تقاضای آذر که تا هر روز قبل از شروع ماه ثبت شده بود، برای سه سال. در ۳۰ آبان، آذر ۱۴۰۴ حدود ۲۸٪ از آذر ۱۴۰۳ در همان نقطه جلوتر است.",
    select: (d) => d.eda.pace,
  },
  lead: {
    title: "بیشتر جست‌وجوها در روزهای آخر می‌آیند",
    caption: "سهم جست‌وجوها بر حسب فاصله تا روز ورود (۳۶۵ روز اخیر). خطوط عمودی سهم تجمعی تا ۷، ۱۴ و ۳۰ روز را نشان می‌دهند.",
    select: (d) => d.eda.lead_profile,
  },
  monthly: {
    title: "فصلی بودن: میانگین جست‌وجو برای هر روز ورود",
    caption: "اوج‌ها نوروز و آخر تابستان‌اند؛ آذر (اناری) از ماه‌های آرام است.",
    select: (d) => d.eda.monthly,
  },
  "completion-curves": {
    title: "منحنی تکمیل: چه سهمی h روز قبل دیده شده",
    caption: "برای هر ماه، سهم تقاضای نهایی که h روز قبل از ورود ثبت شده بود. دو آذر تقریباً روی هم‌اند (پایداری = قوت pickup ضربی)؛ فروردین زودتر برنامه‌ریزی می‌شود و بعد از جنگ (تیر، خط‌چین) افق کوتاه‌تر شد.",
    select: (d) => d.eda.completion,
  },
  "completion-heatmap": {
    title: "منحنی تکمیل همه‌ی ماه‌ها",
    caption: "هر ردیف یک ماه ورود و هر ستون یک افق h؛ رنگ سهم دیده‌شده. الگو از ماهی به ماه دیگر پایدار است، به‌جز نوروز و ماه‌های بعد از جنگ.",
    select: (d) => d.eda.completion,
  },
  "search-triangle": {
    title: "مثلث جست‌وجو و قاعده‌ی as-of",
    caption: "هر خانه جست‌وجوهای ملی برای یک تاریخ ورود (افقی) در یک lead (عمودی) است. با لغزنده origin را جابه‌جا کنید: خانه‌هایی که بعد از origin ثبت شده‌اند کم‌رنگ می‌شوند؛ این دقیقاً همان چیزی است که AsOfView از ویژگی‌ها پنهان می‌کند. برای ورودهای بعد از origin، بخش بالای خط‌چین O است و بخش پایین R.",
    select: (d) => triangleGrid(d.eda.triangle),
  },
  "weekday-province": {
    title: "اثر روز هفته در هر استان",
    caption: "تقاضای هر روز ورود نسبت به میانگین هفته. پنجشنبه همه‌جا اوج است؛ شدیدتر در البرز، اصفهان و تهران و تقریباً صاف در هرمزگان.",
    select: (d) => d.eda.weekday,
  },
  concentration: {
    title: "تمرکز تقاضا",
    caption: "سهم تجمعی جست‌وجوها بر حسب رتبه‌ی شهر. چون WAPE وزن‌دار به حجم است، دقت روی چند ده شهر اول تقریباً کل نمره است.",
    select: (d) => d.eda.concentration,
  },
  "log-activity": {
    title: "شوک‌ها روی محور تاریخ جست‌وجو",
    caption: "جست‌وجوی روزانه‌ی کل پلتفرم؛ نقاط اناری روزهای غیرعادی‌اند: افت ۲۳ خرداد و جهش ۲۵ تا ۲۷ خرداد ۱۴۰۴ (جنگ) و افت ۱۵ شهریور (شبیه قطعی لاگ). برای زوم اسکرول کنید.",
    select: (d) => d.eda.log_activity,
  },
  validation: {
    title: "فرض‌هایی که DataValidator چک می‌کند",
    caption: "اگر هر کدام رد شود اجرا متوقف می‌شود؛ مهم‌ترینش lead ∈ [0, 59] است که یعنی هر check-in تا ۳۰ آبان کامل است.",
    select: (d) => d.eda.validation,
  },
  ladder: {
    title: "نردبان مدل‌ها",
    caption: "WAPE هر روش روی ۹ fold tuning (لاجوردی، برای تصمیم‌گیری) و ۳ fold hold-out (فیروزه‌ای، فقط برای گزارش).",
    select: (d) => d.model.leaderboard,
  },
  folds: {
    title: "خطا در هر ماه backtest",
    caption: "WAPE یا bias هر روش در هر fold ماهانه؛ ستون‌های زرد hold-out هستند. قله‌ی تیر ۱۴۰۴ ماه جنگ است.",
    select: (d) => d.model.folds,
  },
  "fold-timeline": {
    title: "طراحی backtest روی محور زمان",
    caption: "برای هر fold: آموزش از آذر ۱۴۰۲ تا origin (پنجره‌ی رو به رشد) و تست روی کل ماه بعد. ماه‌های زرد hold-out هستند و نوار قرمز بازه‌ی جنگ که از آموزش کنار گذاشته شد.",
    select: (d) => d.model.fold_meta,
  },
  "backtest-replay": {
    title: "بازپخش هر ماه backtest",
    caption: "یک fold را انتخاب کنید: ستون‌ها تقاضای ملی واقعی هر روز (بخش پررنگ = آنچه در origin ثبت شده بود) و خطوط پیش‌بینی هر روش در همان origin. با کلیک روی legend روش‌های دیگر را روشن کنید.",
    select: (d) => ({ replay: d.model.backtest_daily, folds: d.model.folds }),
  },
  horizon: {
    title: "خطا بر حسب افق",
    caption: "WAPE روی foldهای hold-out برای هر افق h. خطا با افق رشد می‌کند چون سهم O کم می‌شود، ولی فاصله‌ی مدل با روش‌های کلاسیک در افق‌های بلند بیشتر است.",
    select: (d) => d.model.horizon,
  },
  "weekday-error": {
    title: "خطا بر حسب روز هفته",
    caption: "WAPE روی foldهای hold-out برای هر روز هفته‌ی ورود. مدل در هر هفت روز از pickup ضربی بهتر است؛ سخت‌ترین روز برایش چهارشنبه است (۱۱٫۹٪).",
    select: (d) => d.model.weekday,
  },
  importance: {
    title: "مدل به چه نگاه می‌کند",
    caption: "سهم gain هر ویژگی (میانگین ۱۲ fold). pickup نسبی و شناسه‌ی شهر در صدرند؛ تقویم، فصل و سطح بقیه را می‌سازند.",
    select: (d) => d.model.importance,
  },
  tiers: {
    title: "خطا بر حسب اندازه‌ی شهر",
    caption: "سهم هر گروه از حجم و از کل خطای مدل نهایی روی hold-out. ده شهر اول ۶۳٪ حجم را دارند و فقط ۵۱٪ خطا را.",
    select: (d) => d.model.tiers,
  },
  coverage: {
    title: "پوشش بازه‌ی P10–P90",
    caption: "هر fold hold-out با بازه‌ای سنجیده شده که بدون همان fold کالیبره شده. هدف ۸۰٪ سلول‌هاست؛ وزن‌دار با حجم بالاتر است چون شهرهای بزرگ پیش‌بینی دقیق‌تری دارند.",
    select: (d) => d.model.coverage,
  },
  aggregation: {
    title: "اثر خوشه کردن روی WAPE",
    caption: "همان پیش‌بینی‌ها، وقتی K شهر بزرگ جدا می‌مانند و بقیه در استان ادغام می‌شوند. کاهش WAPE مکانیکی است (خنثی‌شدن خطاها)؛ برای همین خروجی در سطح شهر است.",
    select: (d) => d.model.aggregation ?? [],
  },
  calibration: {
    title: "ضریب کالیبراسیون k در هر fold tuning",
    caption: "ضریبی که WAPE پیش‌بینی O + k·R̂ را در هر fold کمینه کرده. شش fold از نه بالای ۱ هستند (مدل R را کمی کم‌برآورد می‌کند) و سه fold شوک (تیر، اسفند، مرداد) زیر ۱؛ میانه (۱٫۰۵) به این سه حساس نیست.",
    select: (d) => ({ calibration: d.model.calibration, folds: d.model.fold_meta }),
  },
  ablation: {
    title: "آزمایش‌ها: هر تغییر چقدر کمک کرد",
    caption: "WAPE (درصد) هر نسخه روی ۵ fold tuning و دو جمع وزن‌دار با حجم. حذف بازه‌ی جنگ خطای تیر را نصف کرد؛ نسخه‌ی انتخابی (پررنگ) در ماه‌های عادی بهترین است.",
    select: (d) => d.model.ablation,
  },
  conformal: {
    title: "پهنای بازه‌ی conformal",
    caption: "صدک‌های ۱۰ و ۹۰ خطای نسبی z = (y − ŷ)/R̂ برای هر افق و اندازه‌ی شهر؛ بازه = ŷ + z·R̂. شهرهای بزرگ بازه‌ی باریک‌تر دارند و افق بلند بازه‌ی پهن‌تر.",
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
  "fe-timeline": {
    title: "پنجره‌های زمانی: هر ویژگی کدام روزها را جمع می‌زند",
    caption:
      "هر ستون جست‌وجوهای یک روز (log date) برای همین یک تاریخ ورود است. زیر هر ستون، عدد اول روزِ ماه و عدد دوم lead است: چند روز قبل از ورود. ستون‌های فیروزه‌ای تا origin ثبت شده‌اند. ستون‌های خط‌چینِ اناری هنوز نیامده‌اند و ارتفاعشان فقط برای حس مقیاس، همان روزِ هفته‌ی قبل است. کروشه‌های پایین نشان می‌دهند هر ویژگی کدام روزها را جمع می‌زند.",
    select: (d) => d.features,
  },
  "fe-booking": {
    title: "منحنی رزرو یک تاریخ ورود",
    caption:
      "فیروزه‌ای: جست‌وجوهای تاریخ ورود مثال که تا origin دیده‌ایم. لاجوردی: همان روز هفته در هفته‌ی قبل که حالا کامل است. ناحیه‌ی اناری روزهایی است که هنوز نیامده‌اند؛ کل کار مدل حدس زدن جایی است که خط فیروزه‌ای در lead صفر به آن می‌رسد. حالت «روزانه» نشان می‌دهد جست‌وجوها در روزهای آخر چقدر تند می‌شوند.",
    select: (d) => d.features,
  },
  "fe-curves": {
    title: "منحنی تکمیل F(h)، قبل و بعد از shrinkage",
    caption:
      "سه شهر با حجم بسیار متفاوت. نقطه‌چین اناری منحنی خامِ شهر (فقط از داده‌ی خودش)، لاجوردی منحنی استانش، خط‌چین خاکستری منحنی کشور و خط پررنگ فیروزه‌ای منحنی نهایی بعد از shrinkage است. هر چه داده‌ی شهر کمتر باشد، خط نهایی به استان نزدیک‌تر می‌شود.",
    select: (d) => d.features,
  },
  "fe-shrinkage": {
    title: "وزن داده‌ی هر شهر: w = n / (n + κ)",
    caption:
      "هر نقطه یک شهر است: محور افقی تعداد جست‌وجوهایش در ۵۶ تاریخ ورود اخیر (لگاریتمی) و محور عمودی وزنی که منحنی خودش می‌گیرد؛ باقی وزن (۱ − w) به منحنی استان می‌رسد. در n = κ وزن دقیقاً نصف است. سه شهر مثالِ شکل قبل برچسب دارند.",
    select: (d) => d.features,
  },
  "fe-weekday": {
    title: "تعدیل روز هفته: پنجشنبه‌ها دیرتر جست‌وجو می‌شوند",
    caption:
      "منحنی ملیِ هر روز هفته‌ی ورود تقسیم بر منحنی ملیِ همه‌ی روزها. زیر ۱ یعنی در آن افق سهم کمتری از تقاضای نهایی دیده شده، پس بخش بزرگ‌تری هنوز در راه است. پنجشنبه (شب جمعه) کمترین ضریب را دارد: سفرهای آخر هفته دیرتر تصمیم گرفته می‌شوند.",
    select: (d) => d.features,
  },
  "fe-same-weekday": {
    title: "pickup جمعی: R واقعی در چهار هفته‌ی اخیر",
    caption:
      "چهار تاریخ ورود با همان روز هفته که تا origin کامل شده‌اند. فیروزه‌ای: آنچه تا h روز قبل از ورود ثبت شده بود؛ اناری: آنچه بعد از آن آمد (R). ستون آخر تاریخ مثال است: O واقعی‌اش به‌علاوه‌ی میانگین R آن چهار هفته، که همان ایده‌ی add_rem است.",
    select: (d) => d.features,
  },
  "fe-calendar": {
    title: "ویژگی‌های تقویمی سی شب آذر ۱۴۰۴",
    caption: "هر ستون یک شب آذر (روز ماه) و هر سطر یک ویژگی است؛ خانه‌ی اناری یعنی ۱. ستونِ قاب‌دار شب مثال است. سطر اول حرف اول روز هفته است.",
    select: (d) => d.features,
  },
  "fe-ex-observed": example("observed"),
  "fe-ex-curve": example("curve"),
  "fe-ex-additive": example("additive"),
  "fe-ex-level": example("level"),
  "fe-ex-season": example("season"),
  "fe-ex-market": example("market"),
  "fe-ex-calendar": example("calendar"),
  "fe-ex-static": example("static"),
  "fe-estimates": {
    title: "هر گروه ویژگی یک حدس ساده می‌سازد؛ مدل آن‌ها را وزن می‌کند",
    caption:
      "برای سطر مثال: اولین میله فقط چیزی است که از قبل ثبت شده، چهار میله‌ی لاجوردی برآوردهایی که خودِ ویژگی‌ها پیشنهاد می‌کنند و میله‌ی آخر پیش‌بینی نهایی LightGBM در results.csv. در pickup جمعی، R میانگین چهار هفته‌ی هم‌روز است. هیچ‌کدام از حدس‌های ساده به‌تنهایی قابل اعتماد نیست؛ مدل یاد گرفته در هر موقعیت به کدام بیشتر تکیه کند.",
    select: (d) => d.features,
  },
  "fe-all": {
    title: "همه‌ی ویژگی‌های مدل در یک جدول",
    caption: "به همان ترتیبی که به LightGBM داده می‌شوند، با مقدارشان در سطر مثال. ستون «اسمش از» عبارت انگلیسی‌ای است که اسم ویژگی از آن کوتاه شده.",
    select: (d) => d.features,
  },
};

export const isFigureId = (id: string): id is FigureId => id in FIGURES;
