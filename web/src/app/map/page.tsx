import { DemandMapClient } from "@/components/DemandMapClient";
import { loadCities, loadOverview } from "@/lib/data";
import { compact, fa, faPct, signedPct } from "@/lib/format";

export const metadata = { title: "نقشه‌ی تقاضا" };

export default async function MapPage() {
  const [{ cities }, o] = await Promise.all([loadCities(), loadOverview()]);
  // the map only needs the summary fields; drop the per-day arrays from the payload
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const slim = cities.map(({ daily, history, ...c }) => c);
  const LARGE = 100_000;
  const growing = cities
    .filter((c) => c.yoy != null && c.forecast >= LARGE)
    .sort((a, b) => (b.yoy ?? 0) - (a.yoy ?? 0))
    .slice(0, 3);
  return (
    <div className="flex flex-col gap-6">
      <header className="max-w-3xl">
        <h1 className="font-serif text-4xl font-bold text-ink">تقاضای آذر روی نقشه</h1>
        <p className="mt-3 leading-8 text-ink-2">
          هر ستون یکی از {fa(cities.length)} شهر است. شمال (مازندران و گیلان) بیشترین حجم را دارد و جزیره‌های جنوب در
          آذر فصل اوجشان را شروع می‌کنند. رنگ نشان می‌دهد پیش‌بینی امسال نسبت به آذر پارسال چقدر تغییر کرده است.
        </p>
        <p className="mt-2 leading-8 text-ink-2">
          با رنگ «سهم ثبت‌شده» الگوی برنامه‌ریزی دیده می‌شود: سفر به جزیره‌ها و مشهد زودتر جست‌وجو می‌شود (هرمزگان{" "}
          {fa(44)}٪ و خراسان رضوی {fa(41)}٪ از آذرشان تا ۳۰ آبان ثبت شده) و سفرهای کوتاه شمال و البرز دقیقه‌ی نودی‌ترند
          (مازندران {fa(27)}٪، البرز {fa(21)}٪). برای همین مدل منحنی تکمیل هر شهر را جدا تخمین می‌زند.
        </p>
      </header>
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
