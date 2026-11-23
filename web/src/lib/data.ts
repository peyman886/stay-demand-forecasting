import { promises as fs } from "node:fs";
import path from "node:path";

/** JSON written by `uv run sdf export` (src/stay_demand_forecasting/reporting/dashboard.py). */
const DATA_DIR = path.join(process.cwd(), "public", "data");

async function read<T>(name: string): Promise<T> {
  return JSON.parse(await fs.readFile(path.join(DATA_DIR, name), "utf8")) as T;
}

export type Kpis = {
  forecast_total: number;
  observed_total: number;
  observed_share: number;
  azar_1403_total: number;
  yoy: number;
  wape_holdout: number;
  wape_tuning: number;
  bias_holdout: number;
  wape_azar_1403: number;
  best_baseline: string;
  best_baseline_wape_holdout: number;
  improvement_vs_best_baseline: number;
  n_cities: number;
  n_days: number;
};

export type DailyRow = {
  checkin: string;
  h: number;
  obs: number;
  y_hat: number;
  band_lo: number;
  band_hi: number;
  y_last_year: number | null;
  dow: number;
  is_holiday: number;
  is_off: number;
  jalali: string;
  weekday_fa: string;
};

export type ProvinceRow = {
  province_code: number;
  province_en: string;
  province_fa: string;
  forecast: number;
  azar_1403: number;
  observed: number;
  n: number;
  yoy: number;
  share: number;
};

export type Overview = {
  generated_at: string;
  cutoff: string;
  cutoff_jalali: string;
  target: { name: string; name_fa: string; start: string; end: string };
  kpis: Kpis;
  daily: DailyRow[];
  provinces: ProvinceRow[];
  top_cities: {
    city_code: number;
    name_fa: string;
    name_en: string;
    province_fa: string;
    forecast: number;
    observed: number;
    azar_1403: number;
    yoy: number | null;
    share: number;
  }[];
};

export type City = {
  city_code: number;
  name_fa: string;
  name_en: string;
  province_fa: string;
  province_en: string;
  province_code: number;
  lat: number;
  long: number;
  forecast: number;
  observed: number;
  azar_1403: number | null;
  azar_1402: number | null;
  aban_1404: number | null;
  yoy: number | null;
  pace: number | null;
  share: number;
  volume_365: number;
  daily: { obs: number[]; y_hat: number[]; q_lo: number[]; q_hi: number[] };
  history: { y?: number[]; y_last_year?: number[] };
};

export type MapCity = Omit<City, "daily" | "history">;

export type CitiesPayload = { dates: string[]; jalali: string[]; history_start: string; cities: City[] };

export type Eda = {
  monthly: { jalali_month: string; start: string; y: number; days: number; y_per_day: number }[];
  daily: { checkin: string; jalali: string; y: number | null; obs_at_cutoff: number | null; dow: number; is_holiday: number }[];
  lead_profile: { lead: number; share_all: number; share_last_365: number; cum_all: number; cum_last_365: number }[];
  completion: { months: string[]; rows: { month: string; h: number; share_observed: number }[] };
  pace: { year: number; days_before: number; observed: number; final: number | null }[];
  concentration: { city_code: number; name_fa: string; name_en: string; province_en: string; volume: number; rank: number; share: number; cum_share: number }[];
  concentration_summary: Record<string, number>;
  weekday: { province: string; dow: number; ratio: number }[];
  log_activity: { log_date: string; searches: number; ratio: number | null; anomaly: boolean | null }[];
  triangle: { checkin: string; lead: number; searches: number }[];
  validation: { ok: boolean; check: string; detail: string }[];
  pace_by_h: PaceByH[];
  sparsity: Sparsity;
  quality: Quality;
  geo: Geo;
};

/** Data-quality audit beyond schema checks (quality.py). */
export type Quality = {
  summary: { id: string; check: string; status: "ok" | "note" | "warn"; value: string; detail: string }[];
  spikes: {
    city_code: number;
    log_date: string;
    n: number;
    med: number;
    ratio: number;
    concentration: number;
    cities_that_day: number;
    kind: "single_city" | "event";
    excess: number;
    name_fa: string | null;
    province_fa: string | null;
  }[];
  drops: { log_date: string; n: number; ratio: number }[];
  late_cities: { city_code: number; active_from: string; peak: number; name_fa: string | null; province_fa: string | null }[];
  lead_tail: { lead: number; fit: number; search_count: number | null }[];
};

export type GeoFeatureCollection = {
  type: "FeatureCollection";
  features: { type: "Feature"; properties: { name: string; name_fa: string; province?: string }; geometry: unknown }[];
};

