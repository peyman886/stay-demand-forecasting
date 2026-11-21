"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { IndexEntry } from "@/lib/data";
import { compact } from "@/lib/format";

export type Destination = { href: string; title: string; hint: string; kind: "صفحه" | "مستندات" };
type Item = Destination | { href: string; title: string; hint: string; kind: "شهر" };

/** Ctrl/⌘+K or "/" — jump to any city, page or docs chapter. */
export function CommandPalette({ destinations }: { destinations: Destination[] }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [cities, setCities] = useState<IndexEntry[] | null>(null);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  const show = useCallback(() => {
    setOpen(true);
    setQuery("");
    setActive(0);
    if (!cities) {
      fetch("/data/index.json")
        .then((r) => r.json())
        .then(setCities)
        .catch(() => setCities([]));
    }
  }, [cities]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest("input, textarea, [contenteditable]");
      if ((e.key === "k" && (e.ctrlKey || e.metaKey)) || (e.key === "/" && !typing)) {
        e.preventDefault();
        show();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [show]);

  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);

  const items: Item[] = useMemo(() => {
    const q = query.trim().toLowerCase();
    const pages = destinations.filter((d) => !q || d.title.toLowerCase().includes(q) || d.hint.toLowerCase().includes(q));
    const cityItems: Item[] = (cities ?? [])
      .filter((c) => !q || c.n.includes(q) || c.e.toLowerCase().includes(q) || String(c.c).startsWith(q) || c.p.includes(q))
      .slice(0, q ? 12 : 6)
      .map((c) => ({ href: `/cities/?c=${c.c}`, title: c.n, hint: `${c.p} · ${c.e} · ${compact(c.f)}`, kind: "شهر" as const }));
    return [...cityItems, ...pages].slice(0, 18);
  }, [query, cities, destinations]);

  const go = (item: Item | undefined) => {
    if (!item) return;
    setOpen(false);
    // already on the city explorer: switch city in place (a same-page navigation would not remount it)
    if (item.kind === "شهر" && window.location.pathname.startsWith("/cities")) {
      const code = Number(new URL(item.href, window.location.origin).searchParams.get("c"));
      window.history.replaceState(null, "", `?c=${code}`);
      window.dispatchEvent(new CustomEvent("select-city", { detail: code }));
      return;
    }
    router.push(item.href);
  };

  return (
    <>
      <button
        type="button"
        onClick={show}
        className="flex w-full items-center justify-between gap-2 rounded-xl border border-hairline bg-panel/70 px-3 py-2 text-sm text-muted hover:text-ink"
        aria-label="جست‌وجو در شهرها و صفحه‌ها"
      >
        <span className="flex items-center gap-2">
          <svg viewBox="0 0 24 24" aria-hidden className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8">
            <circle cx="11" cy="11" r="6.5" />
            <path d="m20 20-4.2-4.2" strokeLinecap="round" />
          </svg>
          جست‌وجو
        </span>
        <kbd className="ltr rounded border border-hairline px-1.5 text-[10px]">Ctrl K</kbd>
      </button>

      {/* portal: the sticky sidebar is its own stacking context, so an in-place overlay would sit under the page */}
      {open
        ? createPortal(
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-[12vh] backdrop-blur-sm" onClick={() => setOpen(false)}>
          <div
            role="dialog"
            aria-modal="true"
            aria-label="جست‌وجو"
            className="w-full max-w-xl overflow-hidden rounded-2xl border border-hairline bg-panel shadow-[var(--shadow)]"
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => {
              if (e.key === "Escape") setOpen(false);
              else if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive((a) => Math.min(a + 1, items.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive((a) => Math.max(a - 1, 0));
              } else if (e.key === "Enter") go(items[active]);
            }}
          >
            <input
              ref={input}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              placeholder="نام شهر (فارسی یا انگلیسی)، کد شهر، یا یک بخش…"
              className="w-full border-b border-hairline bg-transparent px-4 py-3.5 text-ink outline-none placeholder:text-muted"
              aria-label="عبارت جست‌وجو"
            />
            <ul role="listbox" className="max-h-[50vh] overflow-y-auto p-1.5">
              {items.length === 0 ? <li className="px-3 py-6 text-center text-sm text-muted">چیزی پیدا نشد؛ نام دیگری امتحان کنید.</li> : null}
              {items.map((it, i) => (
                <li key={it.kind + it.href} role="option" aria-selected={i === active}>
                  <button
                    type="button"
                    onMouseEnter={() => setActive(i)}
                    onClick={() => go(it)}
                    className={`flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2 text-start ${i === active ? "bg-panel-2" : ""}`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-ink">{it.title}</span>
                      <span className="block truncate text-xs text-muted">{it.hint}</span>
                    </span>
                    <span className="shrink-0 rounded-md border border-hairline px-1.5 py-0.5 text-[10px] text-muted">{it.kind}</span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="flex gap-4 border-t border-hairline px-4 py-2 text-[11px] text-muted">
              <span>↑↓ انتخاب</span>
              <span>Enter باز کردن</span>
              <span>Esc بستن</span>
            </div>
          </div>
        </div>,
            document.body,
          )
        : null}
    </>
  );
}
