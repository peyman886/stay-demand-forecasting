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

## E8 — Feature ideas from the research review (tuning folds only)

The three research reports (task/research, not committed) proposed more features than the 44 in v1.0. Everything not
yet built became 28 features in 8 optional groups (`features.extra_groups`, builders in `features.py`; all read through
`AsOfView` and are covered by the future-noise leakage test). `scripts/feature_study.py` builds one snapshot store with
every candidate and trains the production model (L1 + Tweedie, city id, war window excluded) on the core 44 features
plus some groups. Raw numbers: `artifacts/feature_study.csv`.

**Screening, 5 tuning folds (same folds as E3/E4), one group at a time:**

| Variant | Features | Dey | Esfand | Ordib. | Tir (war) | Shahr. | 5 folds | w/o Tir |
|---|---|---|---|---|---|---|---|---|
| core (v1.0) | 44 | 13.0 | 18.5 | 14.5 | 33.7 | 17.2 | 19.27 | 16.12 |
| + lead_mix | 47 | 13.1 | 17.8 | 14.4 | 33.6 | 17.5 | 19.25 | 16.12 |
| + activity | 47 | 13.7 | 16.4 | 17.5 | 35.4 | 18.0 | 20.23 | 16.92 |
| + pace | 46 | 12.4 | 17.7 | 15.8 | 35.1 | 17.6 | 19.77 | 16.41 |
| + long_level | 51 | 13.3 | 18.8 | 14.7 | 33.5 | 17.1 | 19.33 | 16.23 |
| + calendar_extra | 49 | 13.8 | 16.7 | 15.7 | 34.6 | 17.1 | 19.49 | 16.21 |
| + last_year_align | 46 | 11.9 | 20.1 | 15.9 | 35.4 | 17.2 | 19.96 | 16.59 |
| + geo | 47 | 13.3 | 18.0 | 16.1 | 35.2 | 17.5 | 19.92 | 16.59 |
| + curve_drift | 47 | 15.7 | 16.8 | 14.6 | 30.5 | 16.3 | **18.48** | 15.86 |
| all groups | 72 | 16.4 | 16.3 | 15.3 | 30.7 | 15.4 | **18.34** | **15.64** |

**Noise floor.** The same core model with two other LightGBM seeds (bagging and feature sampling change):
19.35 / 15.92 (seed 7) and 19.59 / 16.70 (seed 2024). So a single variant on 5 folds moves by ~0.3 pt overall and up
to ~0.8 pt without the war fold from the seed alone: six of the eight groups are indistinguishable from core
(activity slightly worse); curve_drift and "all" are below the whole seed range on 5 folds.

**Confirmation, all 9 tuning folds** (core = the v1.0 backtest, uncalibrated `lightgbm`):

| Variant | Bahman | Dey | Esfand | Farv. | Khordad | Mordad | Ordib. | Shahr. | Tir | 9 folds | w/o Tir |
|---|---|---|---|---|---|---|---|---|---|---|---|
| core | 14.9 | 13.0 | 18.5 | 9.8 | 26.1 | 20.2 | 14.5 | 17.2 | 33.7 | 17.90 | 16.45 |
| + curve_drift | 14.7 | 15.7 | 16.8 | 9.8 | 26.4 | 18.5 | 14.6 | 16.3 | 30.5 | 17.41 | 16.21 |
| all groups | 13.6 | 16.4 | 16.3 | 9.3 | 25.8 | 18.0 | 15.3 | 15.4 | 30.7 | **17.02** | **15.77** |

"All groups" is better on 7 of 9 tuning folds (−0.9 pt overall, −0.7 pt without the war fold); it loses on Dey 1403
(the earliest fold, where year-ago features are mostly missing in training) and Ordibehesht. Individually only
curve_drift (is the booking window shifting? recent vs 56-day curve, chain-ladder curve, how early the city books)
clearly helps; the other groups only help in combination.

**Decision (taken on tuning folds, before scoring the hold-out):** adopt all eight groups (72 features) as v1.1. The
hold-out folds are then scored once with the full pipeline and reported as they come out, better or worse; they are
not used to choose between "all" and "curve_drift only".

**Hold-out (scored once with the full pipeline, 72 features; artifacts kept in `artifacts/runs/v1.1/`):**

