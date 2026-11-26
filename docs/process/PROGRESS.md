# Progress Log

## Stage 1 — Understanding (done)

* Read the assignment, job description and three deep-research reports (pickup framing, leakage
  checklists, Iran calendar facts all agree; report-1 adds Jabama's post-war "shorter planning horizon"
  evidence; report-2 adds the as-of snapshot recipe and Thursday-closure regime notes).
* Hardware: Intel i7-9750H (6C/12T), 32 GB RAM, RTX 2080 Max-Q 8 GB (CUDA 12.9), ~700 GB free.
* Tooling: uv 0.13.5 (Python 3.12.15), Node 24, pnpm 12, gh (authenticated), Docker 29.

### Initial EDA numbers

| Item | Value |
|---|---|
| `search_data.csv` rows | 3,298,564 (no duplicates) |
| `evaluation.csv` rows | 65,411 (no overlap with search_data) |
| Cities / provinces | 321 / 7 |
| Lead range | 0 … 59 days (no post-check-in searches) |
| Share of searches at lead ≤ 0 / ≤ 7 / ≤ 14 / ≤ 30 | 10.9 % / 57.7 % / 74.9 % / 92.0 % |
| Observed share at cutoff — Azar 1402 / 1403 | 27.5 % / 29.8 % |
| Observed Azar 1404 so far (O) | 2,686,508 |
| Pace Azar 1404 vs 1403 at same cutoff | × 1.28 |
| Top-10 / top-20 / top-50 city share (last 12 m) | 61 % / 78 % / 94 % |
| Cities with no Azar-1404 searches yet | 82 (negligible history: 513 searches in 2 months) |

Province codes (reverse-geocoded from lat/long, majority vote):
149 Mazandaran, 754 Gilan, 490 Hormozgan, 987 Tehran, 289 Razavi Khorasan, 929 Alborz, 424 Isfahan.
Top cities: 1183 Tehran, 8978 Ramsar, 9356 Mashhad, 4995 Qeshm, 7339 Rasht, 9547 Hashtgerd, 2099 Kish.

## Stage 2 — Skeleton and pipeline (done)

* Package `stay_demand_forecasting` (src layout, uv), config in YAML, CLI `sdf`.
* `DataValidator`: 15 checks, all pass (no duplicates, lead ∈ [0, 59], files disjoint, eval inside Azar).
* `SearchCube` + `AsOfView`; 8 feature builders; `LabelBuilder`; `SnapshotStore`; `Backtester`.
* Tests: 18 passing, incl. `test_snapshot_features_invariant_to_future_data`.
* Snapshot store: 371 origins (every 2 days) → 3.69 M rows × 43 features in 11 s.

## Stage 3 — First backtest (in progress)

* First attempt (stride 2, 600 rounds, L1) was too slow: LightGBM L1 = 0.71 s/round on 3.4 M rows
  (L2/Huber 0.17 s/round). L1's leaf renewal by weighted median dominates.
* Tried XGBoost `reg:absoluteerror` on CUDA (RTX 2080): 0.37 s/round — ~2× faster but not worth a second
  boosting library. Removed (see D-009).
* New training config: origins every 3 days, drop rows with `base < 2` (30 % of rows, ~0 % of WAPE weight),
  lr 0.08 × 350 rounds → ~1–2.5 min per fold.
* Bug found: YoY baseline silently fell back to seasonal-naive in early folds because the last-year 28-day
  window partly predates the data. Fixed by matching only days that exist one year back.

## Stage 4 — Model selection and final run (done)

* Ablation (E3/E4) on 5 tuning folds → L1 + Tweedie ensemble, `city_id` categorical, war window excluded.
* Calibration of R̂ (median per-fold optimum on tuning folds) = 1.05.
* Intervals: quantile LightGBM under-covered (58–63 %) → replaced by Mondrian split-conformal (79–80 % LOFO).
* Final run (`uv run sdf all`, ~27 min): hold-out WAPE **9.8 %** (bias −1.8 %), 48 % below the best classical
  method; results.csv = 9,630 rows, Azar 1404 total ≈ 8.28 M. Reproduced bit-for-bit by a second run.
