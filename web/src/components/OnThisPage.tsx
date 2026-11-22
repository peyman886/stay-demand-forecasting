"use client";

import { useEffect, useState } from "react";

type Heading = { id: string; text: string };

/** The chapter's sections; the one being read is highlighted (sticky column on wide screens). */
export function OnThisPage({ headings }: { headings: Heading[] }) {
  const [current, setCurrent] = useState<string | null>(headings[0]?.id ?? null);

  useEffect(() => {
    const targets = headings.map((h) => document.getElementById(h.id)).filter((e): e is HTMLElement => e != null);
    if (!targets.length) return;
    // the last heading that has scrolled above the upper third of the window is the section being read
    const update = () => {
      const line = window.innerHeight * 0.3;
      let active = targets[0].id;
      for (const t of targets) if (t.getBoundingClientRect().top <= line) active = t.id;
      setCurrent(active);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [headings]);

  if (headings.length < 2) return null;
  return (
    <nav aria-label="در این فصل" className="sticky top-10 max-h-[calc(100vh-5rem)] overflow-y-auto">
      <div className="mb-3 text-xs font-medium text-muted">در این فصل</div>
      <ol className="flex flex-col border-r border-hairline">
        {headings.map((h) => {
          const active = h.id === current;
          return (
            <li key={h.id}>
              <a
                href={`#${h.id}`}
                aria-current={active ? "location" : undefined}
                className={`-mr-px block border-r-2 py-1.5 pr-3 text-[0.82rem] leading-6 transition-colors ${
                  active ? "border-saffron-bright text-ink" : "border-transparent text-muted hover:text-ink"
                }`}
              >
                {h.text}
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