/** Boundary layers and the geography of every city (geo.py, analysis.EdaAnalyzer.geography). */
export type Geo = {
  provinces: GeoFeatureCollection;
  counties: GeoFeatureCollection;
  attribution: string;
  cities: {
    city_code: number;
    name_fa: string;
    name_en: string;
    province_fa: string;
    province_en: string;
    county: string;
    lat: number;
    long: number;
    geo_status: "ok" | "near_border" | "other_province";
    province_point: string;
    province_point_fa: string;
    border_km: number;
    volume: number;
    volume_share: number;
    early_share: number | null;
    growth: number | null;
    dist_tehran: number;
    holdout_wape: number | null;
    holdout_bias: number | null;
  }[];
  province_summary: {
    province_en: string;
    province_fa: string;
    cities: number;
    counties: number;
    volume: number;
    volume_share: number;
    early_share: number;
    growth: number;
  }[];
};

/** Zero (city, night) cells and the zero-inflation check of the EDA chapter. */
export type Sparsity = {
  summary: {
    days: number;
    n_cities: number;
    zero_cells: number;
    cube_nonzero: number;
    cities_zero_half: number;
    cities_zero_half_volume: number;
    cities_never_zero: number;
    cities_never_zero_volume: number;
    median_dispersion: number;
    excess_zero_poisson: number;
    excess_zero_local: number;
    excess_zero_nb: number;
    one_night_cities: number;
    one_night_day: string;
    one_night_searches: number;
    zero_inflated_cities: number;
  };
  cities: {
    city_code: number;
    name_fa: string;
    province_fa: string;
    mean: number;
    zero_share: number;
    p0_poisson: number;
    p0_local: number;
    p0_nb: number;
    volume_share: number;
    nights_with_demand: number;
  }[];
  months: { month: string; start: string; zero_share: number; active_cities: number }[];
  remaining: { h: number; zero_share: number; zero_share_active: number; remaining_share: number }[];
};

/** National O at the cutoff per Azar day: 1404 vs 1403 at the same horizon. */
export type PaceByH = { h: number; obs_1404: number; obs_1403: number; y_1403: number; ratio: number };

export type FoldMeta = {
  fold: string;
  fold_start: string;
  test_end: string;
  origin: string;
  holdout: boolean;
  cells: number;
  train_start: string;
};

export type ReplayFold = {
  fold: string;
  fold_start: string;
  holdout: boolean;
  dates: string[];
  y: number[];
  obs: number[];
  models: Record<string, number[]>;
};

export type Ablation = {
  rows: { variant: string; fold: string; wape: number; bias: number }[];
  summary: { variant: string; wape_all: number; wape_no_war: number }[];
};

export type Conformal = {
  quantiles: [number, number];
  groups: { h_bucket: string; tier: number; tier_label: string; z_lo: number; z_hi: number }[];
};

export type Triangulation = { model: string; total: number; label: string; wape_holdout: number; bias_holdout: number }[];

export type IndexEntry = { c: number; n: string; e: string; p: string; f: number };

/** Worked example of the features chapter (reporting/feature_explainer.py), checked against the builders. */
export type FeaturesPayload = {
  origin: string;
  origin_jalali: string;
  checkin: string;
  checkin_jalali: string;
  h: number;
  city: { code: number; name_fa: string; province_fa: string };
  province_cities: number;
  base: number;
  curve_window: number;
  kappa: number;
  windows: { obs: number; obs1: number; obs3: number; obs7: number; prev7: number };
  /** inputs of the research-review groups that are switched on (features.extra_groups) */
  extra: {
    lead_mix?: { early: number; far: number; fresh: number };
    activity?: { now: number; prev: number; nat_now: number; nat_ly: number };
    pace?: { obs_ly: number; nat: number; prov: number; city: number };
    long_level?: { lvl90: number; lvl365: number; prev84: number; share28: number };
    last_year_align?: { jalali_date: string; hijri_date: string; y_jalali: number; y_hijri: number; lvl_ly: number };
    geo?: Record<string, number>;
    curve_drift?: { f56: number; f14: number; chain_ladder: number };
  };
  booking: {
    target: { checkin: string; leads: number[]; counts: number[] };
    previous: { checkin: string; leads: number[]; counts: number[] };
  };
  curve: {
    f_nat: number;
    f_prov: number;
    f_city_raw: number;
    f_city: number;
    num: number;
    den: number;
    den_prov: number;
    f_dow: number;
    adj: number;
    curve_f: number;
  };
  curves: {
    h: number[];
    nat: (number | null)[];
    prov: (number | null)[];
    cities: {
      code: number;
      name_fa: string;
      province_fa: string;
      searches: number;
      weight: number;
      raw: (number | null)[];
      shrunk: (number | null)[];
      prov: (number | null)[];
      prov_searches: number;
    }[];
  };
  shrinkage: { code: number; name_fa: string; province_fa: string; searches: number; weight: number }[];
  weekday: { h: number[]; ratio: (number | null)[][] };
  same_weekday: { checkin: string; jalali: string; final: number; remaining: number }[];
  level: { lvl7: number; lvl28: number; prev28: number; zero_days: number };
  season: {
    ly_days: { checkin: string; jalali: string; y: number }[];
    y_ly: number;
    lvl_ly: number;
    obs_ly: number;
    sum_now: number;
    sum_ly: number;
    growth_raw: number;
    g_nat: number;
    g_city: number;
    kappa: number;
    nat_obs: number;
    nat_obs_ly: number;
  };
  market: { nat_obs: number; nat_base: number; prov_obs: number; prov_base: number };
  calendar: Record<string, number | string>[];
  features: { name: string; value: number }[];
  /** the model's final forecast for the same cell (results.csv) */
  forecast: number;
};

