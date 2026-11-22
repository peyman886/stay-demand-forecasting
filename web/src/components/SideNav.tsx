"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { CommandPalette, type Destination } from "@/components/CommandPalette";
import { ThemeToggle } from "@/components/ThemeToggle";

type Item = { href: string; label: string; hint: string };

/** One-line hint under each chapter in the menu (chapters come from docs/guide, in file order). */
const CHAPTER_HINTS: Record<string, string> = {
  problem: "O + R، افق و WAPE",
  data: "الگوها، شوک‌ها، کیفیت داده",
  architecture: "کد، مکعب و AsOfView",
  features: "snapshot و ویژگی‌ها",
  models: "LightGBM، آزمایش‌ها، بازه",
  validation: "backtest و نشت داده",
  results: "خطا و عدد آذر ۱۴۰۴",
  run: "دستورها و خروجی‌ها",
  "interview-qa": "پرسش‌های محتمل جلسه",
  dashboard: "این سایت و گزارش PDF",
  glossary: "معنی اصطلاح‌ها",
};

/** Chapters about the method and its results; the rest (run, Q&A, …) go under "اجرا و ارائه". */
const METHOD = ["problem", "data", "architecture", "features", "models", "validation", "results"];

const SUMMARY: Item[] = [
  { href: "/", label: "آذر در یک نگاه", hint: "پیش‌بینی ۳۰ شب" },
  { href: "/map/", label: "نقشه‌ی تقاضا", hint: "۳۲۱ شهر روی نقشه" },
  { href: "/cities/", label: "کاوش شهرها", hint: "منحنی هر شهر" },
];

function isActive(path: string, href: string) {
  return href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, ""));
}

export function SideNav({ docs }: { docs: { slug: string; title: string }[] }) {
  const path = usePathname() ?? "/";
  const chapter = (d: { slug: string; title: string }): Item => ({ href: `/${d.slug}/`, label: d.title, hint: CHAPTER_HINTS[d.slug] ?? "" });
  const groups: { title: string; items: Item[] }[] = [
    { title: "خلاصه", items: SUMMARY },
    { title: "روش و نتایج", items: docs.filter((d) => METHOD.includes(d.slug)).map(chapter) },
    { title: "اجرا و ارائه", items: docs.filter((d) => !METHOD.includes(d.slug)).map(chapter) },
  ];
  const destinations: Destination[] = groups.flatMap((g) =>
    g.items.map((i) => ({ href: i.href, title: i.label, hint: i.hint, kind: g.title === "خلاصه" ? ("صفحه" as const) : ("فصل" as const) })),
  );

  return (
    <aside className="border-hairline lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:border-l">
      <div className="flex h-full flex-col gap-5 px-4 py-5 sm:px-8 lg:px-6 lg:py-8">
        <div className="flex items-start justify-between gap-3">
          <Link href="/" className="group block">
            <div className="font-serif text-[1.65rem] font-bold leading-tight text-ink">تقاضای اقامت</div>
            <div className="mt-1 text-sm text-muted">پیش‌بینی آذر ۱۴۰۴</div>
          </Link>
          <ThemeToggle className="lg:hidden" />
        </div>
        <div className="hidden lg:block">
          <CommandPalette destinations={destinations} />
        </div>
        <nav aria-label="بخش‌ها" className="-mx-1 flex min-h-0 gap-1 overflow-x-auto lg:flex-col lg:gap-4 lg:overflow-y-auto lg:overflow-x-visible">
          {groups.map((g) => (
            <div key={g.title} className="flex shrink-0 gap-1 lg:flex-col lg:gap-0.5">
              <div className="hidden px-3 pb-1 text-xs text-muted lg:block">{g.title}</div>
              {g.items.map((item) => {
                const active = isActive(path, item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={`shrink-0 rounded-xl px-3 py-2 transition-colors ${active ? "bg-panel-2 text-ink" : "text-ink-2 hover:bg-panel hover:text-ink"}`}
                  >
                    <div className="flex items-center gap-2 text-[0.92rem] font-medium">
                      <span aria-hidden className={`h-1.5 w-1.5 shrink-0 rounded-full ${active ? "bg-saffron-bright" : "bg-transparent"}`} />
                      {item.label}
                    </div>
                    <div className="hidden pr-3.5 text-xs text-muted lg:block">{item.hint}</div>
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
        <div className="mt-auto hidden flex-col gap-3 lg:flex">
          <ThemeToggle />
          <p className="text-xs leading-6 text-muted">
            داده تا <span className="num">۳۰ آبان ۱۴۰۴</span> · تسک دیتاساینس جاباما
          </p>
        </div>
      </div>
    </aside>
  );
}
