import { EdaCharts } from "@/components/EdaCharts";
import { loadEda } from "@/lib/data";
import { faNum, faPct } from "@/lib/format";

export const metadata = { title: "داده و EDA" };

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
      <EdaCharts eda={eda} />
    </div>
  );
}
