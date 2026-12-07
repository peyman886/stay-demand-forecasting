# CLAUDE.md

Forecast of search demand per (city, check-in night) for Azar 1404 from data up to 30 Aban 1404, scored by WAPE.
Python pipeline in `src/stay_demand_forecasting` (uv, polars, LightGBM); a Next.js static site in `web/` (pnpm)
that is the dashboard **and** the documentation: every chapter of `docs/guide/*.md` is a page at the site root.

## Hard rules

* The repository is public. Never commit the datasets (`/data/`, `*.csv` except `outputs/results.csv`), rows
  copied from them, or anything in `/task/` (task brief, job description, interview notes); the assignment forbids
  sharing them. Check `git status` before every commit, and never paste sample rows into docs.
* Never send the user's personal details (name, email) to any external service.
* Delete to the Recycle Bin, never permanently.

## Keep the site in sync with the code

The site at http://localhost:3000/ explains this code. **Any change to the code that changes what the site says
must update the site in the same change.** This includes: adding, removing or renaming a feature; changing a
feature's formula or a config value it uses; changing the model, its loss, calibration or intervals; adding an
EDA finding or a chart; changing the backtest folds or the final numbers.

What to update, by kind of change:

| Change | Update |
|---|---|
| Feature added / removed / renamed / formula changed | `docs/guide/04-features.md` (prose, example, name), `web/src/lib/featureInfo.ts`, `reporting/feature_explainer.py` (the worked example re-derives every feature and asserts it equals the builder output) |
| Model, loss, ensemble, calibration, intervals | `docs/guide/05-models.md`, `06-validation.md`, `07-results.md`, `08-forecast.md`, `12-questions.md`, the report template `reporting/templates/report.html.j2` |
| New EDA finding or chart | a chart component in `web/src/components/charts/`, its id in `FIGURE_IDS` (`web/src/components/Figure.tsx`), its title/caption/data in `web/src/lib/figures.ts`, a `{{figure:id}}` marker in the chapter that discusses it |
| New, removed or reordered chapter | the file in `docs/guide/NN-slug.md` and its line in `web/src/lib/sitemap.ts` (menu, home page, search, breadcrumbs and prev/next all read it) |
| Any number the forecast or the backtest produces | re-run, then fix every hard-coded number in `docs/guide/*.md`, `README.md` and `docs/process/*.md` (`grep` the old value) |

Then regenerate and check, in this order:

```powershell
uv run sdf all            # or only the steps that changed: sdf evaluate / sdf forecast / sdf export / sdf report
uv run pytest             # includes tests/test_docs_sync.py
uv run ruff format; uv run ruff check
pnpm --dir web exec tsc --noEmit; pnpm --dir web lint; pnpm --dir web build
```

`tests/test_docs_sync.py` fails when a model feature is missing from the features chapter or from
`featureInfo.ts`, when a chapter embeds an unregistered figure, when a `{{source:file#Name}}` marker points to
code that no longer exists, or when a chapter is missing from `sitemap.ts`. `sdf export` fails when the worked example of the features chapter no longer matches
what the feature builders compute. Numbers written in prose are not checked automatically: re-read the chapters
you touched against the regenerated JSON in `web/public/data/`.

Finally open the changed pages in the browser (light and dark theme, and a phone width) and look at them.

## Layout

* `src/stay_demand_forecasting/`: `cube.py` (SearchCube, AsOfView: raises `LeakageError` past the origin),
  `features.py` (one `FeatureBuilder` per production group), `candidate_features.py` (optional research groups,
  off by default), `eda.py` (EDA tables), `calendar.py`, `models/`, `backtest.py`,
  `calibration.py`, `explain.py` (SHAP), `recursive.py` (model study only), `quality.py` (data-quality audit,
  optional `SpikeCleaner`), `geo.py` (province/county by point-in-polygon, display names; never a model input),
  `runner.py` (steps `eda`, `backtest`, `evaluate`, `forecast`, `export`, `report`), `evaluation.py` (business view of the
  backtest: level vs shape error, high-demand nights, growth), `reporting/` (dashboard JSON, report,
  feature explainer). The report's charts are Persian SVG drawn by `reporting/charts_fa.py` on `svg.py`, at the
  width tiers of the design system at the top of the template's CSS.
* `configs/default.yaml`: every tunable value (windows, shrinkage, folds, model parameters);
  `configs/place_names_fa.yaml`: Persian province/county/place names and hand-checked city overrides.
* `assets/geo/`: geoBoundaries IRN ADM1/ADM2 (OpenStreetMap, ODbL 1.0). Committed on purpose (not data from the
  assignment); keep the attribution on every map that draws them (`MapCredit` in `web/src/components/charts/geo.tsx`)
  and in the README. Known boundary errors are fixed by shape id in `geo.BOUNDARY_FIXES`.
* `scripts/feature_study.py`, `scripts/model_study.py` and `scripts/cold_start_study.py` (cities the model never trained
  on): experiments on the tuning folds against a seed-noise band; a change is adopted only if it also holds on the
  hold-out (D-014 … D-017 in `docs/process/DECISIONS.md`). `scripts/cube_benchmark.py` times the cube against direct
  Polars queries; the report quotes its `artifacts/cube_benchmark.json` when present.
* `reporting/references.py`: the report's sources (DOI or page checked); the report numbers them in order of first
  `cite(...)`, and `docs/guide/13-glossary.md` lists the same links (checked by `tests/test_docs_sync.py`).
* `docs/guide/`: the chapters shown on the site (four sections, defined in `web/src/lib/sitemap.ts`); every chapter
  opens with a short "در یک نگاه" summary; `docs/process/`: progress log, decisions, experiments;
  `docs/research/`: the four deep-research requests and reports (background, not shown on the site).
* `web/`: Next.js 16 static export; data comes from `web/public/data/*.json` written by `sdf export`.
  Charts are ECharts through `components/EChart.tsx`; colours only from `lib/theme.ts` (`usePalette()`), so both
  themes work. Mixed Persian/Latin chart labels go through `isolate()` from `lib/format.ts`.
