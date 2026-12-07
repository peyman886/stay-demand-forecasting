# Stay demand forecasting — Azar 1404

Nowcasting search demand for every (city, check-in date) of **Azar 1404** (2025-11-22 → 2025-12-21)
with data logged up to **Aban 30, 1404** (2025-11-21). Take-home assignment for the Pricing & Data Science
team at Jabama.

> The datasets and the assignment text are **not** in this repository (sharing them is prohibited); the
> background research is in `docs/research/`.
> Put `search_data.csv`, `evaluation.csv` and `cities.csv` in `data/raw/` (or pass `--data-dir`).

## Results

Rolling-origin backtest (12 monthly folds; decisions on 9 tuning folds, 3 untouched hold-out folds):

| Model | Tuning WAPE | **Hold-out WAPE** | Hold-out bias |
|---|---|---|---|
| Observed only (O) | 67.5 % | 69.6 % | −69.6 % |
| Seasonal naive | 52.2 % | 46.0 % | +34.5 % |
| Additive pickup | 40.6 % | 34.9 % | +26.0 % |
| Last year × growth | 40.0 % | 25.6 % | −13.4 % |
| Multiplicative pickup | 27.0 % | 18.9 % | +3.7 % |
| LightGBM ensemble (L1 + Tweedie) | 17.9 % | 10.4 % | −5.0 % |
| **Ensemble + calibration (final)** | 18.2 %¹ | **9.8 %** | **−1.8 %** |

¹ the calibration factor is fitted on the tuning folds, so this number is in-sample; hold-out is out-of-sample.

* Hold-out per fold: Azar 1403 12.1 %, Mehr 1404 10.2 %, Aban 1404 7.6 %; 48 % lower error than the best
  classical method; better at every horizon (4.9 % for days 1–7 … 12.6 % for days 22–31).
* P10–P90 intervals (Mondrian split-conformal): 79–80 % leave-one-fold-out coverage on the hold-out folds.
* **Azar 1404 forecast: ≈ 8.45 M searches** (+20 % vs Azar 1403), 32 % of it already logged by Aban 30;
  classical methods give 8.6–9.5 M at the same cutoff (see `docs/process/EXPERIMENTS.md`, E7).
* Submitted at city level (`cluster_code = city_code`): pooling the ~220 smallest cities into province
  clusters would lower hold-out WAPE only from 9.8 % to 9.6 % — the gain from aggregation is mechanical.

## The idea in one picture

For a check-in date `t`, searches arrive 0–59 days in advance. Standing on Aban 30 (origin `τ`), part of the
answer is already known:

```
y(c, t) = O(c, t, τ)            +  R(c, t, τ)
          logged by Aban 30         still to come → the only thing we forecast
          (= evaluation.csv)
```

For 1 Azar ~89 % of the demand is already on the books; for 30 Azar only ~9 %. This is the
booking-curve / pickup structure from hotel revenue management (and chain-ladder / nowcasting elsewhere),
so the model learns `R` from simulated *as-of snapshots* of the past.

* **Model** — equal-weight average of two global LightGBMs (L1 and Tweedie) over all cities and horizons,
  target `R / base` with weight `base` (for L1 the training loss *is* the WAPE numerator), `city_id`
  categorical, the June-2025 war window excluded from training, then a scale calibration of `R̂` fitted on
  tuning folds only.
* **Baselines** — observed-only, seasonal naive, last-year × growth, additive and multiplicative pickup.
* **Validation** — 12 monthly rolling-origin folds that replay "stand on the last day of month m−1, forecast
  month m"; 9 tuning folds, 3 untouched hold-out folds (Azar 1403, Mehr 1404, Aban 1404).
* **Leakage** — every feature is read through `AsOfView`, which raises on any read of searches logged after the
  origin; a unit test proves features are invariant to arbitrary changes of future data.
* **Aggregation** — forecasts are submitted per city (`cluster_code = city_code`, no `clusters.csv`);
  information is shared across cities *inside* the model instead.