* Senior review of the output: triangulated against classical methods at the real cutoff (8.6–9.5 M), checked
  pace by horizon block and completion-curve drift; no evidence of systematic under-forecast (see E7).

## Stage 5 — Presentation (done)

* Report: RTL HTML + PDF (Vazirmatn embedded, LTR charts, hold-out-only breakdowns, error analysis, triangulation).
* Bugs found while reviewing renders: SVG text inheriting RTL, wrong hold-out shading (Polars join reordering),
  log-date series artificially dropping at the end (incomplete windows) — all fixed.
* Dashboard (Next.js static export): overview, 3D map, city explorer, EDA, model evaluation, docs with live
  source code. ECharts needs the real font family (not a CSS variable) to measure Persian text.

## Stage 6 — Second full review in a real browser (done)

* Clean re-run from an empty `artifacts/` (`uv run sdf all`); `ruff format` applied to 16 files that had
  never been formatted (lint was clean, formatting was not checked before).
* **Map basemap never rendered.** MapLibre 6 resolves its worker from `import.meta.url`; under Turbopack that
  points into `/_next/static/chunks`, so the worker 404'd ("Worker failed to load") and only the deck.gl
  outline was visible. Headless screenshots had hidden it. Fix: copy the worker to `public/vendor` on
  `dev`/`build` and `setWorkerUrl()`. Also: zoom fitted to the container, legend moved off the data (above the
  map on narrow screens, over the empty west on wide ones).
* **Report said "classical methods give 8.28–9.49 M"** — the minimum was our own model. Now the classical range
  (8.59–9.49 M) and the plausible range (final 8.28 M … 9.49 M) are separate template variables.
* Wrong/misleading details fixed: hold-out shading in the dashboard fold chart had zero width (markArea from
  a category to itself); final-model bars recoloured against the legend; P10–P90 legend swatch in ECharts'
  default blue and its tooltip showing only P10; city-size table sorted as strings (11–50, 51+, top 10);
  "Thursday peak is stronger in the northern provinces" contradicted the heatmap (strongest: Alborz 2.1×,
  Isfahan, Tehran; flattest: Hormozgan) ; "largest growth" list was really "first three by volume above +30 %".
* Persian typography made consistent: Persian digits in prose (dashboard and report), Jalali dates and Persian
  month names on every axis, full month names instead of "Aza 02" in report charts, log-axis ticks as 1/10/100.
* **The EDA page source was never committed**: `.gitignore` had a bare `data/` (meant for the datasets), which
  also matched `web/src/app/data/`. A fresh clone (and the submission ZIP, built with `git archive`) had no
  `/data` page. Anchored to `/data/`; the datasets stay ignored.
* Dashboard JSON stored WAPEs rounded to 4 decimals, so the browser rounded twice (0.08749 → 0.0875 → "8.8 %"
  while the report said 8.7 %); now 6 decimals. Report/PDF: legends no longer cover data, white paper in print.
* Result: the clean run reproduced `results.csv` and `forecast.parquet` bit for bit (same hashes); hold-out
  WAPE 9.8 %, Azar total 8,276,665. Production build (`pnpm --dir web build`) verified in the browser.
  Known cosmetic issue: on a plain static file server Next 16 requests segment prefetch files as
  `__next.map.__PAGE__.txt` while the export writes `__next.map/__PAGE__.txt`; the request 404s and the router
  falls back to `index.txt`, so navigation works (one extra request per page).

## Stage 7 — Dashboard and docs, complete edition (done)

* **Light and dark themes** ("Azar morning" / "Yalda night"), user choice or system, stored in localStorage and
  applied by an inline `<head>` script before first paint. Both five-hue series palettes pass the dataviz validator
  (CVD separation, chroma, 3:1 contrast) on their own chart surface; small coloured text uses darker variants.
  Charts read the theme through `usePalette()`, the map switches basemap (Dark Matter / Positron).
* **Every finding has its chart in the docs.** Charts became one component each (`web/src/components/charts/`),
  registered by id in `lib/figures.ts` with title, caption and data selector; a chapter embeds one with
  `{{figure:id}}`. 30 figures, numbered per chapter, linking to the same chart on the dashboard.
