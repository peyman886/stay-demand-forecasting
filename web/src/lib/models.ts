import type { Palette } from "@/lib/theme";

export const FINAL = "lightgbm_calibrated";

/** Persian display names (the pipeline's own labels are English, see reporting/results.py). */
export const MODEL_FA: Record<string, string> = {
  lightgbm_calibrated: "مدل نهایی (کالیبره)",
  lightgbm: "LightGBM (L1 + Tweedie)",
  multiplicative_pickup: "pickup ضربی",
  additive_pickup: "pickup جمعی",
  yoy_seasonal: "پارسال × رشد",
  seasonal_naive: "میانگین هم‌روز اخیر",
  observed_only: "فقط ثبت‌شده (O)",
};

/** Order used in legends and comparisons: the final model first, then the strongest baselines. */
export const MODEL_ORDER = [
  "lightgbm_calibrated",
  "multiplicative_pickup",
  "additive_pickup",
  "yoy_seasonal",
  "seasonal_naive",
  "lightgbm",
  "observed_only",
] as const;

/** A model keeps its colour on every chart (categorical order, never cycled). */
export function modelColor(C: Palette, model: string): string {
  switch (model) {
    case "lightgbm_calibrated":
      return C.turquoise;
    case "multiplicative_pickup":
      return C.pomegranate;
    case "additive_pickup":
      return C.lapis;
    case "yoy_seasonal":
      return C.saffron;
    case "seasonal_naive":
      return C.magenta;
    default:
      return C.muted;
  }
}

/** Display name, isolated right-to-left so mixed labels ("pickup ضربی") keep their order inside LTR charts. */
export const modelName = (model: string) => `⁧${MODEL_FA[model] ?? model}⁩`;

/** Ablation variants (scripts/ablation.py) in reading order, with what each one changes. */
export const ABLATION_FA: Record<string, string> = {
  default: "پایه: یک LightGBM با L1",
  curve_window_28d: "پنجره‌ی منحنی ۲۸ روزه",
  median_base: "base با میانه",
  window_365d: "آموزش فقط روی ۳۶۵ روز اخیر",
  exclude_war: "حذف بازه‌ی جنگ از آموزش",
  city_category: "شناسه‌ی شهر (categorical)",
  city_no_war: "شهر + حذف جنگ",
  objective_tweedie: "زیان Tweedie",
  tweedie_city: "Tweedie + شهر",
  tweedie_city_no_war: "Tweedie + شهر + حذف جنگ",
  l1_tweedie_city_no_war: "L1 و Tweedie + شهر + حذف جنگ (انتخاب)",
};
export const ABLATION_ORDER = Object.keys(ABLATION_FA);
export const ABLATION_CHOSEN = "l1_tweedie_city_no_war";