* **Feature study (E8)** — 28 more features in 8 groups from the research reviews (holiday-as-weekend, Hijri
  alignment, city pace, log-date activity, distances, chain-ladder curve drift, …) are implemented as optional groups
  (`features.extra_groups`) and measured by `scripts/feature_study.py` against a seed-noise floor. Together they cut
  tuning WAPE 18.2 % → 17.1 % but did not improve the hold-out (9.8 % → 10.2 %), so the final model keeps its 44
  features and the groups stay off.
* **Model study (E9)** — 23 trained alternatives against the seed-noise floor (`scripts/model_study.py`): target `y`
  instead of `R`, recursive one-day-ahead forecasting rolled through a copy of the cube (`recursive.py`), one model per
  horizon bucket, curve-shape clusters, origin strides 1–7 days, weights, objectives, hyperparameters; plus per-horizon
  calibration. Only per-bucket models beat the tuning folds (17.3 % vs 17.9 %) and they were vetoed by the hold-out
  (10.1 % vs 9.8 %); recursion collapses on one month (error accumulation). The production model is unchanged.
* **City identity (E11)** — `province` and `city_id` are LightGBM categoricals (set splits; as plain numbers the
  error rises 19.3 % → 19.9 %), keyed by the data's own codes with the vocabulary kept inside the model, so a city the
  model never trained on is forecast without errors. A leave-cities-out test shows such a stranger is forecast worse
  than with a model without the id (21.6 % vs 17.5 %); a hand-made behaviour embedding per city (weekend, holidays,
  seasons, booking lead, volatility, size) was worse than the id for known cities and no better for strangers, so the
  id stays and no embedding was added. Every forecast city is in training (each run retrains).