* New charts from data that was computed but never shown: ablation heatmap, per-fold calibration factors, conformal
  band widths (12 groups), fold timeline with the war window, backtest replay of all 12 folds (national daily
  forecast vs actual), pace per Azar day at equal horizon, validation checklist, triangulation, observed share
  per night, completion curves, weekday error, tiers and coverage as charts. Exported by `DashboardExporter`
  (`model.json`, `eda.json`) plus a 27 KB `index.json` for search.
* Interactive explainers: the as-of triangle with an origin slider (cells logged after the origin fade out; O/R
  split shown live), the pipeline and snapshot diagrams (SVG, theme-aware).
* Two new chapters: "داشبورد و گزارش" (how this site and the report are built) and a glossary; every chapter got
  a "in this chapter" index, reading time, and copy buttons on code.
* Dashboard features: quick search (Ctrl+K / "/") over cities, pages and chapters; map click → city; map colour by
  share already logged; city explorer province filter, sort, CSV download; in-page section menus.
* Found while verifying in the browser: mixed Persian/Latin chart labels rendered in the wrong order inside the
  LTR chart canvas ("L1 با LightGBM پایه: یک") → Unicode right-to-left isolates on labels and legends; the search
  dialog rendered under the page (sticky sidebar = own stacking context) → portal; RTL scroll boxes hid the start
  of LTR diagrams; heatmap without visualMap on the hidden layer. Docs text that contradicted the code was fixed
  (chapter 2 said the war days were not removed; they are excluded from training).
* Claims added to captions were checked against the data first (e.g. final model beats the best classical method
  in all 12 folds; bias < 8 % in 9 of 12; Hormozgan 44 % vs Mazandaran 27 % logged by the cutoff).

## Stage 8 — Feature engineering chapter, calendar fix, site-sync rule (done, 2026-11-22)

* **Features chapter rewritten from scratch** for a first-time reader: the four dates (check-in, log date,
  origin, lead), O + R, the booking curve and where "pickup" comes from, snapshots and leakage, `base` and the
  `_rel` naming, then every feature group with what it measures, why it is named so, its formula and its value in
  one real row (Ramsar, Thursday 6 Azar 1404 seen from 30 Aban). Completion curve, hierarchical shrinkage
  (restaurant-review analogy, weighted-average form, Beta-Binomial posterior mean = Empirical Bayes) and the
  day-of-week adjustment are derived step by step. The old text said Thursday check-ins are planned earlier; the
  data says the opposite (national adjustment 0.85 at h = 6) and the chapter now says so.
* **17 new figures** (timeline of the obs windows, booking curve, curves before/after shrinkage for three city
  sizes, shrinkage weight of every city, weekday adjustment, same-weekday additive pickup, calendar strip of Azar,
  worked-example tables per group, simple estimates vs the final forecast, all features in one table), fed by
  `features.json` from `reporting/feature_explainer.py`, which recomputes every model feature of the example row
  with plain arithmetic and **asserts** it equals the `SnapshotBuilder` output (and that no feature is left
  unexplained).
* **Bug found while documenting `days_to_holiday`**: `IranCalendar` loaded holidays only for the Gregorian years of
  the data span, so for Azar nights after 3 Azar the next holiday (13 Dey 1404 = 3 Jan 2026) was invisible and the
  feature was capped at 45, while training rows had correct values (train/serve skew on the 3rd most important
  feature). Fixed (±1 year), regression test added. Backtest unaffected (all fold nights precede the cutoff); only
  the forecast changed: Azar total 8,276,665 → 8,448,923 (+2.1 %, mostly late Azar), YoY +17.5 % → +19.9 %.
  Numbers in README, results chapter, Q&A and EXPERIMENTS updated; report regenerated.
* **Site-sync rule**: `CLAUDE.md` lists what to update for each kind of code change; `tests/test_docs_sync.py`
  fails when a model feature is missing from the chapter or `featureInfo.ts`, when a chapter embeds an
  unregistered figure, or when a source marker points to missing code.