| | v1.0 (44 features) | v1.1 (72 features) |
|---|---|---|
| Tuning WAPE, 9 folds, calibrated | 18.2 % | **17.1 %** |
| Hold-out WAPE, 3 folds | **9.8 %** | 10.2 % |
| Hold-out bias | −1.8 % | **−0.5 %** |
| Azar 1403 / Mehr 1404 / Aban 1404 | **12.1** / 10.2 / **7.6 %** | 13.5 / **9.9** / 8.3 % |
| Calibration k | 1.05 | 1.03 |
| Conformal coverage (cells) | 79.0 / 78.5 / 80.4 % | 77.4 / 78.6 / 79.3 % |
| Azar 1404 total | 8.45 M | 8.33 M |

**Final decision: keep v1.0.** The tuning gain did not replicate on the untouched months (+0.4 pt hold-out WAPE,
+1.4 pt on Azar 1403, the closest analogue of the target), a gap of the size of the seed noise: the new model is not
shown to be worse, but it is not shown to be better either, and with no evidence of a gain the simpler model stays.
This overrides the pre-registered "adopt": the hold-out was used once, as a veto on a change, not to choose between
variants ("curve_drift only" was never scored on it). The eight groups stay in the code, off by default
(`extra_groups: []`); curve_drift is the first to re-test after a new shock, since its gain came from the months where
booking behaviour shifted (Tir after the war, Esfand before Nowruz).

## E9 — Modeling alternatives (protocol written before any result)

`scripts/model_study.py` changes one thing at a time relative to the production model (one direct LightGBM ensemble,
L1 + Tweedie 1.3, target `R/base`, origins every 3 days, global calibration). Variants:

* **Target:** direct total `y/base` instead of the remaining pickup `R/base` (`total_target`).
* **Direct vs recursive:** a one-day-ahead model (target = searches logged on origin + 1) rolled forward day by day,
  each day's prediction written into a copy of the cube and every feature rebuilt from it (`recursive.py`).
  Sanity check: fed the true daily searches, the roll reproduces y exactly (Dey 1403, max abs diff 0).
* **One model vs one per horizon bucket** (1–7, 8–14, 15–21, 22–31) (`bucket_models`).
* **Curve-shape clusters** (weighted k-means, k = 6, refitted at every origin) as the shrinkage parent of city curves
  instead of the province (`curve_cluster`).
* **Origin stride** 1, 2, 4, 5, 6, 7 days (production 3).
* Sample weights (3× month-end origins, 180-day recency half-life), a 180-day training window, objectives (L1 +
  Poisson, Tweedie power 1.1 / 1.5, L1 + L2 on log1p), hyperparameters (num_leaves 31 / 127, min_data_in_leaf 1000,
  learning rate 0.04 × 700 rounds, no row/feature sampling).
* **Post-hoc, no retraining** (leave-one-fold-out over the 9 tuning folds): one calibration factor per horizon bucket,
  a per-bucket blend with multiplicative pickup, and a top-down check of national daily accuracy.

**Decision rule (fixed now):** screen on the 5 tuning folds of E3/E4/E8; a variant is a candidate only if it is below
the seed-noise band of the production model (5 folds 19.27–19.59 %, without the war fold 15.92–16.70 %, E8). Candidates
are confirmed on all 9 tuning folds; anything adopted must then also not be worse on the hold-out (veto only).

**Screening (5 tuning folds; WAPE %; seed band of production 19.27–19.59 / 15.92–16.70):**

| Variant | Dey | Esfand | Ordib. | Tir (war) | Shahr. | 5 folds | w/o Tir |
|---|---|---|---|---|---|---|---|
| production (direct, R, stride 3) | 13.0 | 18.5 | 14.5 | 33.7 | 17.2 | 19.27 | 16.12 |
| **one model per horizon bucket** | 12.9 | 18.9 | 14.8 | 30.8 | 16.2 | **18.49** | **15.80** |
| recursive (one-day model, rolled) | 46.1 | 18.2 | 9.8 | 20.8 | 13.0 | 18.50 | 18.00 |
| recursive, base frozen at the origin | 47.2 | 18.8 | 11.1 | 19.8 | 13.3 | 18.93 | 18.74 |
| target y/base (direct total) | 12.6 | 17.7 | 16.8 | 33.2 | 16.2 | 19.15 | 16.08 |
| curve-shape clusters as shrinkage parent | 12.8 | 17.9 | 15.3 | 33.6 | 16.9 | 19.19 | 16.06 |
| origin stride 1 / 2 / 4 / 5 / 6 / 7 days | | | | | | 19.22 / 19.08 / 19.46 / 19.20 / 19.69 / 19.61 | 16.14 / 16.16 / 16.57 / 16.27 / 16.67 / 16.50 |
| L1 + Tweedie 1.1 / 1.5 | | | | | | 19.31 / 19.20 | 16.31 / 15.96 |
| L1 + Poisson / L1 + L2 on log1p | | | | | | 19.69 / 19.87 | 16.25 / 16.49 |
| num_leaves 31 / 127 | | | | | | 19.99 / 19.40 | 16.95 / 16.38 |
| min_data_in_leaf 1000 / lr 0.04 × 700 / no sampling | | | | | | 19.67 / 19.40 / 19.84 | 16.69 / 16.36 / 16.46 |
| 3× month-end weight / recency half-life 180 d | | | | | | 20.00 / 20.20 | 16.70 / 17.06 |
| 180-day training window | | | | | | 22.08 | 18.98 |

