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
  q_lo: number;
  q_hi: number;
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
};

export type ModelPayload = {
  labels: Record<string, string>;
  leaderboard: { model: string; label: string; wape_tuning: number; wape_holdout: number; bias_tuning: number; bias_holdout: number }[];
  folds: { model: string; fold: string; fold_start: string; holdout: boolean; wape: number; bias: number }[];
  horizon: { model: string; h: number; wape: number; bias: number }[];
  horizon_bucket: { model: string; h_bucket: string; wape: number; bias: number; error_share: number }[];
  tiers: { model: string; tier: string; wape: number; bias: number; volume_share: number; error_share: number }[];
  weekday: { model: string; dow: number; wape: number; bias: number }[];
  importance: { feature: string; share: number; sd: number | null }[];
  coverage: { fold: string; coverage_cells: number; coverage_volume: number }[];
  aggregation?: { keep_top: number; n_clusters: number; wape: number }[];
  settings: Record<string, unknown>;
};

export const loadOverview = () => read<Overview>("overview.json");
export const loadCities = () => read<CitiesPayload>("cities.json");
export const loadEda = () => read<Eda>("eda.json");
export const loadModel = () => read<ModelPayload>("model.json");