* Docs renderer: inline HTML (`<bdi>`) was silently dropped by remark-rehype — enabled for our own markdown, so
  the ~70 bidi isolates in the chapters work again; inline KaTeX is isolated left-to-right. Code blocks in the
  light theme use the light Shiki colours.

## Stage 9 — Every chapter rewritten, a clear site structure (done, 2026-11-22)

* **Structure.** The site is now four sections plus home, defined once in `web/src/lib/sitemap.ts`:
  Azar 1404 forecast (forecast chapter, map, cities) · Method, step by step (seven numbered chapters) ·
  Engineering (architecture, run, this site) · Reference (interview Q&A, glossary). The side menu, the home page's
  map of the site, quick search, every chapter's breadcrumb and the previous/next links read from it; a test checks
  that each `docs/guide` file appears there exactly once. Chapter pages got a sticky on-page outline (wide screens)
  or a collapsible one (phones), a lead paragraph and a "در یک نگاه" summary; phones get a menu button instead of a
  sideways-scrolling strip. The home page keeps the headline, the four steps and the Azar chart and replaces the
  stack of charts with a map of the site; those charts moved to the new forecast chapter.
* **Chapters.** Data and EDA split into two chapters; the Azar forecast analysis (previously split between home and
  results) is its own chapter. Every chapter rewritten for a first-time reader, with examples (WAPE vs MAPE toy
  table, a real data row, median vs mean under L1, a conformal band computed by hand) and "what it changed in the
  model" for every EDA finding. Interview Q&A: one-minute pitch and 24 collapsible questions. Glossary extended.
* **New figures:** full demand history with the forecast (zoomable), the search cube, model flow, schematic tree and
  boosting, random split vs rolling origin, run steps, top-cities table.
* Province growth and logged shares in the docs and on the map page now match the corrected forecast; the map page
  computes them from the data instead of hard-coding them.

## Stage 10 — Research review: evaluation, sparsity and 28 more features (done, 2026-11-23)

* **Tag `v1.0`** marks the solution before this stage (pushed).
* **Evaluation.** Hold-out error by province, five city-size tiers and check-in day type (official holiday, the day
  before one, Thursday, Friday, workday; over all 12 folds since the hold-out has one holiday), each city's share of the
  absolute error with the cumulative curve, and TreeSHAP (`explain.py`, LightGBM `pred_contrib`) of the hold-out fold
  models on their own test rows, base-weighted, overall and per horizon bucket, plus dependence samples. Findings:
  Mazandaran + Gilan carry 62 % of the error; four western-Mazandaran coast cities are each ~10 % under-forecast;
  holidays are not a weak spot (13.7 % vs 29.8 % for multiplicative pickup); `pickup_rem_rel` has 57 % of gain but
  25 % of SHAP, falling from 31 % (h 1–7) to 21 % (h 22–31) while level, season and calendar rise.
* **EDA: sparsity and zero inflation.** 29.7 % of (city, night) cells and 76 % of cube cells are zero, almost all in
  cities holding < 1 % of volume; zero shares exceed Poisson (even with a seasonal mean) but match a negative binomial
  with the observed mean and variance → over-dispersion, not zero inflation; no hurdle model needed. Side finding:
  61 cities have demand on a single night (2025-01-11, ~2 searches each), a sweep.
* **Feature study (E8).** 28 features in 8 optional groups (`features.extra_groups`), all through `AsOfView`, covered
  by the future-noise leakage test and by the worked-example check when switched on. `scripts/feature_study.py`:
  screening on 5 tuning folds, a seed-noise floor, confirmation on 9 tuning folds, then one hold-out run. Together the
  groups cut tuning WAPE 18.2 % → 17.1 % but hold-out went 9.8 % → 10.2 %; the final model stays at 44 features
  (D-014). `results.csv` is unchanged from v1.0; the v1.1 run is kept in `artifacts/runs/v1.1/`.
* Site: new EDA section (three charts), results chapter sections for province, size, day type, city errors and SHAP
  (eight charts), the features chapter documents the eight groups and the study; report and interview Q&A updated.

## Stage 11 — Modeling alternatives (done, 2026-11-23)

