# Design Decisions (ADR-lite)

Each entry: context → decision → consequence. Newest last.

## D-001 — Frame the task as pickup nowcasting, not plain time series
* **Context:** for every Azar check-in part of the target (`O`) is already logged; the share observed
  falls from ~89 % (h = 1) to ~9 % (h = 30).
* **Decision:** model `y = O + R` and forecast only `R`; `O` is added back exactly.
* **Consequence:** predictions are always `≥ O`; error concentrates on late-Azar check-ins.

## D-002 — Dense NumPy cube + `AsOfView` as the single feature-data access path
* **Context:** every feature is "a sum of searches over some lead window, as of an origin".
* **Decision:** build `cube[city, checkin, lead]` once; features read it only through `AsOfView(origin)`.
* **Consequence:** features for one origin are a few array slices (fast), and leakage is impossible by
  construction (tested).

## D-003 — Scale-free target with volume weights (weighted L1)
* **Context:** WAPE = Σ|R − R̂| / Σy; city volumes differ by 4–5 orders of magnitude.
* **Decision:** LightGBM learns `r = R / base` with weight `base` and L1 loss
  (`base` = city level, as-of). Then `Σ base·|r − r̂| = Σ|R − R̂|` → the training loss *is* the WAPE numerator.
* **Consequence:** one global model shares structure across cities; optimum is the conditional median,
  which is what WAPE rewards.

## D-004 — Submit at city level (no clustering)
* **Context:** WAPE on clusters is mechanically lower (errors cancel) and the assignment penalises
  excessive aggregation. The bottom ~220 cities hold < 2 % of volume.
* **Decision:** `cluster_code = city_code`. Cross-city information is shared *inside* the model
  (global model, province/national features, shrinkage of completion curves).
* **Consequence:** no `clusters.csv`; the report quantifies how little tail-clustering would change WAPE.

## D-005 — Holidays from `holidays` (python-holidays, IR calendar)
* **Context:** lunar holidays move ~11 days/year and Iran's official dates can differ from Umm-al-Qura.
* **Decision:** use python-holidays `IR` (explicit official dates), assert anchors
  (2023-12-17, 2024-12-05, 2025-11-24 = martyrdom of Fatima). Only the published calendar is used.
* **Consequence:** ad-hoc closures (pollution, energy) are *not* features — they are unknown at the origin.

## D-006 — LightGBM on CPU, no deep learning
* **Context:** ~321 cities × ~750 days; GPU (RTX 2080 Max-Q) available.
* **Decision:** gradient boosting on CPU (training takes seconds to minutes); no DL model.
* **Consequence:** simpler, reproducible on any reviewer machine; DL is listed as future work.

## D-007 — uv for Python, pnpm for the web app
* **Decision:** `uv` (fast resolver, lockfile, manages Python 3.12) and `pnpm` (fast, strict).
  `requirements.txt` is exported from the lock for the assignment.

## D-009 — Keep exact L1 in LightGBM; make it affordable with less redundant data
* **Context:** L1 is 4× slower than L2 in LightGBM; XGBoost-CUDA L1 is ~2× faster than LightGBM-CPU.
* **Decision:** keep LightGBM L1 (loss = WAPE numerator) and cut cost instead: origins every 3 days (adjacent
  origins are near-duplicates) and skip training rows of near-silent cities (`base < 2`).
* **Consequence:** one boosting library, ~20 min full backtest on a laptop CPU, GPU not required.

## D-010 — Equal-weight L1 + Tweedie ensemble, city id categorical
* **Context:** E3/E4 ablation on 5 tuning folds (see EXPERIMENTS.md).
* **Decision:** average one L1 and one Tweedie (p = 1.3) LightGBM; add `city_id` as categorical.
* **Consequence:** best on normal months (16.1 % vs 17.5 % default on 4 non-war folds), lowest worst fold;
  no ensemble weights are fitted, so nothing extra can overfit the validation folds.

## D-011 — Exclude the June-2025 war window from training
* **Context:** the Tir-1404 fold (origin mid-war) was the single worst fold for every method.
* **Decision:** drop training rows whose origin or check-in is in 2025-06-12 … 2025-07-05.
* **Consequence:** Tir fold 62 % → 34 %; neutral elsewhere. Uses only facts known before the cutoff.

## D-012 — Calibrate R̂ with the median per-fold optimal scale (tuning folds only)
* **Context:** consistent mild under-forecast in a market growing ~30 % per year.
* **Decision:** `ŷ = O + k·R̂`, `k` = median over tuning folds of the WAPE-optimal factor.
* **Consequence:** hold-out stays out-of-sample; reported tuning numbers for the calibrated model are in-sample.

## D-008 — No Docker
* **Context:** pure Python pipeline + static web export; no services, no database.
* **Decision:** skip Docker; `uv sync` reproduces the environment exactly.

## D-013 — Conformal intervals instead of quantile models
* **Context:** quantile LightGBM bands covered only 58–63 % (nominal 80 %) on hold-out folds.
* **Decision:** Mondrian split-conformal band from out-of-sample backtest residuals (horizon × city size).
* **Consequence:** ~80 % coverage measured leave-one-fold-out; two models fewer; ~20 min faster runs.

