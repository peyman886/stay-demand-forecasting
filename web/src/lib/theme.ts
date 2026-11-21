"use client";

import { useSyncExternalStore } from "react";
import { MODE_KEY } from "@/lib/themeScript";

/**
 * Two themes, one identity. "Yalda night" (dark) and "Azar morning" (light) share the same five
 * series hues — turquoise = already observed, pomegranate = still to come, lapis = last year /
 * comparison, saffron and magenta for further series — each validated for colour-vision deficiency
 * and 3:1 contrast on its own chart surface (dataviz validator, both PASS).
 *
 * CSS reads the theme from `html[data-theme]` (set before first paint by the inline script in
 * layout.tsx); charts and the map read the same attribute through `usePalette()`.
 */
export type ThemeName = "dark" | "light";
export type ThemeMode = ThemeName | "system";

export type Palette = {
  name: ThemeName;
  page: string;
  panel: string;
  panel2: string;
  hairline: string;
  ink: string;
  ink2: string;
  muted: string;
  turquoise: string;
  pomegranate: string;
  lapis: string;
  saffron: string;
  magenta: string;
  /** annotation / emphasis colour (Yalda, holidays, cutoff line) */
  highlight: string;
  bandFill: string;
  bandStroke: string;
  hoverShade: string;
  /** sequential ramp, low → high value */
  seq: string[];
  /** diverging midpoint for lapis ↔ pomegranate scales */
  divergingMid: string;
  basemap: string;
  mapNeutral: [number, number, number];
  mapLand: [number, number, number, number];
  mapBorder: [number, number, number, number];
};

const DARK: Palette = {
  name: "dark",
  page: "#0e1330",
  panel: "#161d40",
  panel2: "#1d2550",
  hairline: "#2a3363",
  ink: "#eef0f8",
  ink2: "#b3b9d3",
  muted: "#7b84a8",
  turquoise: "#1c9a8e",
  pomegranate: "#e14a62",
  lapis: "#6a78e6",
  saffron: "#bf8016",
  magenta: "#c25fb0",
  highlight: "#f2b546",
  bandFill: "rgba(225,74,98,0.16)",
  bandStroke: "rgba(225,74,98,0.45)",
  hoverShade: "rgba(255,255,255,0.05)",
  seq: ["#1a2150", "#24357a", "#2f4aa3", "#4466cc", "#6a8ae6", "#9db4f2", "#d7e2fb"],
  divergingMid: "#3a4378",
  basemap: "https://basemaps.cartocdn.com/gl/dark-matter-nolabels-gl-style/style.json",
  mapNeutral: [150, 156, 180],
  mapLand: [30, 38, 80, 90],
  mapBorder: [242, 181, 70, 160],
};

const LIGHT: Palette = {
  name: "light",
  page: "#f4f6fb",
  panel: "#ffffff",
  panel2: "#edf0f8",
  hairline: "#dbe0ec",
  ink: "#161a36",
  ink2: "#464d72",
  muted: "#5f6688",
  turquoise: "#0f8f82",
  pomegranate: "#d63a52",
  lapis: "#5563d6",
  saffron: "#b8780f",
  magenta: "#b04a9e",
  highlight: "#9a5f00",
  bandFill: "rgba(214,58,82,0.13)",
  bandStroke: "rgba(214,58,82,0.5)",
  hoverShade: "rgba(22,26,54,0.05)",
  seq: ["#eef2fd", "#cdd8f6", "#a3b6ee", "#7590e0", "#4f6cd0", "#3550a8", "#1f327a"],
  divergingMid: "#e4e7f2",
  basemap: "https://basemaps.cartocdn.com/gl/positron-nolabels-gl-style/style.json",
  mapNeutral: [176, 181, 200],
  mapLand: [85, 99, 214, 22],
  mapBorder: [184, 120, 15, 210],
};

export const PALETTES: Record<ThemeName, Palette> = { dark: DARK, light: LIGHT };

/** Categorical order, never cycled: a model or series keeps its colour on every chart. */
export const seriesOf = (C: Palette) => [C.turquoise, C.pomegranate, C.lapis, C.saffron, C.magenta];

// ---------------------------------------------------------------- resolved theme (from <html data-theme>)
function subscribeTheme(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}
const themeSnapshot = (): ThemeName => (document.documentElement.dataset.theme === "light" ? "light" : "dark");

/** Server render and hydration use "dark"; the real theme arrives right after hydration. */
export function useThemeName(): ThemeName {
  return useSyncExternalStore(subscribeTheme, themeSnapshot, () => "dark");
}

export function usePalette(): Palette {
  return PALETTES[useThemeName()];
}

// ---------------------------------------------------------------- user choice (light / dark / system)
const MODE_EVENT = "theme-mode-change";

export function readMode(): ThemeMode {
  try {
    const m = localStorage.getItem(MODE_KEY);
    return m === "light" || m === "dark" ? m : "system";
  } catch {
    return "system";
  }
}

export function resolveMode(mode: ThemeMode): ThemeName {
  if (mode !== "system") return mode;
  return window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

export function applyMode(mode: ThemeMode) {
  try {
    if (mode === "system") localStorage.removeItem(MODE_KEY);
    else localStorage.setItem(MODE_KEY, mode);
  } catch {
    /* storage blocked: the choice lasts for this page only */
  }
  document.documentElement.dataset.theme = resolveMode(mode);
  window.dispatchEvent(new Event(MODE_EVENT));
}

function subscribeMode(onChange: () => void) {
  window.addEventListener(MODE_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(MODE_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

export function useThemeMode(): ThemeMode {
  return useSyncExternalStore(subscribeMode, readMode, () => "system");
}
