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
import {
  BookingCurve,
  CalendarStrip,
  EstimatesChart,
  FeatureTable,
  FeatureTimeline,
  SameWeekdayBars,
  ShrinkageWeight,
  ShrunkCurves,
  WeekdayAdjust,
  WorkedExample,
} from "@/components/charts/features";
import {
  DayTypeChart,
  ErrorCitiesTable,
  ErrorParetoChart,
  ProvinceErrorChart,
  RemainingZeroChart,
  ShapDependenceChart,
  ShapGlobalChart,
  ShapHorizonChart,
  SizeErrorChart,
  SparsityMonthsChart,
  ZeroShareChart,
} from "@/components/charts/evaluation";
import { CITY_CHART, ColdStartChart, ModelStudyChart, RecursiveStepsChart, StrideChart } from "@/components/charts/study";
import { HighDemandChart, LevelShapeChart } from "@/components/charts/business";
import {
  DemandMap,
  DistanceScatter,
  LeadTailChart,
  MappingQualityMap,
  ProvinceMap,
  QualityTable,
  SpikesChart,
} from "@/components/charts/geo";
import { CubeDiagram, DailyHistory, ModelFlow, RunSteps, SplitCompare, TreeSketch } from "@/components/charts/explainers";
import { AzarNights, ObservedSplit, PaceByDay, ProvinceBars, TopCities, TriangulationChart } from "@/components/charts/forecast";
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
  "fe-timeline",
  "fe-booking",
  "fe-curves",
  "fe-shrinkage",
  "fe-weekday",
  "fe-same-weekday",
  "fe-calendar",
  "fe-ex-observed",
  "fe-ex-curve",
  "fe-ex-additive",
  "fe-ex-level",
  "fe-ex-season",
  "fe-ex-market",
  "fe-ex-calendar",
  "fe-ex-static",
  "fe-estimates",
  "fe-all",
  "top-cities",
  "daily-history",
  "cube",
  "model-flow",
  "tree-sketch",
  "split-compare",
  "run-steps",
  "error-province",
  "error-size",
  "error-daytype",
  "error-pareto",
  "error-cities",
  "shap-global",
  "shap-horizon",
  "shap-dependence",
  "sparsity-zero",
  "sparsity-remaining",
  "sparsity-months",
  "model-study",
  "recursive-steps",
  "stride",
  "city-encodings",
  "cold-start",
  "level-shape",
  "high-demand",
  "quality-table",
  "quality-spikes",
  "quality-lead-tail",
  "geo-mapping",
  "geo-demand",
  "geo-province",
  "geo-distance",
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
    case "fe-timeline":
      return <FeatureTimeline d={data} />;
    case "fe-booking":
      return <BookingCurve d={data} />;
    case "fe-curves":
      return <ShrunkCurves d={data} />;
    case "fe-shrinkage":
      return <ShrinkageWeight d={data} />;
    case "fe-weekday":
      return <WeekdayAdjust d={data} />;
    case "fe-same-weekday":
      return <SameWeekdayBars d={data} />;
    case "fe-calendar":
      return <CalendarStrip d={data} />;
    case "fe-ex-observed":
    case "fe-ex-curve":
    case "fe-ex-additive":
    case "fe-ex-level":
    case "fe-ex-season":
    case "fe-ex-market":
    case "fe-ex-calendar":
    case "fe-ex-static":
      return <WorkedExample d={data} group={id.slice(6) as never} />;
    case "fe-estimates":
      return <EstimatesChart d={data} />;
    case "fe-all":
      return <FeatureTable d={data} />;
    case "top-cities":
      return <TopCities cities={data} />;
    case "daily-history":
      return <DailyHistory daily={data.daily} forecast={data.forecast} />;
    case "cube":
      return <CubeDiagram />;
    case "model-flow":
      return <ModelFlow />;
    case "tree-sketch":
      return <TreeSketch />;
    case "split-compare":
      return <SplitCompare />;
    case "run-steps":
      return <RunSteps />;
    case "error-province":
      return <ProvinceErrorChart province={data} />;
    case "level-shape":
      return <LevelShapeChart business={data} />;
    case "high-demand":
      return <HighDemandChart business={data} />;
    case "error-size":
      return <SizeErrorChart size={data} />;
    case "error-daytype":
      return <DayTypeChart daytype={data} />;
    case "error-pareto":
      return <ErrorParetoChart errors={data} />;
    case "error-cities":
      return <ErrorCitiesTable errors={data} />;
    case "shap-global":
      return <ShapGlobalChart shap={data} />;
    case "shap-horizon":
      return <ShapHorizonChart shap={data} />;
    case "shap-dependence":
      return <ShapDependenceChart shap={data} />;
    case "sparsity-zero":
      return <ZeroShareChart sparsity={data} />;
    case "sparsity-remaining":
      return <RemainingZeroChart sparsity={data} />;
    case "sparsity-months":
      return <SparsityMonthsChart sparsity={data} />;
    case "model-study":
      return <ModelStudyChart study={data} />;
    case "recursive-steps":
      return <RecursiveStepsChart steps={data} />;
    case "stride":
      return <StrideChart study={data} />;
    case "city-encodings":
      return <ModelStudyChart study={data} only={CITY_CHART} />;
    case "cold-start":
      return <ColdStartChart study={data} />;
    case "quality-table":
      return <QualityTable quality={data} />;
    case "quality-spikes":
      return <SpikesChart quality={data} />;
    case "quality-lead-tail":
      return <LeadTailChart quality={data} />;
    case "geo-mapping":
      return <MappingQualityMap geo={data} />;
    case "geo-demand":
      return <DemandMap geo={data} />;
    case "geo-province":
      return <ProvinceMap geo={data} />;
    case "geo-distance":
      return <DistanceScatter geo={data} />;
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
