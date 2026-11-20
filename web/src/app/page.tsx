import Link from "next/link";
import { AzarNights } from "@/components/AzarNights";
import { ProvinceBars } from "@/components/ProvinceBars";
import { loadOverview } from "@/lib/data";
import { compact, fa, pct, signedPct } from "@/lib/format";

export default async function Home() {
  const o = await loadOverview();
  const k = o.kpis;
  const millions = (k.forecast_total / 1e6).toFixed(1);
  return (
    <div className="flex flex-col gap-12">
      <header className="max-w-4xl">
        <p className="text-sm text-muted">
          پیش‌بینی با داده‌ی تا {fa(30)} آبان {fa(1404)} برای {fa(k.n_cities)} شهر و {fa(k.n_days)} شب
        </p>
        <h1 className="mt-3 font-serif text-[2.6rem] font-bold leading-[1.25] text-ink sm:text-[3.4rem]">
          آذر {fa(1404)} حدود <span className="num text-saffron-bright">{millions}M</span> جست‌وجو می‌گیرد؛{" "}
          <span className="num">{signedPct(k.yoy)}</span> نسبت به آذر پارسال
        </h1>
        <p className="mt-4 max-w-3xl text-lg leading-9 text-ink-2">
          تا شب {fa(30)} آبان فقط <span className="num text-turquoise">{pct(k.observed_share, 0)}</span> این تقاضا ثبت شده
          بود. بقیه را دو مدل <span className="ltr">LightGBM</span> سراسری (با زیان <span className="ltr">L1</span> و <span className="ltr">Tweedie</span>) از روی منحنی ورود جست‌وجوها پیش‌بینی می‌کنند؛ خطای
          آن در backtest روی ماه‌های کنار گذاشته‌شده <span className="num text-ink">{pct(k.wape_holdout)}</span>{" "}
          <span className="ltr">WAPE</span> است، <span className="num">{pct(k.improvement_vs_best_baseline, 0)}</span> کمتر از
          بهترین روش کلاسیک.
        </p>
      </header>

      <section aria-labelledby="nights" className="rounded-3xl border border-hairline bg-panel/70 p-4 sm:p-6">
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="nights" className="font-serif text-2xl font-bold text-ink">
            سی شب آذر
          </h2>
          <p className="text-sm text-muted">هر ستون یک تاریخ ورود؛ پایین ستون از قبل معلوم است و بالای آن پیش‌بینی</p>
        </div>
        <AzarNights daily={o.daily} />
        <p className="mt-2 text-sm leading-7 text-muted">
          اوایل ماه تقریباً کامل ثبت شده و هرچه به یلدا نزدیک می‌شویم سهم پیش‌بینی و پهنای بازه بیشتر می‌شود. دوشنبه{" "}
          {fa(3)} آذر تنها تعطیل رسمی ماه است و شنبه و یکشنبه‌ی قبلش بین‌التعطیل‌اند. جهش خط لاجوردی در {fa(13)} آذر تعطیلی
          پنجشنبه‌ی ۱۵ آذر پارسال است که امسال در تقویم جابه‌جا شده.
        </p>
      </section>

      <section className="grid gap-10 xl:grid-cols-[1.1fr_1fr]">
        <div>
          <h2 className="font-serif text-2xl font-bold text-ink">کدام استان‌ها</h2>
          <p className="mb-4 mt-1 text-sm text-muted">مجموع پیش‌بینی آذر ۱۴۰۴ در برابر مقدار واقعی آذر ۱۴۰۳</p>
          <ProvinceBars provinces={o.provinces} />
        </div>
        <div>
          <h2 className="font-serif text-2xl font-bold text-ink">پرتقاضاترین شهرها</h2>
          <p className="mb-4 mt-1 text-sm text-muted">
            نام‌ها تقریبی‌اند (نزدیک‌ترین شهر به مختصات). <Link className="underline decoration-hairline underline-offset-4 hover:text-ink" href="/map/">همه را روی نقشه ببینید</Link>
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-hairline text-muted">
                <th className="py-2 text-start font-medium">شهر</th>
                <th className="py-2 text-start font-medium">استان</th>
                <th className="py-2 text-left font-medium">پیش‌بینی</th>
                <th className="py-2 text-left font-medium">تغییر سالانه</th>
              </tr>
            </thead>
            <tbody>
              {o.top_cities.map((c) => (
                <tr key={c.city_code} className="border-b border-hairline/60">
                  <td className="py-2 text-ink">
                    <Link href={`/cities/?c=${c.city_code}`} className="hover:text-saffron-bright">
                      {c.name_fa}
                    </Link>
                  </td>
                  <td className="py-2 text-ink-2">{c.province_fa}</td>
                  <td className="num py-2 text-left text-ink">{compact(c.forecast)}</td>
                  <td
                    className={`num py-2 text-left ${
                      c.yoy == null ? "text-muted" : c.yoy >= 0 ? "text-turquoise" : "text-pomegranate"
                    }`}
                  >
                    {signedPct(c.yoy)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
