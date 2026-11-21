"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { CommandPalette, type Destination } from "@/components/CommandPalette";
import { ThemeToggle } from "@/components/ThemeToggle";

const ITEMS = [
  { href: "/", label: "آذر در یک نگاه", hint: "پیش‌بینی ۳۰ شب" },
  { href: "/map/", label: "نقشه‌ی تقاضا", hint: "۳۲۱ شهر روی نقشه" },
  { href: "/cities/", label: "کاوش شهرها", hint: "منحنی هر شهر" },
  { href: "/data/", label: "داده و EDA", hint: "الگوها و شوک‌ها" },
  { href: "/model/", label: "مدل و ارزیابی", hint: "backtest و نشت داده" },
  { href: "/docs/", label: "مستندات", hint: "روش، کد و پرسش‌ها" },
];

function isActive(path: string, href: string) {
  return href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, ""));
}

export function SideNav({ docs }: { docs: { slug: string; title: string }[] }) {
  const path = usePathname() ?? "/";
  const destinations: Destination[] = [
    ...ITEMS.map((i) => ({ href: i.href, title: i.label, hint: i.hint, kind: "صفحه" as const })),
    ...docs.map((d) => ({ href: `/docs/${d.slug}/`, title: d.title, hint: "فصل مستندات", kind: "مستندات" as const })),
  ];
  return (
    <aside className="border-hairline lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:border-l">
      <div className="flex h-full flex-col gap-5 px-4 py-5 sm:px-8 lg:px-6 lg:py-10">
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
        <nav aria-label="بخش‌ها" className="-mx-1 flex gap-1 overflow-x-auto lg:flex-col lg:overflow-visible">
          {ITEMS.map((item) => {
            const active = isActive(path, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`shrink-0 rounded-xl px-3 py-2.5 transition-colors ${active ? "bg-panel-2 text-ink" : "text-ink-2 hover:bg-panel hover:text-ink"}`}
              >
                <div className="flex items-center gap-2 text-[0.95rem] font-medium">
                  <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${active ? "bg-saffron-bright" : "bg-transparent"}`} />
                  {item.label}
                </div>
                <div className="hidden pr-3.5 text-xs text-muted lg:block">{item.hint}</div>
              </Link>
            );
          })}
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
