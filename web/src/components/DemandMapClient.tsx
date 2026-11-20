"use client";

import dynamic from "next/dynamic";
import type { MapCity as City } from "@/lib/data";

// WebGL map: render in the browser only.
const DemandMap = dynamic(() => import("./DemandMap").then((m) => m.DemandMap), {
  ssr: false,
  loading: () => <div className="h-[min(72vh,130vw)] min-h-[420px] animate-pulse rounded-3xl border border-hairline bg-panel/50" />,
});

export function DemandMapClient({ cities }: { cities: City[] }) {
  return <DemandMap cities={cities} />;
}
