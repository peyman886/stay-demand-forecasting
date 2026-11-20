import Link from "next/link";
import { ModelCharts } from "@/components/ModelCharts";
import { loadModel, loadOverview } from "@/lib/data";
import { pct } from "@/lib/format";

export const metadata = { title: "مدل و ارزیابی" };

const LEAKAGE = [
  ["جست‌وجوی بعد از origin در ویژگی‌ها", "همه‌ی ویژگی‌ها فقط از AsOfView خوانده می‌شوند؛ هر خواندن آینده LeakageError می‌دهد و تست invariance آن را ثابت می‌کند."],
  ["برچسب آینده یا ناقص در آموزش", "هر fold فقط سطرهای checkin ≤ origin را می‌بیند؛ برچسب‌ها جدا در LabelBuilder ساخته می‌شوند."],
  ["آماره‌های fit‌شده روی کل داده", "منحنی تکمیل، سطح، رشد و shrinkage برای هر origin از نو حساب می‌شوند."],
  ["split تصادفی", "فقط rolling-origin زمانی، یک fold برای هر ماه جلالی."],
  ["tuning روی تست", "تصمیم‌ها روی ۹ fold؛ آذر ۱۴۰۳، مهر و آبان ۱۴۰۴ فقط برای گزارش."],
  ["رویدادهای آینده", "فقط تقویم رسمی از پیش معلوم؛ تعطیلی‌های آلودگی آذر ۱۴۰۴ استفاده نشد."],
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
          <span className="num text-ink">{pct(o.kpis.wape_holdout)}</span> <span className="ltr">WAPE</span> دارد و روی آذر ۱۴۰۳
          به‌تنهایی <span className="num text-ink">{pct(o.kpis.wape_azar_1403)}</span>.{" "}
          <Link href="/docs/validation/" className="underline decoration-hairline underline-offset-4 hover:text-ink">
            جزئیات طراحی ارزیابی
          </Link>
        </p>
      </header>
      <ModelCharts m={m} />
      <section className="rounded-3xl border border-hairline bg-panel/60 p-4 sm:p-6">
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