Only "one model per horizon bucket" is below the band on both numbers. Recursive: predicted ÷ true searches of each
rolled day start at 0.73 (Dey) … 1.22 (Tir) and drift down to 0.15–0.6 by day 28: a low first day lowers O, the recent
searches and the city base of the next day (classic error accumulation). Freezing the base does not help (Dey 47 %), so
the main feedback runs through the self-made O; a 50/50 average with the direct model gives 16.9 % on 5 folds but 16.0 %
without the war fold and 28 % on Dey. Direct stays.

**Post-hoc (leave-one-fold-out over the 9 tuning folds, uncalibrated direct = 17.90 %):** global k 18.18 %, one k per
horizon bucket 18.72 % (k = 0.96 / 1.03 / 1.04 / 1.11 for h 1–7 … 22–31), global k + per-bucket blend with
multiplicative pickup 17.95 %. National daily WAPE: final model 11.6 %, national multiplicative pickup 19.4 %, so no
top-down scaling.

**Confirmation of "one model per horizon bucket" (9 tuning folds):** 17.32 % vs 17.90 % (w/o Tir 16.08 vs 16.45 %);
better on 5 folds (Tir −2.9, Mordad −2.1, Shahrivar −1.0, Khordad −0.6, Dey −0.1), worse on 3 (Esfand, Farvardin,
Ordibehesht, +0.3 to +0.4), equal on Bahman.

**Hold-out veto (scored once):** one model per horizon bucket, calibrated with its own tuning k (1.03): **10.11 %**
(bias −2.8 %) vs production **9.82 %** (−1.8 %); worse on all three folds (Azar 1403 12.3 vs 12.1, Mehr 1404 10.3 vs
10.2, Aban 1404 8.2 vs 7.6). **Not adopted.** As in E8, the tuning gain comes from the shifting post-war months (Tir,
Mordad, Shahrivar) and does not carry over to calm months. The production model, `results.csv` and every published
number stay as in v1.0.

## E10 — Cleaning bot-like spikes before training (data-quality audit)

The audit (`quality.py`) finds 33 single-city spike days (> 5× the city's centred 29-day median, ≥ 500 searches, no
other city spiking that day), 0.16 % of all searches; the two largest are Tehran on 2024-05-08 (289 k vs ~37 k, 92 %
in two rows) and Najafabad on 2024-03-01 (136 k vs 56). `SpikeCleaner` scales every row of those city-days so the day
equals the median; the 114 event spikes (2025-06-15 … 06-20, the war exodus) are real demand and stay. Variant
`clean_spikes` of `scripts/model_study.py`: train on cleaned data, score on the **raw** data (Azar's searches contain
bots too).

| Variant | Dey | Esfand | Ordib. | Tir (war) | Shahr. | 5 folds | w/o Tir |
|---|---|---|---|---|---|---|---|
| production (raw data) | 13.0 | 18.5 | 14.5 | 33.7 | 17.2 | 19.27 | 16.12 |
| spikes cleaned | 13.8 | 17.8 | 15.9 | 34.7 | 17.6 | 19.89 | 16.65 |

Worse than production and above the seed-noise band (19.27–19.59 %); not adopted (D-016). The spikes are too small a
share for the L1 + Tweedie ensemble to be pulled by them, and the features are ratios to a 28-day base that one day
moves little.

## E11 — How the model tells cities apart; a city it has never seen

**Question.** `province` and `city_id` are LightGBM categoricals. Does a city the model has not met break it, and would
an embedding of cities (or provinces) serve better than the id?

