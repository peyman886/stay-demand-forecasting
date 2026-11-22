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
