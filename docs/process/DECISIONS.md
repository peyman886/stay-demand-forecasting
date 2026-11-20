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

## D-008 — No Docker
* **Context:** pure Python pipeline + static web export; no services, no database.
* **Decision:** skip Docker; `uv sync` reproduces the environment exactly.
