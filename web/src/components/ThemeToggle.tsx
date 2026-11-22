"use client";

import { useEffect, useLayoutEffect } from "react";
import { applyMode, readMode, resolveMode, type ThemeMode, useThemeMode } from "@/lib/theme";

const OPTIONS: { mode: ThemeMode; label: string; icon: React.ReactNode }[] = [
  {
    mode: "light",
    label: "روشن",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    mode: "dark",
    label: "تیره",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8">
        <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    mode: "system",
    label: "خودکار",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8">
        <rect x="3" y="4" width="18" height="12" rx="2" />
        <path d="M8 20h8M12 16v4" strokeLinecap="round" />
      </svg>
    ),
  },
];

/** Light / dark / follow-the-system switch. The choice is stored in localStorage. */
/** `compact`: icons only (the phone menu bar). */
export function ThemeToggle({ className = "", compact = false }: { className?: string; compact?: boolean }) {
  const mode = useThemeMode();

  // React's dev-mode remount resets <html> attributes; re-apply the stored theme (no-op in production).
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = resolveMode(readMode());
  }, []);

  // While on "system", follow the operating system when it switches.
  useEffect(() => {
    if (mode !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: light)");
    const follow = () => applyMode("system");
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, [mode]);

  const choose = (next: ThemeMode) => {
    const root = document.documentElement;
    root.classList.add("theme-fade");
    applyMode(next);
    window.setTimeout(() => root.classList.remove("theme-fade"), 320);
  };

  return (
    <div role="radiogroup" aria-label="رنگ صفحه" className={`flex gap-0.5 rounded-xl border border-hairline bg-panel/70 p-0.5 ${className}`}>
      {OPTIONS.map((o) => {
        const active = mode === o.mode;
        return (
          <button
            key={o.mode}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={o.label}
            title={o.label}
            onClick={() => choose(o.mode)}
            className={`flex flex-1 items-center justify-center gap-1.5 rounded-[10px] px-2 py-1.5 text-xs transition-colors ${
              active ? "bg-panel-2 text-ink shadow-sm" : "text-muted hover:text-ink"
            }`}
          >
            {o.icon}
            {compact ? null : <span>{o.label}</span>}
          </button>
        );
      })}
    </div>
  );
}
