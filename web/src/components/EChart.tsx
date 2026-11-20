"use client";

import type { EChartsOption } from "echarts";
import ReactECharts from "echarts-for-react";
import { COLORS } from "@/lib/format";

/** Shared chart chrome: hairline grid, muted axes, dark tooltip, Vazirmatn. Charts stay LTR inside the RTL page. */
export const baseOption: EChartsOption = {
  backgroundColor: "transparent",
  textStyle: { fontFamily: "var(--font-vazirmatn), system-ui", color: COLORS.ink2 },
  grid: { left: 56, right: 24, top: 36, bottom: 40, containLabel: false },
  tooltip: {
    trigger: "axis",
    backgroundColor: COLORS.panel2,
    borderColor: COLORS.hairline,
    textStyle: { color: COLORS.ink, fontSize: 12 },
    extraCssText: "border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.35);direction:rtl;text-align:right",
  },
  legend: { textStyle: { color: COLORS.ink2 }, icon: "roundRect", itemWidth: 12, itemHeight: 8, top: 0 },
};

export const axis = {
  axisLine: { lineStyle: { color: COLORS.hairline } },
  axisTick: { show: false },
  axisLabel: { color: COLORS.muted, fontSize: 11 },
  splitLine: { lineStyle: { color: COLORS.hairline, opacity: 0.6 } },
};

export function EChart({ option, height = 360, ariaLabel }: { option: EChartsOption; height?: number; ariaLabel: string }) {
  return (
    <div dir="ltr" role="img" aria-label={ariaLabel}>
      <ReactECharts
        option={{ ...baseOption, ...option, aria: { enabled: true } }}
        style={{ height, width: "100%" }}
        notMerge
        lazyUpdate
        opts={{ renderer: "svg" }}
      />
    </div>
  );
}
