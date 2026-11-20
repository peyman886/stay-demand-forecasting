# Experiments

All experiments use the rolling-origin backtest. Choices are made on **tuning folds only**;
the three hold-out folds (Azar 1403, Mehr 1404, Aban 1404) are scored once, at the end.

## E1 — Baseline ladder (12 folds, default config)

| Model | Tuning WAPE (9 folds) | Hold-out WAPE (3 folds) | Hold-out bias |
|---|---|---|---|
| Observed only (O) | 67.5 % | 69.6 % | −69.6 % |
| Seasonal naive | 52.2 % | 46.0 % | +34.5 % |
| Additive pickup | 40.6 % | 34.9 % | +26.0 % |
| Last year × growth | 40.0 % | 26.1 % | −15.7 % |
| Multiplicative pickup | 27.0 % | 18.9 % | +3.7 % |
| **LightGBM (L1, scaled target)** | **20.9 %** | **11.6 %** | −4.9 % |

Per fold (LightGBM vs multiplicative pickup): LightGBM wins 11 of 12 folds. The exception is
**Tir 1404** (origin 2025-06-21, during the June-2025 war): 57.6 % vs 45.7 %. The 28-day level used as the
model's scale was inflated by the 15–20 June exodus spike, so every level-anchored method over-forecast
(seasonal naive 86.6 %, additive pickup 75.2 %).

Hold-out by horizon: 5.8 % (h 1–7), 9.5 % (8–14), 14.8 % (15–21), 16.0 % (22–31).
Hold-out by city tier: top-10 9.8 %, ranks 11–50 13.5 %, 51+ 23.5 % (4.9 % of volume, 9.8 % of error).
National daily WAPE on hold-out: 8.0 %.

Error analysis, Azar 1403: under-forecast of 10–24 % on 5–12 Dec 2024 (official holiday Thu 5 Dec, then
pollution/energy closures of Tehran offices on 8–9 and 11–12 Dec — not knowable at the origin); +24 % on
Thu 19 Dec (eve of Yalda on Friday 20 Dec — families stay home).

## E2 — Calibration of R̂

For each tuning fold, the factor `k` minimising WAPE of `O + k·R̂`: 0.80 (Esfand, Tir) … 1.28
(Ordibehesht). **Median = 1.04.** Applied to hold-out: 11.63 % → **11.10 %**. Using the median of per-fold
optima avoids hand-picking shock folds to exclude. Hold-out optima were 1.00 / 1.08 / 1.14
(Mehr / Azar 1403 / Aban) — consistent with a mild systematic under-forecast in a growing market.

## E3 — Ablation (5 tuning folds: Dey, Esfand, Ordibehesht, Tir, Shahrivar)

Reference (default, from E1): **24.95 %** (17.3 % without Tir).

| Variant | WAPE | Bias | Note |
|---|---|---|---|
| default | 24.95 % | +4.4 % | |
| `city_id` categorical | 23.48 % | +5.1 % | better on all 5 folds |
| train window 365 d | 24.19 % | +1.2 % | mixed: better Tir/Esfand, worse Shahrivar |
| Tweedie (p = 1.3) instead of L1 | 23.48 % | +4.2 % | ~5× faster; worse Dey, better the rest |
| _pending_ | | | |