export type ModelPayload = {
  labels: Record<string, string>;
  leaderboard: { model: string; label: string; wape_tuning: number; wape_holdout: number; bias_tuning: number; bias_holdout: number }[];
  folds: { model: string; fold: string; fold_start: string; holdout: boolean; wape: number; bias: number }[];
  horizon: { model: string; h: number; wape: number; bias: number }[];
  horizon_bucket: { model: string; h_bucket: string; wape: number; bias: number; error_share: number }[];
  tiers: { model: string; tier: string; wape: number; bias: number; volume_share: number; error_share: number }[];
  weekday: { model: string; dow: number; wape: number; bias: number }[];
  province: { model: string; province_fa: string; province_en: string; wape: number; bias: number; volume_share: number; error_share: number }[];
  size: { model: string; size_order: number; size: string; n_cities: number; wape: number; bias: number; volume_share: number; error_share: number }[];
  daytype: {
    model: string;
    day_type: string;
    n_days: number;
    wape: number;
    bias: number;
    wape_holdout: number | null;
    bias_holdout: number | null;
    volume_share: number;
    error_share: number;
  }[];
  city_errors: {
    top: {
      rank: number;
      city_code: number;
      name_fa: string;
      province_fa: string;
      volume_rank: number;
      wape: number;
      bias: number;
      error_share: number;
      volume_share: number;
      cum_error_share: number;
    }[];
    curve: { error: number[]; volume: number[] };
  };
  shap: {
    global: { feature: string; share: number; sd: number | null }[];
    order: string[];
    by_horizon: { feature: string; h_bucket: string; share: number }[];
    dependence: Record<string, { x: number[]; shap: number[]; h: number[] }>;
    n_rows: number;
  };
  importance: { feature: string; share: number; sd: number | null }[];
  coverage: { fold: string; coverage_cells: number; coverage_volume: number }[];
  aggregation?: { keep_top: number; n_clusters: number; wape: number }[];
  triangulation: Triangulation;
  calibration: { factor: number; per_fold: Record<string, number> };
  conformal: Conformal;
  ablation: Ablation;
  model_study: ModelStudy;
  business: Business;
  fold_meta: FoldMeta[];
  backtest_daily: ReplayFold[];
  settings: Record<string, unknown>;
};

/** Modeling alternatives (scripts/model_study.py, E9). */
export type ModelStudy = {
  variants: { fold_set: string; variant: string; overall_wape: number; wape_no_war: number; overall_bias: number }[];
  folds: { fold_set: string; variant: string; fold: string; wape: number; bias: number }[];
  steps: { fold: string; step: number; predicted: number; true: number; ratio: number }[];
  posthoc: {
    calibration?: { none: number; global_k: number; per_bucket_k: number; factors_all_tuning: Record<string, number> };
    blend?: { global_k_only: number; with_pickup_per_bucket: number };
    national_daily_wape?: Record<string, number>;
  };
  /** E11: each city forecast as a stranger (never trained on) vs as usual, per variant and scope */
  cold_start: {
    variant: string;
    scope: string;
    wape_seen: number;
    wape_cold: number;
    bias_seen: number;
    bias_cold: number;
    volume_share: number;
  }[];
};

/** Business view of the hold-out folds (`sdf evaluate`, evaluation.py, E12). */
export type Business = {
  summary: {
    model: string;
    wape: number;
    bias: number;
    under: number;
    over: number;
    skill: number;
    level: number;
    shape: number;
    recall: number;
    precision: number;
  }[];
  high_demand: { model: string; lam: number; recall: number; precision: number; high_share: number }[];
  growth: { model: string; fold: string; fold_start: string; y: number; y_hat: number; y_last_year: number; growth_actual: number; growth_forecast: number }[];
};

/** The search triangle as a compact matrix: values[lead][checkin index]. */
export type TriangleGrid = { dates: string[]; values: number[][] };

export function triangleGrid(rows: Eda["triangle"]): TriangleGrid {
  const dates = [...new Set(rows.map((r) => r.checkin))].sort();
  const index = new Map(dates.map((d, i) => [d, i]));
  const values = Array.from({ length: 60 }, () => new Array<number>(dates.length).fill(0));
  for (const r of rows) values[r.lead][index.get(r.checkin)!] = r.searches;
  return { dates, values };
}

export const loadOverview = () => read<Overview>("overview.json");
export const loadCities = () => read<CitiesPayload>("cities.json");
export const loadEda = () => read<Eda>("eda.json");
export const loadModel = () => read<ModelPayload>("model.json");
export const loadIndex = () => read<IndexEntry[]>("index.json");
export const loadFeatures = () => read<FeaturesPayload>("features.json");
