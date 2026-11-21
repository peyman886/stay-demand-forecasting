"use client";

/* eslint-disable @typescript-eslint/no-explicit-any -- props are produced by lib/figures.ts for the same id */
import { PipelineDiagram, SnapshotDiagram } from "@/components/charts/diagrams";
import {
  CompletionCurves,
  CompletionHeatmap,
  ConcentrationChart,
  LeadChart,
  LogActivity,
  MonthlyChart,
  PaceChart,
  SearchTriangle,
  ValidationList,
  WeekdayProvince,
} from "@/components/charts/eda";
import { AzarNights, ObservedSplit, PaceByDay, ProvinceBars, TriangulationChart } from "@/components/charts/forecast";
import {
  AblationChart,
  AggregationChart,
  BacktestReplay,
  CalibrationChart,
  ConformalChart,
  CoverageChart,
  FoldsChart,
  FoldTimeline,
  HorizonChart,
  ImportanceChart,
  LadderChart,
  TiersChart,
  WeekdayErrorChart,
} from "@/components/charts/model";

export const FIGURE_IDS = [
  "azar-nights",
  "observed-split",
  "provinces",
  "pace-by-day",
  "triangulation",
  "pace",
  "lead",
  "monthly",
  "completion-curves",
  "completion-heatmap",
  "search-triangle",
  "weekday-province",
  "concentration",
  "log-activity",
  "validation",
  "ladder",
  "folds",
  "fold-timeline",
  "backtest-replay",
  "horizon",
  "weekday-error",
  "importance",
  "tiers",
  "coverage",
  "aggregation",
  "calibration",
  "ablation",
  "conformal",
  "pipeline",
  "snapshot",
] as const;
export type FigureId = (typeof FIGURE_IDS)[number];

/** Renders one registered figure; `data` comes from FIGURES[id].select on the server. */
export function FigureView({ id, data }: { id: FigureId; data: any }) {
  switch (id) {
    case "azar-nights":
      return <AzarNights daily={data} />;
    case "observed-split":
      return <ObservedSplit daily={data} />;
    case "provinces":
      return <ProvinceBars provinces={data} />;
    case "pace-by-day":
      return <PaceByDay rows={data} />;
    case "triangulation":
      return <TriangulationChart rows={data} />;
    case "pace":
      return <PaceChart pace={data} />;
    case "lead":
      return <LeadChart lead={data} />;
    case "monthly":
      return <MonthlyChart monthly={data} />;
    case "completion-curves":
      return <CompletionCurves completion={data} />;
    case "completion-heatmap":
      return <CompletionHeatmap completion={data} />;
    case "search-triangle":
      return <SearchTriangle grid={data} />;
    case "weekday-province":
      return <WeekdayProvince weekday={data} />;
    case "concentration":
      return <ConcentrationChart concentration={data} />;
    case "log-activity":
      return <LogActivity act={data} />;
    case "validation":
      return <ValidationList rows={data} />;
    case "ladder":
      return <LadderChart leaderboard={data} />;
    case "folds":
      return <FoldsChart folds={data} />;
    case "fold-timeline":
      return <FoldTimeline folds={data} />;
    case "backtest-replay":
      return <BacktestReplay replay={data.replay} folds={data.folds} />;
    case "horizon":
      return <HorizonChart horizon={data} />;
    case "weekday-error":
      return <WeekdayErrorChart weekday={data} />;
    case "importance":
      return <ImportanceChart importance={data} />;
    case "tiers":
      return <TiersChart tiers={data} />;
    case "coverage":
      return <CoverageChart coverage={data} />;
    case "aggregation":
      return <AggregationChart aggregation={data} />;
    case "calibration":
      return <CalibrationChart calibration={data.calibration} folds={data.folds} />;
    case "ablation":
      return <AblationChart ablation={data} />;
    case "conformal":
      return <ConformalChart conformal={data} />;
    case "pipeline":
    case "snapshot":
      // keep diagram text legible on phones: fixed minimum width, scroll sideways
      return (
        // dir=ltr: an RTL scroll box would open scrolled to the right and hide the start of the diagram
        <div className="overflow-x-auto" dir="ltr">
          <div className="min-w-[680px]">{id === "pipeline" ? <PipelineDiagram /> : <SnapshotDiagram />}</div>
        </div>
      );
  }
}
