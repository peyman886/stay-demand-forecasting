"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { CommandPalette, type Destination } from "@/components/CommandPalette";
import { ThemeToggle } from "@/components/ThemeToggle";
import { fa } from "@/lib/format";
import { HOME, SECTIONS } from "@/lib/sitemap";

function isActive(path: string, href: string) {
  return href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, ""));
}

const DESTINATIONS: Destination[] = [HOME, ...SECTIONS.flatMap((s) => s.pages)].map((p) => ({
  href: p.href,
  title: p.title,
  hint: p.summary,
  kind: p.slug ? "فصل" : "صفحه",
}));

/** The site's menu: four sections in reading order. A sidebar on wide screens, a collapsible list on phones. */
export function SideNav() {
  const path = usePathname() ?? "/";
  const [open, setOpen] = useState(false);

  const links = (
    <nav aria-label="بخش‌های سایت" className="flex flex-col gap-5">
      <Link
        href="/"
        onClick={() => setOpen(false)}
        aria-current={path === "/" ? "page" : undefined}
        className={`rounded-xl px-3 py-2 text-[0.95rem] font-medium transition-colors ${path === "/" ? "bg-panel-2 text-ink" : "text-ink-2 hover:bg-panel hover:text-ink"}`}
      >
        خانه
      </Link>
      {SECTIONS.map((s) => (
        <div key={s.id} className="flex flex-col gap-0.5">
          <div className="px-3 pb-1 text-xs font-medium text-muted">{s.title}</div>
          {s.pages.map((p, i) => {
            const active = isActive(path, p.href);
            return (
              <Link
                key={p.href}
                href={p.href}
                title={p.summary}
                onClick={() => setOpen(false)}
                aria-current={active ? "page" : undefined}
                className={`flex items-baseline gap-2.5 rounded-xl px-3 py-[0.45rem] text-[0.95rem] transition-colors ${active ? "bg-panel-2 font-medium text-ink" : "text-ink-2 hover:bg-panel hover:text-ink"}`}
              >
                {s.numbered ? (
                  <span className={`num w-4 shrink-0 text-center text-xs ${active ? "text-saffron-bright" : "text-muted"}`}>{fa(i + 1)}</span>
                ) : (
                  <span aria-hidden className={`h-1.5 w-1.5 shrink-0 translate-y-[-1px] self-center rounded-full ${active ? "bg-saffron-bright" : "bg-hairline"}`} />
                )}
                {p.title}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );

  return (
    <aside className="border-hairline lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:border-l">
      {/* phones and tablets: a bar with the menu button; the list opens under it */}
      <div className="sticky top-0 z-30 border-b border-hairline bg-night/90 backdrop-blur lg:hidden">
        <div className="flex items-center justify-between gap-3 px-4 py-3 sm:px-8">
          <Link href="/" className="font-serif text-xl font-bold text-ink">
            تقاضای اقامت
          </Link>
          <div className="flex items-center gap-2">
            <ThemeToggle compact />
            <button
              type="button"
              aria-expanded={open}
              aria-controls="mobile-menu"
              onClick={() => setOpen((v) => !v)}
              className="rounded-xl border border-hairline bg-panel px-3 py-1.5 text-sm text-ink"
            >
              {open ? "بستن" : "فهرست"}
            </button>
          </div>
        </div>
        {open ? (
          <div id="mobile-menu" className="max-h-[75vh] overflow-y-auto border-t border-hairline px-3 py-4 sm:px-7">
            {links}
          </div>
        ) : null}
      </div>

      {/* wide screens: the full sidebar */}
      <div className="hidden h-full flex-col gap-5 px-5 py-8 lg:flex">
        <Link href="/" className="block px-1">
          <div className="font-serif text-[1.65rem] font-bold leading-tight text-ink">تقاضای اقامت</div>
          <div className="mt-1 text-sm text-muted">پیش‌بینی آذر ۱۴۰۴</div>
        </Link>
        <CommandPalette destinations={DESTINATIONS} />
        <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">{links}</div>
        <div className="flex flex-col gap-3">
          <ThemeToggle />
          <p className="px-1 text-xs leading-6 text-muted">داده تا ۳۰ آبان ۱۴۰۴؛ تسک دیتاساینس جاباما</p>
        </div>
      </div>
    </aside>
  );
}