* `scripts/model_study.py` (E9): 23 trained variants on the 5 screening folds against the production seed-noise band,
  candidates confirmed on 9 tuning folds, hold-out as veto (`--folds holdout`, calibrated with the variant's own
  tuning k). New code, all optional: `LightGBMForecaster(target=total|next_day, weight_fn, log_target)`,
  `HorizonBucketForecaster`, `recursive.py` (`RollingCube`, `RecursiveForecaster`, next-day labels via
  `SearchCube.logged_at`), `CompletionCurveFeatures(parent="cluster")`, `HorizonScaleCalibrator`.
* Results: target y and curve clusters within noise; origin strides 1–7 within noise (3 kept); weights, a 180-day
  window, 31 leaves and no sampling worse; objectives and other hyperparameters within noise; per-horizon calibration
  worse than one k (leave-one-fold-out); recursive much better in three months but collapses on Dey 1403 (46 %) by
  error accumulation; one model per horizon bucket passed screening and 9-fold confirmation (17.3 % vs 17.9 %) but was
  vetoed by the hold-out (10.1 % vs 9.8 %). No change to the production model (D-015).
* Site: models chapter section with three new charts (variants vs the seed band, recursive day-by-day ratio, stride
  curve); report and interview Q&A updated.

## Stage 12 — Data-quality audit, polygon geography, maps (done, 2026-11-23)

* **Audit (`quality.py`, `DataQualityAuditor`):** eleven checks beyond the schema validator, each with a value and a
  detail table: no missing log day; searches stop at lead 59 (geometric decay ×0.928 per day; ≈ 3.3 M searches,
  1.1 %, lie beyond the cut-off, the same definition in history and evaluation); 2 single rows above 5× the 99.99th
  percentile; 33 bot-like single-city spike days vs 114 event spikes (June 2025); 5 platform-wide drops on complete
  log days (two Yalda nights, the eve of one, the start of the war, 2025-09-06 outage-like); 11 cities active only
  from mid-2024 (mostly around Tehran); 82 cities without an Azar search by the cutoff; coordinates inside Iran's
  bounding box, none duplicated. Cleaning the spikes was measured and rejected (E10).
* **Geography (`geo.py`):** point-in-polygon with NumPy ray casting against geoBoundaries ADM1/ADM2 (ODbL); names from
  the nearest GeoNames town in the same county (≤ 15 km) or the county; flags for cities outside their code's
  province. 316 of 321 agree; 1307 and 6418 lie 1.6 and 2.8 km across a border; 5270 (Gilan code, near Amol), 8503
  (Isfahan code, Azarshahr in East Azerbaijan) and 1572 (Razavi code, Tehran's default coordinates 35.6892, 51.389)
  are wrong in the data. The polygon in the county file east of Tehran labelled "Paveh" is Pardis (fixed by id).
* **EDA (`analysis.geography`):** a demand map of Iran (circle per city, colour = early share / growth / hold-out
  error), one map per province with county outlines (Tehran and Alborz together), early share vs distance to Tehran
  (Spearman 0.73 over the 39 cities with > 500 k searches a year), a province table (Caspian provinces 54 % of
  searches, Hormozgan 45 % early vs Alborz 16 %, growth +7 to +9 % in the north, −12 to −16 % in Isfahan and Alborz).
* Site: data chapter (audit table, lead-tail, spikes, mapping map, flagged-city table), EDA chapter section 9 (three
  maps and the scatter); maps are ECharts `geo` with the boundary layers exported to `eda.json` (simplified,
  ≈ 990 KB in all). Tests: `tests/test_geo_and_quality.py` (toy polygons, real boundaries for four known places,
  spike classification, spike cleaning, lead-tail fit).

## Stage 13 — City identity and new cities (done, 2026-11-23)

* Reviewed `StaticCityFeatures` for robustness. Fixed: `city_id` and `province` are now the data's codes (were row
  positions, which shift when a city is added) and `LightGBMForecaster` keeps its own category vocabulary (codes →
  0 … n−1, unknown → missing, so no LightGBM "sparse values" warning); predictions are bit-identical to v1.0. A city
  searched but missing from `cities.csv` no longer stops the run: up to 1 % of searches such cities are dropped with a
  warning (`data.UNKNOWN_CITY_MAX_SHARE`), more still fails validation.
