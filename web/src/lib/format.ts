const faDigits = "۰۱۲۳۴۵۶۷۸۹";

/** Latin → Persian digits (for prose; tables and axes keep Latin digits for alignment). */
export function fa(value: string | number): string {
  return String(value).replace(/\d/g, (d) => faDigits[Number(d)]);
}

/** Prose number: Persian digits and decimal separator, 9.8 → "۹٫۸". */
export function faNum(x: number, digits = 0): string {
  return fa(x.toFixed(digits)).replace(".", "٫");
}

/** Prose percentage: 0.098 → "۹٫۸٪". */
export function faPct(x: number | null | undefined, digits = 1): string {
  if (x == null || !Number.isFinite(x)) return "—";
  return `${faNum(x * 100, digits)}٪`;
}

const JALALI = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { day: "numeric", month: "long", timeZone: "UTC" });
const JALALI_YEAR = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** "2025-11-24" → "۳ آذر" (or "۳ آذر ۱۴۰۴" with the year) */
export function jalaliOf(iso: string, withYear = false): string {
  return (withYear ? JALALI_YEAR : JALALI).format(new Date(`${iso}T00:00:00Z`));
}

const MONTHS_FA = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"];
const MONTHS_EN = ["Farvardin", "Ordibehesht", "Khordad", "Tir", "Mordad", "Shahrivar", "Mehr", "Aban", "Azar", "Dey", "Bahman", "Esfand"];

/** Pipeline month label → Persian: "Azar 1403" → "آذر ۱۴۰۳" */
export function monthFa(label: string): string {
  const [name, year] = label.split(" ");
  const i = MONTHS_EN.indexOf(name);
  return i < 0 ? label : `${MONTHS_FA[i]} ${fa(year)}`;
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
  return `${fa(d)} ${MONTHS_FA[m - 1]}`;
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
