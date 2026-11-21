import {
  CompletionCurves,
  CompletionHeatmap,
  ConcentrationChart,
  LeadChart,
  LogActivity,
  MonthlyChart,
  PaceChart,
  SearchTriangle,
  ValidationList,
  WeekdayProvince,
} from "@/components/charts/eda";
import { PaceByDay } from "@/components/charts/forecast";
import { Panel } from "@/components/charts/Panel";
import { SectionNav } from "@/components/SectionNav";
import { loadEda, triangleGrid } from "@/lib/data";
import { faNum, faPct } from "@/lib/format";

export const metadata = { title: "داده و EDA" };

const SECTIONS = [
  { id: "quality", label: "کیفیت داده" },
  { id: "timing", label: "زمان جست‌وجو" },
  { id: "triangle", label: "مثلث و as-of" },
  { id: "pace", label: "رشد و pace" },
  { id: "season", label: "فصل و هفته" },
  { id: "where", label: "تمرکز" },
  { id: "shocks", label: "شوک‌ها" },
];

export default async function DataPage() {
  const eda = await loadEda();
  const c = eda.concentration_summary;
  return (
    <div className="flex flex-col gap-8">
      <header className="max-w-3xl">
        <h1 className="font-serif text-4xl font-bold text-ink">داده چه می‌گوید</h1>
        <p className="mt-3 leading-8 text-ink-2">
          حدود {faNum(3.3, 1)} میلیون ردیف لاگ جست‌وجو از شهریور ۱۴۰۲ تا ۳۰ آبان ۱۴۰۴. ده شهر اول {faPct(c["10"], 0)} و
          پنجاه شهر اول {faPct(c["50"], 0)} کل جست‌وجوها را دارند. هیچ جست‌وجویی بعد از روز ورود ثبت نشده، پس هر تاریخ ورود تا ۳۰ آبان کامل است.
        </p>
      </header>
      <SectionNav sections={SECTIONS} />

      <Panel id="quality" title="کیفیت داده: فرض‌هایی که کد به آن‌ها تکیه دارد" note="DataValidator قبل از هر کاری این ۱۵ فرض را چک می‌کند و اگر یکی رد شود اجرا متوقف می‌شود." more={{ href: "/docs/data/", label: "فصل داده در مستندات" }}>
        <ValidationList rows={eda.validation} />
      </Panel>

      <div id="timing" className="grid scroll-mt-24 gap-8 xl:grid-cols-2">
        <Panel title="بیشتر جست‌وجوها دیر می‌رسند" note="سهم جست‌وجوها بر حسب فاصله تا روز ورود (۳۶۵ روز اخیر). بیش از نیمی در هفته‌ی آخر می‌آیند؛ پس برای اواخر آذر بیشتر تقاضا هنوز ثبت نشده است.">
          <LeadChart lead={eda.lead_profile} />
        </Panel>
        <Panel title="منحنی تکمیل چند ماه" note="چه سهمی از تقاضای نهایی h روز قبل دیده شده بود. دو آذر تقریباً روی هم‌اند؛ نوروز زودتر و ماه‌های بعد از جنگ دیرتر برنامه‌ریزی می‌شوند.">
          <CompletionCurves completion={eda.completion} />
        </Panel>
      </div>
      <Panel title="منحنی تکمیل همه‌ی ماه‌ها" note="الگو از ماهی به ماه دیگر پایدار است — دلیل قوت روش‌های pickup — به‌جز نوروز (برنامه‌ریزی زودتر) و ماه‌های بعد از جنگ خرداد ۱۴۰۴ (افق کوتاه‌تر).">
        <CompletionHeatmap completion={eda.completion} />
      </Panel>

      <Panel
        id="triangle"
        title="مثلث جست‌وجو و قاعده‌ی as-of"
        note="هر خانه جست‌وجوهای ملی برای یک تاریخ ورود (افقی، ۱۲۰ روز اخیر) در یک lead (عمودی). origin را جابه‌جا کنید: خانه‌هایی که بعد از آن ثبت شده‌اند کم‌رنگ می‌شوند؛ مدل در آن origin دقیقاً همین را نمی‌بیند. نوارهای روشن عمودی پنجشنبه‌ها و شب‌های قبل از تعطیلی‌اند."
        more={{ href: "/docs/architecture/", label: "AsOfView در کد" }}
      >
        <SearchTriangle grid={triangleGrid(eda.triangle)} />
      </Panel>

      <div id="pace" className="grid scroll-mt-24 gap-8 xl:grid-cols-2">
        <Panel title="امسال جلوتر از پارسال" note="آنچه از کل تقاضای آذر تا هر روز قبل از شروع ماه ثبت شده بود. در ۳۰ آبان، آذر ۱۴۰۴ حدود ۲۸٪ از آذر ۱۴۰۳ جلوتر است؛ این «pace» یکی از ویژگی‌های مدل است.">
          <PaceChart pace={eda.pace} />
        </Panel>
        <Panel title="pace هر روز آذر" note="همان مقایسه برای تک‌تک روزها در افق یکسان: جلوافتادگی بیشتر مال چهار روز اول (آخر هفته‌ی بلند) است و نیمه‌ی دوم ماه تقریباً هم‌پای پارسال.">
          <PaceByDay rows={eda.pace_by_h} />
        </Panel>
      </div>

      <div id="season" className="grid scroll-mt-24 gap-8 xl:grid-cols-2">
        <Panel title="فصل‌ها" note="میانگین جست‌وجو برای هر روز ورود در هر ماه جلالی. اوج نوروز و آخر تابستان؛ آذر (اناری) از ماه‌های آرام است.">
          <MonthlyChart monthly={eda.monthly} />
        </Panel>
        <Panel title="روز هفته در هر استان" note="تقاضای هر روز ورود نسبت به میانگین هفته. پنجشنبه همه‌جا اوج است ولی شدتش فرق می‌کند: در البرز ۲٫۱ برابر میانگین و در اصفهان و تهران حدود ۱٫۶ تا ۱٫۷؛ در هرمزگان (کیش و قشم) الگوی هفتگی تقریباً صاف است.">
          <WeekdayProvince weekday={eda.weekday} />
        </Panel>
      </div>

      <Panel id="where" title="تمرکز تقاضا" note="سهم تجمعی جست‌وجوها بر حسب رتبه‌ی شهر (۸۰ شهر اول). WAPE وزن‌دار است؛ پس دقت روی همین چند ده شهر تقریباً کل نمره است.">
        <ConcentrationChart concentration={eda.concentration} />
      </Panel>

      <Panel id="shocks" title="شوک‌ها روی محور تاریخ جست‌وجو" note="جست‌وجوی روزانه‌ی کل پلتفرم. روز ۲۳ خرداد ۱۴۰۴ (شروع جنگ) افت و ۲۵ تا ۲۷ خرداد جهش ۲ تا ۳ برابری (موج خروج از تهران) دیده می‌شود؛ افت ۱۵ شهریور شبیه قطعی لاگ است. برای زوم اسکرول کنید.">
        <LogActivity act={eda.log_activity} />
      </Panel>
    </div>
  );
}
