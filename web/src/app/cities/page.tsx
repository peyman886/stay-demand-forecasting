import { CityExplorer } from "@/components/CityExplorer";
import { loadCities } from "@/lib/data";

export const metadata = { title: "کاوش شهرها" };

export default async function CitiesPage() {
  const data = await loadCities();
  return (
    <div className="flex flex-col gap-8">
      <header className="max-w-3xl">
        <h1 className="font-serif text-4xl font-bold text-ink">هر شهر، جداگانه</h1>
        <p className="mt-3 leading-8 text-ink-2">
          یک شهر را انتخاب کنید تا تاریخچه‌ی تقاضا، آنچه برای آذر ثبت شده و پیش‌بینی روزبه‌روز را کنار هم ببینید.
        </p>
      </header>
      <CityExplorer data={data} />
    </div>
  );
}
