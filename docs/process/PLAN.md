# Project Plan — Stay Demand Forecasting (Azar 1404)

> Working document. Tracks *what* we build, *why*, and in *which order*.
> Progress is logged in [PROGRESS.md](PROGRESS.md); design decisions in [DECISIONS.md](DECISIONS.md).

## 1. Goal

Forecast total search demand `y(c, t)` for every city `c` (321) and every check-in date `t`
in **Azar 1404 = 2025-11-22 … 2025-12-21** using only data logged **on or before Aban 30, 1404 (2025-11-21)**.
Metric: `WAPE = Σ|ŷ − y| / Σy` over (city, check-in).

Deliverables (from the assignment):

| # | Deliverable | Where |
|---|---|---|
| 1 | `results.csv` (`cluster_code, checkin, predicted_demand`) | `outputs/results.csv` |
| 2 | `clusters.csv` (only if clustering is used) | not needed — city level (see D-004) |
| 3 | Python source code | `src/stay_demand_forecasting/` |
| 4 | Technical report (PDF) | `outputs/report.html` + `outputs/report.pdf` |
| 5 | `requirements.txt` | project root (exported from `uv.lock`) |

Extras: interactive dashboard + code documentation (`web/`, Next.js), tests, process docs.

## 2. Key facts established in EDA (see PROGRESS.md for numbers)

* Lead time `L = checkin − log_date` is always in **[0, 59]** → no post-check-in searches,
  every check-in `≤ 2025-11-21` in `search_data.csv` is **complete**.
* `search_data.csv`: log dates 2023-09-03 … 2025-11-21, check-ins 2023-11-01 … 2025-11-21, no duplicates.
* `evaluation.csv`: only Azar-1404 check-ins with `log_date ≤ 2025-11-21`; no overlap with `search_data`.
* At the same cutoff, only **27.5 % (1402)** and **29.8 % (1403)** of Azar demand had been observed →
  the remaining ~70 % (and ~91 % for late Azar) must be forecast.
* Demand is very concentrated: top-10 cities ≈ 61 %, top-50 ≈ 94 % of volume.
* Strong check-in weekday pattern (Thu ≈ 1.47×, Wed ≈ 1.15×, Mon ≈ 0.82× of weekly mean);
  holiday eves spike; Shab-e Yalda dips.
* Platform grows ≈ +28 … +37 % YoY (pace of Azar-1404 O vs Azar-1403 O = 1.28).
* Shocks: June-2025 war (log-date spike 2–3× on 15–17 Jun, drop on 13 Jun), outage-like drop on 2025-09-06.

## 3. Framing

`y(c,t) = O(c,t,τ) + R(c,t,τ)` with `h = t − τ ∈ [1, 30]`:
`O` = searches already logged (known exactly), `R` = searches still to come (to be forecast).
This is a **booking-curve / pickup nowcasting** problem (hotel RM, chain-ladder, epidemiological nowcasting).

## 4. Method ladder (all compared in one backtest)

| Id | Model | Role |
|---|---|---|
| B0 | `ObservedOnly` (ŷ = O) | lower bound |
| B1 | `SeasonalNaive` (mean of last 4 same-weekday complete check-ins) | history-only |
| B2 | `YoYSeasonal` (same weekday last year × shrunk city growth) | history-only |
| B3 | `AdditivePickup` (O + recent mean remaining at the same lead & weekday) | classic RM |
| B4 | `MultiplicativePickup` (O / F̂(h), city→province→national shrinkage) | classic RM |
| M1 | `LightGBM` global model on as-of snapshots, target = R / base, weighted L1 | main model |
| M2 | Blend (LightGBM + best pickup, weights per lead bucket fitted on tuning folds) | optional |

## 5. Validation

Rolling-origin backtest that replays the production situation exactly:
origin = last day of Jalali month *m−1*, targets = all check-ins of month *m*,
training rows = snapshots whose labels are fully known at the origin (`t ≤ origin`).

* 12 folds: Azar 1403 … Aban 1404.
* **Tuning folds**: Dey 1403 … Shahrivar 1404 (all model choices are made here).
* **Hold-out folds** (never used for choices): **Azar 1403** (seasonal analogue), Mehr 1404, Aban 1404.
* Reported: WAPE, bias, per lead bucket, per city tier, per weekday, per fold.

## 6. Leakage guard-rails

* All features are computed through `AsOfView(origin)` which physically cannot read cells with `log_date > origin`
  (unit test: mutating the future does not change features).
* Labels are produced by a separate `LabelBuilder` and only for `t ≤ label_cutoff`.
* Every statistic (completion curves, levels, growth, shrinkage priors) is recomputed per origin.
* No random splits, no tuning on hold-out folds, only the officially published holiday calendar.

## 7. Engineering

* `uv` (Python 3.12) + `uv.lock`; `requirements.txt` exported for the assignment.
* Polars for I/O and tabular work, NumPy dense cube `[city × check-in × lead]` for as-of maths
  (321 × 782 × 60 ≈ 15 M cells → ~60 MB, every feature is an array slice).
* LightGBM on CPU (12 threads). GPU is available but not needed (see D-006).
* `pytest` + `ruff`. Single entry point: `uv run sdf all`.
* Dashboard: Next.js (static export) + ECharts + deck.gl/MapLibre, reading JSON exported by the pipeline.
* Report: Jinja2 → standalone HTML (RTL Persian prose + LTR English terms, Vazirmatn embedded) → PDF via headless Edge.

## 8. Milestones

1. [x] Read task + research, hardware check, initial EDA
2. [ ] Package skeleton, config, calendar, data loading/validation, cube + as-of view (+ tests)
3. [ ] Feature builders + label builder (+ leakage tests)
4. [ ] Baselines + backtest harness + metrics → first WAPE table
5. [ ] LightGBM + ablations (target, window, features) on tuning folds
6. [ ] Hold-out evaluation, error analysis, leakage audit, iterate
7. [ ] Final fit at 2025-11-21 → `results.csv` (+ intervals)
8. [ ] Dashboard data export + Next.js dashboard + docs section
9. [ ] HTML/PDF report, README, requirements.txt
10. [ ] Private GitHub repo + push
