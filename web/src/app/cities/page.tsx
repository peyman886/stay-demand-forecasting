import { CityExplorer } from "@/components/CityExplorer";
import { PageHeader } from "@/components/PageHeader";
import { loadCities } from "@/lib/data";

export const metadata = { title: "کاوش شهرها" };

export default async function CitiesPage() {
  const data = await loadCities();
  return (
    <div className="flex flex-col gap-8">
      <PageHeader href="/cities/" title="هر شهر، جداگانه">
        <p>
          یک شهر را انتخاب کنید تا تاریخچه‌ی تقاضا، آنچه برای آذر ثبت شده و پیش‌بینی روزبه‌روز را کنار هم ببینید.
        </p>
      </PageHeader>
      <CityExplorer data={data} />
    </div>
  );
}