**What a new city does today (code reading + `tests/test_new_city.py`).** (1) Searched but missing from
`cities.csv`: the validator stopped the run and `SearchCube.from_searches` would have raised. (2) In `cities.csv` but
never trained on: LightGBM sends an unseen category down the "other" side of every split; finite forecast, no error
(probe on Dey 1403: same predictions as a missing id, total −5 %). (3) No history at all: base = 1, forecast ≈ what is
on the books. Also, `city_id` was the row position in `cities.csv`, so a new city shifted every later id (harmless
while every run retrains, wrong for a saved model).

**Encodings (5 screening folds; WAPE %; seed band of production 19.27–19.59 / 15.92–16.70):**

| Variant | Dey | Esfand | Ordib. | Tir (war) | Shahr. | 5 folds | w/o Tir |
|---|---|---|---|---|---|---|---|
| production (`city_id` categorical) | 13.0 | 18.5 | 14.5 | 33.7 | 17.2 | 19.27 | 16.12 |
| no `city_id` | 13.0 | 18.2 | 16.3 | 30.5 | 17.7 | 19.20 | 16.74 |
| `city_id` as a number (splits by code order) | 14.1 | 18.5 | 16.6 | 32.9 | 17.7 | 19.87 | 17.02 |
| `city_id`, 5× categorical regularisation | 13.3 | 17.5 | 15.3 | 32.7 | 17.9 | 19.44 | 16.54 |
| city profile embedding instead of `city_id` | 13.1 | 18.7 | 16.1 | 35.6 | 20.2 | 21.07 | 17.89 |
| `city_id` + profile embedding | 12.9 | 18.1 | 15.8 | 35.3 | 18.5 | 20.22 | 16.93 |

The profile (`CityProfileFeatures`, group `city_profile`) is a hand-made 9-number embedding from the city's last 365
completed check-ins: weekend and holiday lift, the four seasons against the year, the share searched ≥ 14 days ahead,
volatility, log size. No variant is below the band on both numbers. Treating the code as a number is worse (19.9 %):
the set-based categorical split matters. Without `city_id` the war month improves (30.5 vs 33.7) and normal months get
worse (Ordibehesht +1.8): the id is what lets the model correct individual cities.

**A city the model never trained on** (`scripts/cold_start_study.py`, leave-cities-out: cities in 4 volume-balanced
groups, each group held out of training and then forecast; Dey 1403, Ordibehesht 1404, Shahrivar 1404; raw WAPE %):

| Variant | city in training | city never seen | bias in / never seen |
|---|---|---|---|
| production (`city_id`) | 15.6 | 21.6 | −8.2 / −15.4 % |
| no `city_id` | 16.4 | 17.5 | −9.7 / −9.4 % |
| profile embedding, no `city_id` | 17.7 | 17.8 | −10.9 / −11.1 % |

Production loses 6 points on a stranger (10 largest cities 14.5 → 20.7), mostly as under-forecast: the "other" side of
the city splits is a poor default. A model without the id loses only 1.1 points. The profile adds nothing for strangers
over plain no-id (17.8 vs 17.5) and costs 1.3 points on known cities.

**Decision (D-017):** keep `city_id` categorical; no embedding. Every forecast city is in training (the pipeline
retrains on all of them each run); the only strangers today are 67 cities too quiet to pass `min_train_base`, holding
0.007 % of the Azar forecast. Fixed: ids are the data's own codes and the model keeps its own category vocabulary
(unknown code → missing; predictions identical to v1.0, max diff 0); a few searched cities missing from `cities.csv`
(≤ 1 % of searches) are dropped with a warning instead of stopping the run. If cities were added between retrainings,
the fix would be a twin model without `city_id` for the codes outside the vocabulary (17.5 % instead of 21.6 % here).

## E12 — Business-oriented evaluation metrics (hold-out folds)

A fourth research review proposed a framework for seven candidate metrics (Demand Capture@K, YoY growth error, Peak Demand
Date Hit Rate@3, NDCG@K, total under-/over-forecasted searches, actual vs forecast growth). Checked on the hold-out
predictions (`scripts/metric_candidates.py`, `sdf evaluate`):