* E11: five encodings on the screening folds (no id, id as a number, stronger categorical regularisation, a hand-made
  9-number city profile embedding instead of / next to the id) and a leave-cities-out test of cities the model never
  trained on (`scripts/cold_start_study.py`). The categorical id stays; no embedding (D-017). New optional feature
  group `city_profile` (off), covered by the leakage test and the worked-example check.
* Tests: `tests/test_new_city.py` (validator tolerance, the pipeline dropping unknown cities, unseen id = missing id,
  a city without history). Site: features chapter section with two charts (encodings vs the seed band, known vs
  stranger city); report, interview Q&A, README updated. `results.csv` unchanged.

## Stage 14 — Business-oriented evaluation (done, 2026-11-23)

* Reviewed the fourth research report (business metrics) against the project: four of its seven candidates are exact
  functions of WAPE and bias; its ranking metrics and Peak Hit@3 were measured and do not separate models; its
  high-demand threshold (anchored before the origin) was replaced by one relative to the month itself; its
  weekday-profile benchmark already exists as seasonal naive. Adopted its level/shape split.
* `evaluation.py` (`BusinessEvaluator`, `level_shape`, `high_demand`, `growth`) and the step `sdf evaluate`;
  `scripts/metric_candidates.py` reproduces the checks behind the dropped candidates; `tests/test_evaluation.py`.
* Site: validation chapter (metric table, which business metrics and why), results chapter section "از دید تیم
  قیمت‌گذاری" with two charts and the growth table; report section; interview Q&A; run-steps diagram. Numbers in E12.

## Stage 15 — Report completeness and final review (done, 2026-11-24)

* Report: a full section on the target normalisation (`r = R/base`, weight `base`, why the L1 loss equals the WAPE
  numerator, what the division changes and what the weight prevents, the Tweedie case `Σ base^(p−1) d_p(R, R̂)`, the
  way back to searches, a worked example) backed by E13; a section on `SearchCube`, tail sums and `AsOfView` with
  measured gains (`scripts/cube_benchmark.py`: 9× faster than direct Polars queries for the same quantities, checked
  equal; the whole snapshot table in 5.5 s); the leakage section rewritten as a taxonomy with the guard and the test
  for each kind; 36 scientific and industry sources (`reporting/references.py`, every DOI checked on Crossref),
  numbered in order of first citation and listed at the end. The same sources close the glossary page.
* Final review of every stage (`docs/process/REVIEW.md`): fixed the stale submission ZIP, the missing `evaluate` step in
  the report's commands, a pip route for `requirements.txt` (tested in a fresh venv), small doc staleness;
  answered or accepted the rest. `markupsafe` is now a direct dependency (the report imports it).
* `results.csv` unchanged.

## Stage 16 — Structure review (done, 2026-11-25)

* Reviewed the layout end to end. The package's import graph has no cycles and runs one way (cube, calendar, config →
  features → models → backtest → pipeline → runner → cli; `reporting/` on top), every module has one job, tests mirror
  the modules, and `web/` has no unused files. A deeper split into subpackages would only move files around.
* Two changes: the nine optional research feature groups moved out of `features.py` into `candidate_features.py`, so
  `features.py` holds only what the production model uses (`_broadcast` / `_ratio` became the shared `broadcast` /
  `safe_ratio`); `analysis.py` is now `eda.py`, named after the step it serves. Pure moves: 74 tests pass, `sdf eda`,
  `forecast`, `export` and `report` re-ran and `results.csv` is byte-identical.

## Stage 17 — Formulas in the technical report drawn as MathML (done, 2026-11-26)