* **Business view (E12)** — WAPE split into a city's monthly *level* error (the base price) and the *shape* error
  over its nights (the nightly multipliers): 6.0 % and 8.3 % for the final model vs 14.1 % and 14.2 % for multiplicative
  pickup. High-demand nights (≥ 1.3 × the city's mean night of the month): 90 % recall, 92 % precision vs 68 % recall for
  a weekday-only forecast. Ranking metrics (NDCG@10, Capture@10) were checked and dropped: every serious model scores
  0.995–0.997.
* **Evaluation** — WAPE by horizon, city size, province, check-in weekday and day type (holiday, eve, Thursday,
  Friday), each city's share of the error, and TreeSHAP importance overall and per horizon on the hold-out folds.
* **Data quality** — `DataQualityAuditor` goes beyond the schema checks: searches stop at lead 59 (≈ 1.1 % lie
  beyond, same definition everywhere), 33 bot-like single-city spike days (0.16 % of searches) told apart from the
  114 event spikes of the June-2025 war, platform-wide drops (Yalda nights, an outage-like day), cities that only
  became active in 2024. Cleaning the spikes made the model worse (E10), so the raw data is used.
* **Geography** — province and county of every city by point-in-polygon against official boundaries (geoBoundaries,
  OpenStreetMap), names from the nearest town inside the same county. 316 of 321 cities agree with their province
  code; 5 do not: two lie a few km across a border, three are wrong in the data (one of them carries Tehran's default
  coordinates).
  Maps of demand, early booking, growth and model error for the country and each province.

## Quick start

```bash
uv sync                     # Python 3.12 env from uv.lock
uv run sdf validate         # data assumptions
uv run sdf all              # eda → backtest → evaluate → forecast → export → report  (~35 min on a laptop CPU)
uv run pytest               # unit tests incl. the leakage-invariance test
```

Without uv, with pip and the pinned `requirements.txt` (tested in a fresh venv; `-e` keeps `configs/` and `assets/`
next to the code):

```bash
python -m venv .venv && .venv\Scripts\activate   # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps -e .                       # registers the sdf command
sdf all
```

Outputs: `outputs/results.csv`, `outputs/report.html`, `outputs/report.pdf` (the report, in Persian, charts drawn as SVG).

Dashboard (Next.js, static export) after `sdf all` has written `web/public/data/`:

```bash
cd web && pnpm install && pnpm dev     # http://localhost:3000
```

What the site contains (Persian UI, light and dark themes, quick search with Ctrl+K). Four sections, defined
once in `web/src/lib/sitemap.ts`; every chapter is one `docs/guide/*.md` file with live figures and the real
source code, opens with a short summary, and has an on-page outline:

| Section | Pages |
|---|---|
| Home | headline forecast, the method in four steps, the 30 nights of Azar with P10–P90, a map of the site |
| Azar 1404 forecast | `/forecast/` (nights, pace per night, triangulation, provinces, top cities, risks), `/map/` (3D column per city), `/cities/` (history + forecast + band per city, CSV download) |
| Method, step by step | `/problem/`, `/data/`, `/eda/`, `/features/`, `/models/`, `/validation/`, `/results/`: seven numbered chapters, 67 live figures and diagrams (as-of triangle, search cube, data-quality audit, maps of Iran and each province, worked feature example, shrinkage, zero inflation, model flow, ablation, backtest replay, error by province / city / day type, SHAP by horizon, conformal widths, …) |
| Engineering | `/architecture/`, `/run/`, `/dashboard/` (how this site and the report are built and kept in sync) |
| Reference | `/questions/` (overall summary + answers to likely questions), `/glossary/` (terms and sources) |

## Repository layout

```
configs/default.yaml        every parameter (cutoff, folds, LightGBM, seed)
src/stay_demand_forecasting/
  data.py                   CSV loading + DataValidator
  quality.py                data-quality audit (spikes, lead cut-off, drops, late cities) + optional SpikeCleaner
  calendar.py               Jalali months, Iranian official holidays
  cube.py                   SearchCube [city × check-in × lead] + leakage-proof AsOfView
  features.py               production feature builders, SnapshotBuilder, LabelBuilder
  candidate_features.py     optional feature groups from the research review (off by default)
  models/                   Forecaster interface, baselines, LightGBM
  backtest.py               folds, snapshot store, backtester
  calibration.py            scale calibration of R̂ + conformal prediction intervals
  explain.py, recursive.py  TreeSHAP on the hold-out folds; recursive forecasting (model study only)
  evaluation.py             business view of the backtest: level vs shape error, high-demand nights, growth
  pipeline.py, runner.py    orchestration and artifacts
  eda.py                    EDA tables, incl. sparsity and geography
  geo.py                    province / county by point-in-polygon, city names (display only)
  reporting/                dashboard JSON, HTML/PDF report
assets/geo/                 province and county boundaries (geoBoundaries IRN ADM1/ADM2, ODbL 1.0)
scripts/                    ablation, feature study (E8), model study (E9–E11, E13), new-city test (E11), metric checks (E12),
                            cube benchmark
tests/                      unit tests
web/                        dashboard + documentation site
docs/guide/                 walkthrough of the method and code (Persian), rendered in the dashboard
docs/process/               plan, decisions (ADR-lite), progress log, experiments
docs/research/              the four deep-research requests and reports behind the design
```

## Tooling

uv (Python 3.12) · Polars · NumPy · LightGBM · python-holidays · Jinja2 + latex2mathml + hand-drawn SVG charts (report) ·
Next.js + ECharts + deck.gl/MapLibre (dashboard) · pytest · ruff.
`requirements.txt` is exported from `uv.lock` for the assignment.

## Data sources and attribution

Administrative boundaries in `assets/geo/` are the simplified IRN ADM1 and ADM2 layers of
[geoBoundaries](https://www.geoboundaries.org) (Runfola et al., 2020), derived from OpenStreetMap data
© OpenStreetMap contributors and available under the
[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). One county polygon is renamed in code
(`geo.BOUNDARY_FIXES`). Town names come from the GeoNames `cities1000` extract bundled with `reverse_geocoder`
(CC BY 4.0). Both are used for display and data-quality checks only; the model does not use them.
