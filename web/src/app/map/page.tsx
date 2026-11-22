import { DemandMapClient } from "@/components/DemandMapClient";
import { PageHeader } from "@/components/PageHeader";
import { loadCities, loadOverview } from "@/lib/data";
import { compact, fa, faPct, signedPct } from "@/lib/format";

export const metadata = { title: "نقشه‌ی تقاضا" };

export default async function MapPage() {
  const [{ cities }, o] = await Promise.all([loadCities(), loadOverview()]);
  // the map only needs the summary fields; drop the per-day arrays from the payload
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const slim = cities.map(({ daily, history, ...c }) => c);
  // share of each province's Azar forecast already logged by the cutoff
  const logged = (en: string) => {
    const p = o.provinces.find((x) => x.province_en === en);
    return p ? faPct(p.observed / p.forecast, 0) : "—";
  };
  const LARGE = 100_000;
  const growing = cities
    .filter((c) => c.yoy != null && c.forecast >= LARGE)
    .sort((a, b) => (b.yoy ?? 0) - (a.yoy ?? 0))
    .slice(0, 3);
  return (
    <div className="flex flex-col gap-6">
      <PageHeader href="/map/" title="تقاضای آذر روی نقشه">
        <p>
          هر ستون یکی از {fa(cities.length)} شهر است. شمال (مازندران و گیلان) بیشترین حجم را دارد و جزیره‌های جنوب در
          آذر فصل اوجشان را شروع می‌کنند. رنگ نشان می‌دهد پیش‌بینی امسال نسبت به آذر پارسال چقدر تغییر کرده است.
        </p>
        <p>
          با رنگ «سهم ثبت‌شده» الگوی برنامه‌ریزی دیده می‌شود: سفر به جزیره‌ها و مشهد زودتر جست‌وجو می‌شود (هرمزگان{" "}
          {logged("Hormozgan")} و خراسان رضوی {logged("Razavi Khorasan")} از آذرشان تا ۳۰ آبان ثبت شده) و سفرهای کوتاه شمال و
          البرز دقیقه‌ی نودی‌ترند (مازندران {logged("Mazandaran")}، البرز {logged("Alborz")}). برای همین مدل منحنی تکمیل هر شهر را جدا تخمین می‌زند.
        </p>
      </PageHeader>
      <DemandMapClient cities={slim} />
      <section className="grid gap-4 sm:grid-cols-3">
        {o.provinces.slice(0, 3).map((p) => (
          <div key={p.province_code} className="rounded-2xl border border-hairline bg-panel/60 p-4">
            <div className="text-sm text-muted">{p.province_fa}</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              <span className="num">{compact(p.forecast)}</span>
            </div>
            <div className="text-sm text-ink-2">
              سهم <span className="num">{Math.round(p.share * 100)}%</span> · تغییر سالانه{" "}
              <span className="num">{signedPct(p.yoy)}</span>
            </div>
          </div>
        ))}
      </section>
      {growing.length ? (
        <p className="text-sm text-muted">
          بیشترین رشد سالانه در میان شهرهای با بیش از {fa(100)} هزار جست‌وجوی پیش‌بینی‌شده:{" "}
          {growing.map((c) => `${c.name_fa} (${faPct(c.yoy, 0)})`).join("، ")}.
        </p>
      ) : null}
    </div>
  );
}
