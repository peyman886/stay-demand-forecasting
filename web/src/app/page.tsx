import Link from "next/link";
import { AzarNights, ObservedSplit, ProvinceBars, TriangulationChart } from "@/components/charts/forecast";
import { Panel } from "@/components/charts/Panel";
import { loadModel, loadOverview } from "@/lib/data";
import { compact, fa, faNum, faPct, signedPct } from "@/lib/format";

export default async function Home() {
  const [o, m] = await Promise.all([loadOverview(), loadModel()]);
  const k = o.kpis;
  const steps = [
    {
      title: "آنچه ثبت شده (O)",
      body: <>{faPct(k.observed_share, 0)} تقاضای آذر تا ۳۰ آبان لاگ شده است. این بخش قطعی است و دوباره پیش‌بینی نمی‌شود.</>,
      href: "/docs/problem/",
      tone: "border-t-turquoise",
    },
    {
      title: "آنچه هنوز نیامده (R)",
      body: <>مدل فقط R را پیش‌بینی می‌کند: دو LightGBM سراسری روی حدود {faNum(2.5, 1)} میلیون عکس as-of از گذشته.</>,
      href: "/docs/features/",
      tone: "border-t-pomegranate",
    },
    {
      title: "سنجش صادقانه",
      body: <>{fa(12)} ماه backtest که همین موقعیت را تکرار می‌کند؛ WAPE {faPct(k.wape_holdout)} روی ماه‌های کنار گذاشته‌شده.</>,
      href: "/model/",
      tone: "border-t-lapis",
    },
    {
      title: "بازه و خروجی",
      body: <>بازه‌ی P10–P90 با پوشش حدود ۸۰٪، و خروجی در سطح شهر: {fa("9,630").replace(",", "٬")} سطر در results.csv.</>,
      href: "/docs/results/",
      tone: "border-t-saffron",
    },
  ];

  return (
    <div className="flex flex-col gap-12">
      <header className="max-w-4xl">
        <p className="text-sm text-muted">
          پیش‌بینی با داده‌ی تا {fa(30)} آبان {fa(1404)} برای {fa(k.n_cities)} شهر و {fa(k.n_days)} شب
        </p>
        <h1 className="mt-3 font-serif text-[2.6rem] font-bold leading-[1.25] text-ink sm:text-[3.4rem]">
          آذر {fa(1404)} حدود <span className="text-saffron-bright">{faNum(k.forecast_total / 1e6, 1)} میلیون</span> جست‌وجو
          می‌گیرد؛ {faPct(Math.abs(k.yoy), 0)} {k.yoy >= 0 ? "بیشتر" : "کمتر"} از آذر پارسال
        </h1>
        <p className="mt-4 max-w-3xl text-lg leading-9 text-ink-2">
          تا شب {fa(30)} آبان فقط <span className="text-turquoise-text">{faPct(k.observed_share, 0)}</span> این تقاضا ثبت شده
          بود. بقیه را دو مدل <span className="ltr">LightGBM</span> سراسری (با زیان <span className="ltr">L1</span> و <span className="ltr">Tweedie</span>) از روی منحنی ورود جست‌وجوها پیش‌بینی می‌کنند؛ خطای
          آن در backtest روی ماه‌های کنار گذاشته‌شده <span className="text-ink">{faPct(k.wape_holdout)}</span>{" "}
          <span className="ltr">WAPE</span> است، {faPct(k.improvement_vs_best_baseline, 0)} کمتر از بهترین روش کلاسیک.
        </p>
      </header>

      <ol aria-label="روش در چهار قدم" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {steps.map((s, i) => (
          <li key={s.title}>
            <Link
              href={s.href}
              className={`group flex h-full flex-col gap-2 rounded-2xl border border-hairline border-t-4 ${s.tone} bg-panel/70 p-4 transition-colors hover:bg-panel`}
            >
              <span className="text-sm text-muted">قدم {fa(i + 1)}</span>
              <span className="font-serif text-xl font-bold text-ink">{s.title}</span>
              <span className="text-sm leading-7 text-ink-2">{s.body}</span>
              <span className="mt-auto text-xs text-muted group-hover:text-ink">توضیح کامل</span>
            </Link>
          </li>
        ))}
      </ol>

      <Panel
        title="سی شب آذر"
        note="هر ستون یک تاریخ ورود؛ پایین ستون از قبل معلوم است و بالای آن پیش‌بینی."
        more={{ href: "/docs/results/", label: "تحلیل کامل در مستندات" }}
      >
        <AzarNights daily={o.daily} />
        <p className="mt-2 text-sm leading-7 text-muted">
          اوایل ماه تقریباً کامل ثبت شده و هرچه به یلدا نزدیک می‌شویم سهم پیش‌بینی و پهنای بازه بیشتر می‌شود. دوشنبه{" "}
          {fa(3)} آذر تنها تعطیل رسمی ماه است و شنبه و یکشنبه‌ی قبلش بین‌التعطیل‌اند. جهش خط لاجوردی در {fa(13)} آذر تعطیلی
          پنجشنبه‌ی {fa(15)} آذر پارسال است که امسال در تقویم جابه‌جا شده.
        </p>
      </Panel>

      <section className="grid gap-8 xl:grid-cols-2">
        <Panel title="چقدر از هر شب معلوم است" note="سهم ثبت‌شده‌ها از پیش‌بینی کل برای چند روز آذر؛ خطا همین‌جا با افق بزرگ می‌شود.">
          <ObservedSplit daily={o.daily} />
        </Panel>
        <Panel
          title="عدد ما در برابر روش‌های کلاسیک"
          note="کل آذر ۱۴۰۴ از هر روش در همان cutoff، با WAPE همان روش روی ماه‌های hold-out."
          more={{ href: "/model/#output", label: "چرا محتاط‌ترین عدد؟" }}
        >
          <TriangulationChart rows={m.triangulation} />
        </Panel>
      </section>

      <section className="grid gap-8 xl:grid-cols-[1.1fr_1fr]">
        <Panel title="کدام استان‌ها" note="مجموع پیش‌بینی آذر ۱۴۰۴ در برابر مقدار واقعی آذر ۱۴۰۳.">
          <ProvinceBars provinces={o.provinces} />
        </Panel>
        <Panel
          title="پرتقاضاترین شهرها"
          note={
            <>
              نام‌ها تقریبی‌اند (نزدیک‌ترین شهر به مختصات).{" "}
              <Link className="underline decoration-hairline underline-offset-4 hover:text-ink" href="/map/">
                همه را روی نقشه ببینید
              </Link>
            </>
          }
        >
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
                  <td className={`num py-2 text-left ${c.yoy == null ? "text-muted" : c.yoy >= 0 ? "text-turquoise-text" : "text-pomegranate-text"}`}>
                    {signedPct(c.yoy)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </section>
    </div>
  );
}
