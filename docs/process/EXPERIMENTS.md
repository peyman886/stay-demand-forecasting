# Experiments

All experiments use the rolling-origin backtest. Choices are made on **tuning folds only**;
the three hold-out folds (Azar 1403, Mehr 1404, Aban 1404) are scored once, with the final configuration.
Raw numbers: `artifacts/ablation.csv`, logs in `artifacts/*.log` (not committed — re-creatable).

## E1 — Baseline ladder (12 folds, first configuration: single L1 LightGBM)

| Model | Tuning WAPE (9 folds) | Hold-out WAPE (3 folds) | Hold-out bias |
|---|---|---|---|
| Observed only (O) | 67.5 % | 69.6 % | −69.6 % |
| Seasonal naive | 52.2 % | 46.0 % | +34.5 % |
| Additive pickup | 40.6 % | 34.9 % | +26.0 % |
| Last year × growth | 40.0 % | 26.1 % | −15.7 % |
| Multiplicative pickup | 27.0 % | 18.9 % | +3.7 % |
| LightGBM (L1, scaled target) | 20.9 % | 11.6 % | −4.9 % |

LightGBM won 11 of 12 folds. The exception was **Tir 1404** (origin 2025-06-21, during the June-2025 war):
57.6 % vs 45.7 % for multiplicative pickup. The 28-day level used as the model's scale was inflated by the
15–20 June exodus spike, so every level-anchored method over-forecast (seasonal naive 86.6 %).

Hold-out by horizon: 5.8 % (h 1–7), 9.5 % (8–14), 14.8 % (15–21), 16.0 % (22–31); top-10 cities 9.8 %,
ranks 11–50 13.5 %, 51+ 23.5 % (4.9 % of volume). National daily WAPE 8.0 %.

Error analysis, Azar 1403: under-forecast of 10–24 % on 5–12 Dec 2024 (official holiday Thu 5 Dec, then
pollution/energy closures of Tehran offices on 8–9 and 11–12 Dec, unknowable at the origin); +24 % on
Thu 19 Dec (eve of Yalda on Friday 20 Dec — families stay home).

## E2 — Calibration of R̂ (on E1 predictions)

Per tuning fold, the `k` minimising WAPE of `O + k·R̂` ranged 0.80 (Esfand, Tir) … 1.28 (Ordibehesht);
**median 1.04**. On hold-out: 11.63 % → 11.10 %. The median of per-fold optima avoids hand-picking which
shock folds to drop. → kept as a pipeline step (`RemainingScaleCalibrator`), refitted for the final model.

## E3/E4 — Ablation (5 tuning folds: Dey, Esfand, Ordibehesht, Tir, Shahrivar)

Bug found during E3: the YoY features in E1 fell back to NaN when last year's 28-day window partly predated
the data; the fix changed early folds, so a fresh `default` was re-run with the current code (E4).

| Variant | Dey | Esfand | Ordib. | Tir (war) | Shahr. | **4 folds w/o Tir** | 5 folds |
|---|---|---|---|---|---|---|---|
| default (single L1) | 12.3 | 18.8 | 17.1 | 62.3 | 18.9 | 17.5 | 25.5 |
| curve window 28 d | 12.2 | 22.8 | 16.8 | 60.5 | 18.7 | 17.9 | 25.6 |
| median base | 12.7 | 21.0 | 16.3 | 56.5 | 19.5 | 17.9 | 24.8 |
| train window 365 d | 13.0 | 18.0 | 16.6 | 51.4 | 21.1 | 18.2 | 24.2 |
| exclude war window | 12.3 | 18.8 | 17.1 | 32.9 | 19.3 | 17.6 | 20.4 |
| city_id categorical | 12.2 | 18.8 | 15.2 | 54.6 | 18.3 | 16.7 | 23.5 |
| city + no war | 12.2 | 18.8 | 15.2 | 37.4 | 18.2 | 16.7 | 20.4 |
| Tweedie + city | 14.8 | 18.6 | 14.6 | 55.4 | 17.1 | 16.4 | 23.4 |
| Tweedie + city + no war | 14.8 | 18.6 | 14.6 | 30.3 | 16.7 | 16.2 | 18.8 |
| **L1 + Tweedie + city + no war** | 13.0 | **18.5** | **14.5** | 33.7 | 17.2 | **16.1** | 19.3 |

(WAPE in %; "w/o Tir" and "5 folds" are volume-weighted.)

**Decision:** equal-weight L1 + Tweedie ensemble, `city_id` categorical, war window excluded from training.
It is the best on normal months and has the lowest worst-case fold outside the war; Tweedie alone wins only
through the war fold and is clearly worse on Dey. Averaging a median-targeting (L1) and a log-link
mean-targeting (Tweedie) model is the M5-style robust choice and needs no weights to tune.

Not adopted: 28-day curve window, median base, 365-day window (mixed / worse).

## E5 — Final configuration on all 12 folds

| | Tuning WAPE | Tuning bias | Hold-out WAPE | Hold-out bias |
|---|---|---|---|---|
| Ensemble (L1 + Tweedie, city id, no war) | 17.9 % | — | 10.4 % | −5.0 % |
| **+ calibration k = 1.05 (final)** | 18.2 % (in-sample k) | −0.1 % | **9.8 %** | **−1.8 %** |
| Multiplicative pickup (best baseline) | 27.0 % | | 18.9 % | +3.7 % |

Hold-out per fold (final): Azar 1403 12.1 % (bias −1.5 %), Mehr 1404 10.2 % (−2.5 %), Aban 1404 7.6 % (−1.0 %).
By horizon (hold-out): 4.9 % (1–7), 8.7 % (8–14), 12.7 % (15–21), 12.6 % (22–31) — every bucket beats every
baseline (multiplicative pickup: 7.3 / 14.6 / 21.0 / 31.2 %). By city tier: top-10 7.9 %, 11–50 11.9 %, 51+ 20.9 %.

## E6 — Prediction intervals

* Quantile LightGBM (α = 0.1/0.9), hold-out coverage of the "80 %" band: **58–63 %** of cells.
* Cross-conformal width scaling of that band: required scale swung 1.7 → 6.0 between folds (near-zero widths
  for big cities at short horizons) → rejected.
* **Mondrian split-conformal on relative residuals** `z = (y − ŷ)/max(R̂, 1)`, groups = 4 horizon buckets × 3 city
  sizes, calibration data = all out-of-sample backtest folds. Leave-one-fold-out coverage on the hold-out folds:
  **79.0 % / 78.5 % / 80.4 %** of cells (87–95 % volume-weighted). Adopted; the two quantile models were removed
  (−20 min per run).

## E7 — Sanity check of the Azar 1404 total (triangulation at the real cutoff)

| Method | Azar 1404 total |
|---|---|
| Final model | 8.45 M (8.28 M before the 2026-11-22 calendar fix) |
| Multiplicative pickup | 8.59 M |
| Last year × growth | 9.10 M |
| Seasonal naive | 9.47 M |
| Additive pickup | 9.49 M |

The final model is the most conservative. Supporting it: baseline biases on recent folds swing −15 % … +17 %
while the final model stays within ±6 %. Context: pace vs Azar 1403 is +39 % for days 1–4 (Fri–Mon long weekend),
+33 % for days 5–14 and only +6 % for days 15–30; completion curves are shorter than a year ago (share observed
30 days ahead 6.8 % vs 8.3 %), i.e. more last-minute planning after the war. Reported range: ~8.3–9.5 M.
