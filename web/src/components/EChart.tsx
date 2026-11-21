"use client";

import type { EChartsOption } from "echarts";
import ReactECharts from "echarts-for-react";
import { useEffect, useState } from "react";
import { isolate } from "@/lib/format";
import { type Palette, usePalette } from "@/lib/theme";

const FALLBACK_FONT = "Vazirmatn, Tahoma, system-ui, sans-serif";

/** Shared axis chrome: hairline grid, muted labels. */
export function axisOf(C: Palette) {
  return {
    axisLine: { lineStyle: { color: C.hairline } },
    axisTick: { show: false },
    axisLabel: { color: C.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: C.hairline, opacity: 0.6 } },
    nameTextStyle: { color: C.muted },
  };
}

/** Palette + axis chrome for chart components, which rebuild their option when the theme changes. */
export function useChartKit() {
  const C = usePalette();
  return { C, ax: axisOf(C) };
}

function baseOption(C: Palette, font: string): EChartsOption {
  return {
    backgroundColor: "transparent",
    textStyle: { fontFamily: font, color: C.ink2 },
    grid: { left: 56, right: 24, top: 36, bottom: 40, containLabel: false },
    tooltip: {
      trigger: "axis",
      backgroundColor: C.panel2,
      borderColor: C.hairline,
      textStyle: { color: C.ink, fontSize: 12, fontFamily: font },
      extraCssText: `border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,${C.name === "dark" ? 0.35 : 0.12});direction:rtl;text-align:right`,
    },
    legend: {
      textStyle: { color: C.ink2, fontFamily: font },
      // series names mix Persian and Latin ("بازه‌ی P10–P90"); isolate them so they read right-to-left
      formatter: (name: string) => isolate(name),
      icon: "roundRect",
      itemWidth: 12,
      itemHeight: 8,
      top: 0,
      itemGap: 16,
      inactiveColor: C.hairline,
    },
  };
}

/**
 * ECharts measures text itself, so it needs the real font-family name (next/font hashes it), not a CSS
 * variable; we read it once the font is loaded. `?static` disables animation (screenshots, printing).
 */
function useChartEnvironment() {
  const [env, setEnv] = useState({ font: FALLBACK_FONT, animate: true });
  useEffect(() => {
    const css = getComputedStyle(document.documentElement).getPropertyValue("--font-vazirmatn").trim();
    const animate =
      !new URLSearchParams(window.location.search).has("static") &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.fonts.ready.then(() => setEnv({ font: css ? `${css}, Tahoma, sans-serif` : FALLBACK_FONT, animate }));
  }, []);
  return env;
}

type Props = {
  option: EChartsOption;
  height?: number;
  ariaLabel: string;
  onEvents?: Record<string, (params: unknown) => void>;
  /** canvas for dense, frequently redrawn charts (thousands of cells); SVG otherwise */
  renderer?: "svg" | "canvas";
};

export function EChart({ option, height = 360, ariaLabel, onEvents, renderer = "svg" }: Props) {
  const C = usePalette();
  const { font, animate } = useChartEnvironment();
  const base = baseOption(C, font);
  return (
    <div dir="ltr" role="img" aria-label={ariaLabel}>
      <ReactECharts
        option={{
          ...base,
          ...option,
          animation: animate,
          textStyle: { ...(base.textStyle as object), fontFamily: font },
          // keep the shared tooltip/legend styling when a chart customises these blocks
          tooltip: { ...(base.tooltip as object), ...(option.tooltip as object) },
          legend: option.legend ? { ...(base.legend as object), ...(option.legend as object) } : undefined,
          aria: { enabled: true },
        }}
        style={{ height, width: "100%" }}
        notMerge
        lazyUpdate
        onEvents={onEvents}
        opts={{ renderer }}
      />
    </div>
  );
}
