const faDigits = "۰۱۲۳۴۵۶۷۸۹";

/** Latin → Persian digits (for prose; tables and axes keep Latin digits for alignment). */
export function fa(value: string | number): string {
  return String(value).replace(/\d/g, (d) => faDigits[Number(d)]);
}

export function compact(n: number | null | undefined, digits = 1): string {
  if (n == null || !Number.isFinite(n)) return "—";
  const abs = Math.abs(n);
  if (abs >= 1e6) return `${(n / 1e6).toFixed(digits + 1)}M`;
  if (abs >= 1e3) return `${(n / 1e3).toFixed(abs >= 1e5 ? 0 : digits)}k`;
  return n.toFixed(0);
}

export function pct(x: number | null | undefined, digits = 1): string {
  if (x == null || !Number.isFinite(x)) return "—";
  return `${(x * 100).toFixed(digits)}%`;
}

export function signedPct(x: number | null | undefined, digits = 0): string {
  if (x == null || !Number.isFinite(x)) return "—";
  const v = (x * 100).toFixed(digits);
  return `${x >= 0 ? "+" : ""}${v}%`;
}

export const WEEKDAYS_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];

/** "1404/09/03" → "۳ آذر" */
export function jalaliDay(jalali: string): string {
  const [, m, d] = jalali.split("/").map(Number);
  const months = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"];
  return `${fa(d)} ${months[m - 1]}`;
}

export const COLORS = {
  turquoise: "#1c9a8e",
  pomegranate: "#e14a62",
  lapis: "#6a78e6",
  saffron: "#bf8016",
  saffronBright: "#f2b546",
  magenta: "#c25fb0",
  ink: "#eef0f8",
  ink2: "#b3b9d3",
  muted: "#7b84a8",
  hairline: "#2a3363",
  panel: "#161d40",
  panel2: "#1d2550",
};

export const SERIES = [COLORS.turquoise, COLORS.pomegranate, COLORS.lapis, COLORS.saffron, COLORS.magenta];