## D-014 — Research-review features stay optional; the hold-out is a veto on changes
* **Context:** 28 features in 8 groups proposed by the research reports (E8) lowered tuning WAPE by ~1 pt
  (7 of 9 folds better) but raised hold-out WAPE from 9.8 % to 10.2 % (seed noise ≈ 0.3–0.8 pt).
* **Decision:** the final model keeps the 44 v1.0 features. The groups remain in `features.py`, switched on by name in
  `features.extra_groups`; `scripts/feature_study.py` re-measures them.
* **Consequence:** a change is adopted only if its tuning gain also holds on the untouched hold-out; the hold-out is
  never used to choose between variants. `results.csv` and every published number are unchanged from v1.0.

## D-015 — Keep the direct, single-model, remaining-pickup design (E9)
* **Context:** 23 trained variants were screened against the production model's seed-noise band: target y instead of R,
  recursive (one-day model rolled forward), one model per horizon bucket, curve-shape clusters, origin strides 1–7,
  sample weights, training window, objectives, hyperparameters; plus three post-hoc checks (per-horizon calibration,
  per-horizon pickup blend, top-down national scaling).
* **Decision:** no change. Only "one model per horizon bucket" passed screening and the 9-fold confirmation
  (17.3 % vs 17.9 % tuning) and it was vetoed by the hold-out (10.1 % vs 9.8 %). Recursive forecasting is much better in
  three months but collapses in one (Dey 1403: 46 % vs 13 %) through error accumulation, which a pricing input cannot
  afford.
* **Consequence:** the variants stay runnable (`scripts/model_study.py`, `recursive.py`, `HorizonBucketForecaster`,
  `features.curve_parent`) for re-testing after the next regime shift.

## D-016 — Place cities with boundary polygons; keep the raw searches (data-quality audit)
* **Context:** names and provinces came from the nearest GeoNames town, which can lie across a border or a strait, and
  nothing checked whether a city's coordinates agree with its province code. The audit also found bot-like spikes
  (E10), a lead cut-off at 59 days, platform-wide drops and late-activating cities.
* **Decision:** province and county by point-in-polygon against geoBoundaries IRN ADM1/ADM2 (OpenStreetMap, ODbL 1.0,
  committed in `assets/geo/` with attribution); each province code is named by a volume-weighted vote; the display
  name is the nearest GeoNames town inside the same county within 15 km, otherwise the county; five hand-checked
  overrides. One boundary error is fixed by shape id (`BOUNDARY_FIXES`, "Paveh" → Pardis), and seams between features
  merged into one province are not counted as border. Cities whose point falls in another province are flagged
  (2 within 10 km of the border, 3 further, 0.05 % of volume) and keep their data province code. The raw searches are
  kept: cleaning the 33 spike days made the model worse (E10); `data.clean_spikes` stays as an option.
* **Consequence:** names, provinces and the map views are presentation only; the model, its features (raw
  coordinates, province code) and `results.csv` are unchanged.

## D-017 — Keep `city_id` categorical; no city or province embedding (E11)
* **Context:** the question was whether `StaticCityFeatures` survive a new city and whether an embedding of cities or
  provinces would be better than the categorical id. Five encodings were screened and a leave-cities-out test
  measured the error on cities the model never trained on.
* **Decision:** keep `province` and `city_id` as LightGBM categoricals, now as the data's own codes with the vocabulary
  kept inside `LightGBMForecaster` (unknown code → missing); no embedding. A hand-made behaviour embedding was worse
  as a replacement (21.1 % vs 19.3 %) and as an addition (20.2 %); for strangers a model without the id does as well
  (17.5 % vs 17.8 %). A learned (neural) embedding is not built: a never-seen city has no learned vector, so its
  benefit for new cities reduces to metadata and behaviour, which the profile already tested; it would need its own
  per-fold training to stay leak-free; and the categorical split already orders cities by their gradients at every
  node. Seven provinces need no embedding.
* **Consequence:** unseen cities are forecast without errors but with a weak default (−15 % bias in the test). The
  pipeline retrains on every city at every run, so this does not occur in the deliverable (67 silent cities, 0.007 %
  of the forecast). A deployment that adds cities between retrainings should route codes outside the model's
  vocabulary to a twin model trained without `city_id`.

## D-018 — Business evaluation: level vs shape error and high-demand nights (E12)
* **Context:** WAPE alone does not say whether the error sits in a city's monthly level (the base price) or in how
  demand is spread over the nights (the nightly multipliers). Seven candidate business metrics were proposed.
* **Decision:** report three groups. Accuracy: WAPE, bias, skill vs multiplicative pickup, interval coverage.
  Business: level and shape error; recall and precision of high-demand nights (≥ 1.3 × the city's mean night of the
  month, self-normalised, demand-weighted, 50 largest cities). Diagnostics: the existing slices plus under/over and
  forecast vs actual growth. Dropped: NDCG@K and Capture@K (0.995–0.997 for every serious model), Peak Hit Rate@3
  (a weekday profile reaches 0.70 vs 0.77), a threshold anchored before the origin (flags 11–86 % of nights by season).
* **Consequence:** a new step `sdf evaluate` (seconds, reads the backtest predictions); results chapter, validation
  chapter, report and interview Q&A carry the numbers. The model and `results.csv` are unchanged.