* The second report (PR #5, `report_v2`) was set aside: the first report reads better. Its work is kept in a git stash
  and on the `report-v2` branch, not on main.
* Formulas in `report.html.j2` were plain text: inline ones wrapped across lines and, inside Persian text, could come out
  in the wrong order; sums showed their limits as small subscripts; hats were combining characters. Every formula is
  now LaTeX between `\( … \)` or `\[ … \]` in the template, and `report.render_math` turns it into MathML
  (`latex2mathml`, new dependency), which Edge draws natively in the HTML and the PDF: real hats, limits under Σ,
  fractions, always left to right and never split. Two fixes on top: o′ keeps its prime beside the letter, and a
  parenthesis around an inline formula stays on its line. Display formulas are slightly smaller in print so the widest
  one fits A4. `tests/test_report_math.py` covers the conversion; numbers and text are unchanged.

## Stage 18 — Technical report made easier to read (done, 2026-11-26)

* Long paragraphs of `report.html.j2` became lists or tables where the content is a list: the data-quality findings
  (finding, size, what it is, effect on the model), the cube benchmark timings, the cities whose point falls outside
  their code's province, the E11 city-identity results (5-fold WAPE, seen vs never-seen city), the E8/E9 variants, the
  E13 and pricing-metric findings, the calendar notes. No sentence or number was dropped: a word and number diff of the
  rendered text against the previous report shows only the Gregorian dates and the two replaced charts gone.
* New charts, the report's own matplotlib versions of site figures: every check-in night with the forecast (in place
  of the Azar-only pace chart), zero nights per city against Poisson and negative binomial (next to the sparsity
  findings), pace per Azar night this year vs last year (next to the triangulation, which quotes its three groups), and
  a map of the forecast per city (area = searches, colour = change vs Azar 1403) on geoBoundaries ADM1 with the
  OpenStreetMap / ODbL credit. The weekday chart became the weekday × province table. `pace_by_h` moved from the
  dashboard exporter into `ResultBundle` so both read the same table (`eda.json` byte-identical).
* Every date the reader sees is Jalali (`date_fa`, `jalali_dates` for `validation.md`; Jalali month ticks and days on
  the chart axes). Key numbers in tables are bold (best model per column, largest error share, weekly peak). Formulas
  are sized in em, like the text around them. A note at the top points readers to the dashboard for the full write-up.
* On a phone, wide tables scroll inside their own box, so the page itself is never wider than the screen (it was
  727 px); table headers that mix Persian and Latin words keep their right-to-left order.
* `results.csv` unchanged; 77 tests pass.

## Stage 19 — The report in Persian with its own charts and one design system (done, 2026-11-26)

* `outputs/report_fa.html` / `.pdf`: the same template and text as `report.html`, with every chart redrawn in Persian
  as SVG (`reporting/charts_fa.py` on a small toolkit, `reporting/svg.py`): Persian labels and digits, the page's own
  font, month axes that name each Jalali year once, a bidi-safe layout of mixed Persian/Latin labels. Every element of
  the matplotlib charts is kept (series, annotations, axis titles, legends, the map's ODbL credit).
* A design system for the edition, after a review of report and figure typesetting practice (journal artwork guides:
  figure text set at final size, consistent across figures, within ~2 pt inside one; caption under the figure, a step
  smaller than the body; 45–90 characters a line; tabular numbers on hairline rules): a 760 px column (~88 Persian
  characters a line, measured), body 16 / 1.95, tables 14, captions 13.5, chart text 12–14.5; four figure widths
  chosen per chart by its density (760 / 600 / 480 / 364), the caption as wide as the figure; one spacing scale. All
  sizes are relative, so the PDF, printed from the same page on a 174 mm A4 column with Persian page numbers, keeps the
  screen's proportions (28 pages).
* Visual QA with Playwright on the installed Edge: three rounds of real-scale screenshots of the whole page plus DOM
  measurements (rendered vs designed chart width, every font size, characters per line, overlapping or clipped text
  in each chart, table overflow); fixed an axis title running past its chart, the map key touching the credit line,
  tight heatmap rows, slanted month labels too close at the end of a series, test names breaking mid-word, and the
  phone rule leaking into print. Phone width: the page never scrolls sideways; charts and wide tables scroll in place.
* Both editions: slogan-like or colloquial sentences rewritten in plain technical Persian with the same meaning
  (e.g. the leakage rule, "WAPE rewards", "the language of the pricing team").
* The Persian edition then replaced the first report: `outputs/report.html` / `.pdf` are now this edition, the
  matplotlib charts (`reporting/charts.py`) and the matplotlib dependency are gone.
* `results.csv` unchanged; 53 test functions pass.
