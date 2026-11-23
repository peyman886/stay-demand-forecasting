/**
 * Every model feature, in plain Persian: its group, what it measures and where its name comes from.
 * tests/test_docs_sync.py fails if a feature of features.py is missing here or in docs/guide/04-features.md.
 */
export type FeatureGroup =
  | "observed"
  | "curve"
  | "additive"
  | "level"
  | "season"
  | "market"
  | "calendar"
  | "static";

export const GROUP_FA: Record<FeatureGroup, string> = {
  observed: "آنچه ثبت شده",
  curve: "منحنی تکمیل",
  additive: "pickup جمعی",
  level: "سطح و روند",
  season: "فصل و سال قبل",
  market: "بازار",
  calendar: "تقویم",
  static: "ثابت‌های شهر",
};

type Info = { group: FeatureGroup; meaning: string; name: string };

export const FEATURE_INFO: Record<string, Info> = {
  h: { group: "observed", meaning: "افق: چند روز تا تاریخ ورود مانده است", name: "horizon" },
  obs_rel: { group: "observed", meaning: "همه‌ی جست‌وجوهای ثبت‌شده تا origin برای این تاریخ ورود (O)، نسبت به سطح شهر", name: "observed ÷ base" },
  obs1_rel: { group: "observed", meaning: "جست‌وجوهای خودِ روز origin (روز آخر)", name: "observed in the last 1 day" },
  obs3_rel: { group: "observed", meaning: "جست‌وجوهای ۳ روز آخر", name: "observed in the last 3 days" },
  obs7_rel: { group: "observed", meaning: "جست‌وجوهای ۷ روز آخر", name: "observed in the last 7 days" },
  obs_prev7_rel: { group: "observed", meaning: "جست‌وجوهای ۷ روزِ قبل از آن (روز ۸ تا ۱۴ قبل از origin)", name: "observed in the previous 7 days" },
  obs_accel: { group: "observed", meaning: "شتاب ورود: هفته‌ی اخیر تقسیم بر هفته‌ی قبلش", name: "acceleration" },
  log_base: { group: "observed", meaning: "لگاریتم اندازه‌ی شهر (base)", name: "log(base)" },
  curve_f: { group: "curve", meaning: "سهم معمولِ تقاضا که در این افق دیده می‌شود، برای همین شهر و روز هفته: F", name: "completion curve F(h)" },
  curve_nat: { group: "curve", meaning: "همان منحنی در سطح کشور، برای همان روز هفته", name: "curve, national" },
  pickup_mult_rel: { group: "curve", meaning: "برآورد کل تقاضا با pickup ضربی: O ÷ F", name: "multiplicative pickup" },
  pickup_rem_rel: { group: "curve", meaning: "برآورد R با pickup ضربی: O ÷ F − O", name: "multiplicative pickup, remaining" },
  add_rem_rel: { group: "additive", meaning: "میانگین R در چهار تاریخ ورودِ هم‌روزِ اخیر، در همین افق", name: "additive pickup, remaining" },
  lvl_dow_rel: { group: "additive", meaning: "میانگین تقاضای نهایی همان چهار تاریخ ورود هم‌روز", name: "level, same day of week" },
  lvl7_rel: { group: "level", meaning: "میانگین تقاضای ۷ تاریخ ورودِ کاملِ اخیر", name: "level, 7 days" },
  trend_28_56: { group: "level", meaning: "سطح ۲۸ روز اخیر تقسیم بر ۲۸ روزِ قبل از آن", name: "trend: days 1–28 vs 29–56" },
  zero_share28: { group: "level", meaning: "چند درصد از ۲۸ روز اخیر صفر جست‌وجو داشته", name: "share of zero days in 28" },
  season_ratio: { group: "season", meaning: "همین تاریخِ پارسال چند برابر روز معمولِ پارسال بود", name: "seasonal ratio" },
  obs_ly_rel: { group: "season", meaning: "O پارسال در همین افق، نسبت به سطح پارسال", name: "observed, last year" },
  growth_city: { group: "season", meaning: "رشد سال‌به‌سال شهر (با shrinkage به رشد ملی)", name: "growth, city" },
  growth_nat: { group: "season", meaning: "رشد سال‌به‌سال کل کشور", name: "growth, national" },
  pace_nat: { group: "season", meaning: "O ملی امسال تقسیم بر O ملی پارسال در همین افق", name: "pace, national" },
  yoy_fc_rel: { group: "season", meaning: "پیش‌بینی ساده‌ی «پارسال × رشد»", name: "year-over-year forecast" },
  nat_obs_rel: { group: "market", meaning: "O کل کشور برای همین تاریخ ورود، نسبت به سطح کشور", name: "observed, national" },
  prov_obs_rel: { group: "market", meaning: "همان، در سطح استان", name: "observed, province" },
  city_vs_prov: { group: "market", meaning: "شهر نسبت به استانش برای همین تاریخ جلوتر است یا عقب‌تر", name: "city vs province" },
  dow: { group: "calendar", meaning: "روز هفته‌ی ورود (شنبه = ۰ … جمعه = ۶)", name: "day of week" },
  jalali_month: { group: "calendar", meaning: "ماه جلالی ورود", name: "Jalali month" },
  jalali_day: { group: "calendar", meaning: "روز ماه جلالی", name: "Jalali day" },
  is_holiday: { group: "calendar", meaning: "تعطیل رسمی است", name: "is holiday" },
  is_off: { group: "calendar", meaning: "تعطیل است (جمعه یا تعطیل رسمی)", name: "is off" },
  next_day_off: { group: "calendar", meaning: "فردای ورود تعطیل است", name: "next day off" },
  prev_day_off: { group: "calendar", meaning: "دیروزِ ورود تعطیل بود", name: "previous day off" },
  off_next3: { group: "calendar", meaning: "چند روز از همین روز و دو روز بعد تعطیل است", name: "off days in the next 3" },
  is_bridge: { group: "calendar", meaning: "بین‌التعطیل: روز کاری بین دو تعطیلی نزدیک", name: "is bridge day" },
  days_to_holiday: { group: "calendar", meaning: "چند روز تا تعطیل رسمی بعدی (حداکثر ۴۵)", name: "days to holiday" },
  days_since_holiday: { group: "calendar", meaning: "چند روز از تعطیل رسمی قبلی گذشته (حداکثر ۴۵)", name: "days since holiday" },
  is_yalda: { group: "calendar", meaning: "شب یلدا (۳۰ آذر)", name: "is Yalda" },
  is_nowruz: { group: "calendar", meaning: "نوروز (۱ تا ۱۳ فروردین)", name: "is Nowruz" },
  origin_dow: { group: "calendar", meaning: "روز هفته‌ی origin (روزی که پیش‌بینی می‌کنیم)", name: "origin day of week" },
  province: { group: "static", meaning: "استان (برچسب)", name: "province" },
  lat: { group: "static", meaning: "عرض جغرافیایی", name: "latitude" },
  lon: { group: "static", meaning: "طول جغرافیایی", name: "longitude" },
  city_id: { group: "static", meaning: "شناسه‌ی شهر، به‌صورت دسته‌ای (categorical)", name: "city id" },
};
