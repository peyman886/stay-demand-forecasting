"use client";

import type { EChartsOption } from "echarts";
import ReactECharts from "echarts-for-react";
import { useEffect, useState } from "react";
import { COLORS } from "@/lib/format";

const FALLBACK_FONT = "Vazirmatn, Tahoma, system-ui, sans-serif";

/** Shared chart chrome: hairline grid, muted axes, dark tooltip. Charts stay LTR inside the RTL page. */
export const baseOption: EChartsOption = {
  backgroundColor: "transparent",
  textStyle: { fontFamily: FALLBACK_FONT, color: COLORS.ink2 },
  grid: { left: 56, right: 24, top: 36, bottom: 40, containLabel: false },
  tooltip: {
    trigger: "axis",
    backgroundColor: COLORS.panel2,
    borderColor: COLORS.hairline,
    textStyle: { color: COLORS.ink, fontSize: 12 },
    extraCssText: "border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.35);direction:rtl;text-align:right",
  },
  legend: { textStyle: { color: COLORS.ink2 }, icon: "roundRect", itemWidth: 12, itemHeight: 8, top: 0, itemGap: 16 },
};

export const axis = {
  axisLine: { lineStyle: { color: COLORS.hairline } },
  axisTick: { show: false },
  axisLabel: { color: COLORS.muted, fontSize: 11 },
  splitLine: { lineStyle: { color: COLORS.hairline, opacity: 0.6 } },
};

/**
 * ECharts measures text itself, so it needs the real font-family name (next/font hashes it), not a CSS
 * variable; we read it once the font is loaded. `?static` disables animation (screenshots, printing).
 */
function useChartEnvironment() {
  const [env, setEnv] = useState({ font: FALLBACK_FONT, animate: true });
  useEffect(() => {
    const css = getComputedStyle(document.documentElement).getPropertyValue("--font-vazirmatn").trim();
    const animate = !new URLSearchParams(window.location.search).has("static");
    document.fonts.ready.then(() => setEnv({ font: css ? `${css}, Tahoma, sans-serif` : FALLBACK_FONT, animate }));
  }, []);
  return env;
}

export function EChart({ option, height = 360, ariaLabel }: { option: EChartsOption; height?: number; ariaLabel: string }) {
  const { font, animate } = useChartEnvironment();
  return (
    <div dir="ltr" role="img" aria-label={ariaLabel}>
      <ReactECharts
        option={{
          ...baseOption,
          ...option,
          animation: animate,
          textStyle: { ...(baseOption.textStyle as object), fontFamily: font },
          // keep the shared tooltip/legend styling when a chart customises these blocks
          tooltip: { ...(baseOption.tooltip as object), ...(option.tooltip as object) },
          legend: option.legend ? { ...(baseOption.legend as object), ...(option.legend as object) } : undefined,
          aria: { enabled: true },
        }}
        style={{ height, width: "100%" }}
        notMerge
        lazyUpdate
        opts={{ renderer: "svg" }}
      />
    </div>
  );
}
