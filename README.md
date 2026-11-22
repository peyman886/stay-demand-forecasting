# Stay demand forecasting — Azar 1404

Nowcasting search demand for every (city, check-in date) of **Azar 1404** (2025-11-22 → 2025-12-21)
with data logged up to **Aban 30, 1404** (2025-11-21). Take-home assignment for the Pricing & Data Science
team at Jabama.

> The datasets and the assignment text are **not** in this repository (sharing them is prohibited).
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

## Quick start

```bash
uv sync                     # Python 3.12 env from uv.lock
uv run sdf validate         # data assumptions
uv run sdf all              # eda → backtest → forecast → export → report  (~35 min on a laptop CPU)
uv run pytest               # unit tests incl. the leakage-invariance test
```

Outputs: `outputs/results.csv`, `outputs/report.html`, `outputs/report.pdf`.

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
| Method, step by step | `/problem/`, `/data/`, `/eda/`, `/features/`, `/models/`, `/validation/`, `/results/`: seven numbered chapters, 47 live figures and diagrams (as-of triangle, search cube, worked feature example, shrinkage, model flow, ablation, backtest replay, conformal widths, …) |
| Engineering | `/architecture/`, `/run/`, `/dashboard/` (how this site and the report are built and kept in sync) |
| Reference | `/interview-qa/` (one-minute pitch + collapsible questions), `/glossary/` |

## Repository layout

```
configs/default.yaml        every parameter (cutoff, folds, LightGBM, seed)
src/stay_demand_forecasting/
  data.py                   CSV loading + DataValidator
  calendar.py               Jalali months, Iranian official holidays
  cube.py                   SearchCube [city × check-in × lead] + leakage-proof AsOfView
  features.py               feature builders, SnapshotBuilder, LabelBuilder
  models/                   Forecaster interface, baselines, LightGBM
  backtest.py               folds, snapshot store, backtester
  calibration.py            scale calibration of R̂ + conformal prediction intervals
  pipeline.py, runner.py    orchestration and artifacts
  analysis.py, geo.py       EDA tables, approximate city names (display only)
  reporting/                dashboard JSON, HTML/PDF report
scripts/ablation.py         ablation study on tuning folds
tests/                      unit tests
web/                        dashboard + documentation site
docs/guide/                 walkthrough of the method and code (Persian), rendered in the dashboard
docs/process/               plan, decisions (ADR-lite), progress log, experiments
```

## Tooling

uv (Python 3.12) · Polars · NumPy · LightGBM · python-holidays · Jinja2 + matplotlib (report) ·
Next.js + ECharts + deck.gl/MapLibre (dashboard) · pytest · ruff.
`requirements.txt` is exported from `uv.lock` for the assignment.