| Candidate | Check | Verdict |
|---|---|---|
| Under / over-forecasted searches | exactly (WAPE ∓ bias)/2: 5.8 % / 4.0 % | diagnostic |
| YoY growth error, actual vs forecast growth | ĝ − g = bias·(1 + g) exactly | diagnostic (growth table) |
| NDCG@10, Capture@10 of the city ranking | final 0.997 / 0.997, last-year × growth 0.997 / 0.998, multiplicative pickup 0.995 / 0.994 | dropped: no discrimination |
| Peak Hit Rate@3 (50 largest cities) | final 0.77, 8-week weekday profile 0.70, multiplicative pickup 0.67 | replaced |
| High-demand nights, threshold anchored before the origin (1.3 × 8-week median) | flags 11 % (Aban 1404) … 86 % (Farvardin 1404) of nights | rejected: measures the season |

Adopted (`evaluation.py`, hold-out, 3 folds):

| Model | WAPE | skill vs mult. pickup | under / over | level | shape | high nights recall / precision (λ = 1.3) |
|---|---|---|---|---|---|---|
| final | 9.8 % | +48 % | 5.8 / 4.0 % | 6.0 % | 8.3 % | 90 / 92 % |
| multiplicative pickup | 18.9 % | 0 | 7.6 / 11.3 % | 14.1 % | 14.2 % | 83 / 86 % |
| last year × growth | 25.6 % | −35 % | 19.5 / 6.1 % | 20.8 % | 13.9 % | 83 / 86 % |
| additive pickup | 34.9 % | −85 % | 4.5 / 30.5 % | 32.0 % | 17.5 % | 68 / 87 % |
| seasonal naive (same-weekday mean) | 46.0 % | −143 % | 5.8 / 40.2 % | 42.9 % | 16.8 % | 68 / 88 % |

High-demand nights are self-normalised (≥ λ × the city's mean night of the month, ŷ against its own mean), demand-
weighted, 50 largest cities; ≈ 20 % of nights qualify at λ = 1.3, 23 % at 1.2, 14 % at 1.5 (final 91/93 and 90/89).
Forecast vs actual growth over the same month last year: Azar 1403 −1.4 vs +0.1 %, Mehr 1404 +23.3 vs +26.5 %, Aban 1404
+35.8 vs +37.1 % (multiplicative pickup −7.4, +48.4, +29.6 %). The report's separate "weekday profile" benchmark is our
seasonal naive (mean of the last four same-weekday nights). No model change; evaluation only.

## E13 — What the target normalisation and the base weight are worth (tuning folds only)

The production model learns `r = R/base` with weight `base`, so its L1 loss is exactly `Σ|R − R̂|`, the WAPE
numerator. Two variants remove one piece each (`scripts/model_study.py unweighted raw_target`), same decision rule
as E9 (a candidate must be below the seed band on both numbers):

* `unweighted`: target `R/base`, unit weights; the loss becomes the mean absolute *relative* error, every row equal.
* `raw_target`: target `R` in searches, unit weights (`LightGBMForecaster(scaled=False)`); the same loss as production,
  but leaves hold counts instead of shares of a normal day.

| Variant | Dey | Esfand | Ordib. | Tir (war) | Shahr. | 5 folds | w/o Tir |
|---|---|---|---|---|---|---|---|
| production (`R/base`, weight `base`) | 13.0 | 18.5 | 14.5 | 33.7 | 17.2 | 19.27 | 16.12 |
| `R/base`, unit weights | 13.0 | 18.3 | 17.1 | 30.4 | 16.8 | 19.03 | 16.55 |
| raw `R`, unit weights | 13.5 | 17.0 | 17.2 | 29.7 | 17.4 | 19.01 | 16.68 |

Neither is a candidate: without the war fold both sit inside the seed band (15.92–16.70), behind production, mostly
through Ordibehesht; they are ahead on 5 folds only because of Tir, where the 28-day base was inflated by the exodus
spike and anything divided or weighted by it suffers (the reason the war window is excluded from training). The
evidence for the normalisation on normal months is therefore modest, smaller than the argument for it; the report says
so. Production unchanged. (Raw-target training is ~2× faster, as a side note.)

## Cube benchmark — what `SearchCube` and the tail sums save

`scripts/cube_benchmark.py` computes O, the last-7-day searches and the completion-curve numerator (56 past
check-ins × 31 horizons) for 24 origins two ways and asserts they are equal: filter + group-by on the 3.36 M-row long
table with Polars (44.9 ms per origin) vs `AsOfView` lookups (4.9 ms), 9× faster. Building the cube and its tail sums
takes 0.24 s and 58 MB (int32); the full snapshot table (44 features, 252 origins, 2.5 M rows) 5.5 s, i.e. less than the
direct route needs for those three quantities alone (≈ 11 s). Numbers land in `artifacts/cube_benchmark.json`, which
the report quotes.
