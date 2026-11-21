"use client";

import { THEME_SCRIPT } from "@/lib/themeScript";

/**
 * Inline <head> script that sets data-theme before the first paint (no flash). Rendered as
 * text/javascript on the server and text/plain on the client, so React does not warn about a
 * script it would never execute (pattern from Next's "preventing flash before hydration" guide).
 */
export function ThemeScript() {
  return (
    <script
      type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
      suppressHydrationWarning
      dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }}
    />
  );
}
