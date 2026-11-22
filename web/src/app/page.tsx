import Link from "next/link";
import { AzarNights } from "@/components/charts/forecast";
import { Panel } from "@/components/charts/Panel";
import { loadOverview } from "@/lib/data";
import { fa, faNum, faPct } from "@/lib/format";
import { SECTIONS } from "@/lib/sitemap";

export default async function Home() {
  const o = await loadOverview();
  const k = o.kpis;
  const steps = [
    {
      title: "آنچه ثبت شده (O)",
      body: <>{faPct(k.observed_share, 0)} تقاضای آذر تا ۳۰ آبان ثبت شده بود. این بخش قطعی است و دوباره پیش‌بینی نمی‌شود.</>,
      href: "/problem/",
      tone: "border-t-turquoise",
    },
    {
      title: "آنچه هنوز نیامده (R)",
      body: <>مدل فقط R را پیش‌بینی می‌کند: دو LightGBM سراسری که روی حدود {faNum(2.5, 1)} میلیون موقعیتِ مشابه در گذشته آموزش دیده‌اند.</>,
      href: "/features/",
      tone: "border-t-pomegranate",
    },
    {
      title: "سنجش صادقانه",
      body: <>{fa(12)} ماه backtest که همین موقعیت را تکرار می‌کند؛ WAPE {faPct(k.wape_holdout)} روی ماه‌هایی که در هیچ تصمیمی دیده نشدند.</>,
      href: "/validation/",
      tone: "border-t-lapis",
    },
    {
      title: "بازه و خروجی",
      body: <>برای هر شهر و هر شب یک عدد و یک بازه‌ی ۸۰ درصدی؛ {fa("9,630").replace(",", "٬")} سطر در results.csv.</>,
      href: "/forecast/",
      tone: "border-t-saffron",
    },
  ];

  return (
    <div className="flex max-w-[78rem] flex-col gap-14">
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
          بود. بقیه را دو مدل <span className="ltr">LightGBM</span> از روی سرعت ورود جست‌وجوها پیش‌بینی می‌کنند. خطای این روش
          در backtest روی ماه‌های کنار گذاشته‌شده <span className="text-ink">{faPct(k.wape_holdout)}</span>{" "}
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
            </Link>
          </li>
        ))}
      </ol>

      <Panel
        title="سی شب آذر"
        note="هر ستون یک شب ورود است: پایین ستون تا ۳۰ آبان ثبت شده و بالای آن پیش‌بینی است؛ خط عمودی بازه‌ی ۸۰ درصدی است."
        more={{ href: "/forecast/", label: "تحلیل کامل پیش‌بینی" }}
      >
        <AzarNights daily={o.daily} />
      </Panel>

      <section aria-labelledby="site-map" className="flex flex-col gap-5">
        <div>
          <h2 id="site-map" className="font-serif text-3xl font-bold text-ink">
            این سایت چه دارد
          </h2>
          <p className="mt-2 max-w-3xl leading-8 text-ink-2">
            چهار بخش، به ترتیبی که پیشنهاد می‌کنیم بخوانید: اول جواب، بعد روشی که به آن رسید، بعد کدی که آن را می‌سازد، و
            در آخر مرجع‌ها برای مرور سریع.
          </p>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          {SECTIONS.map((s) => (
            <div key={s.id} className="flex flex-col gap-3 rounded-3xl border border-hairline bg-panel/60 p-5">
              <div>
                <h3 className="font-serif text-2xl font-bold text-ink">{s.title}</h3>
                <p className="mt-1 text-sm leading-7 text-muted">{s.summary}</p>
              </div>
              <ol className="flex flex-col">
                {s.pages.map((p, i) => (
                  <li key={p.href} className="border-t border-hairline/70 first:border-t-0">
                    <Link href={p.href} className="group flex gap-3 py-2.5">
                      {s.numbered ? <span className="num w-5 shrink-0 pt-0.5 text-sm text-muted">{fa(i + 1)}</span> : null}
                      <span className="flex flex-col">
                        <span className="font-medium text-ink group-hover:text-saffron-bright">{p.title}</span>
                        <span className="text-sm leading-6 text-ink-2">{p.summary}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
