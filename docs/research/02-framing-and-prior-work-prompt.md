# Research request 2: framing and prior work for search-based demand forecasting

## Context
The project is a demand-forecasting task for the Pricing & Data Science team of an Iranian short-term rental platform (Jabama; peers include Jajiga, Otaghak and Shab). The full task description was attached to this request.

In short:
- We have aggregated search logs: (log_date, city_code, checkin, search_count). Missing rows mean zero searches.
- Demand for a (city, check-in date) pair = total searches for that pair summed over **all** log dates.
- Goal: forecast demand for every city and every check-in date in **Azar 1404** (roughly 2025-11-22 to 2025-12-21; please verify the exact Jalali↔Gregorian mapping), using data **as of Aban 30, 1404**.
- An "evaluation" file contains the partial searches for Azar check-ins that were logged up to Aban 30.
- City metadata: province_code, lat, long.
- Cities may be grouped into clusters, but too much aggregation is penalized.
- Metric: WAPE = Σ|ŷ − y| / Σy over (city or cluster, check-in date).
- Deliverables: results.csv, an optional clusters.csv, Python code, a PDF technical report and requirements.txt.

## What I want from you
**Do NOT write any code.** I want a deep, well-sourced research report on how to frame and solve this problem the way a strong data scientist would. Actively search the web, look at how others have solved this problem or very similar ones, and bring back concrete, actionable ideas with citations.

## Research areas (cover all of them)

### 1. Problem framing — how should this problem be viewed?
- The target for each check-in date is a sum of searches over lead times, and part of it is already observed (searches before the cutoff), while the rest is still in the future. Research which framings fit this structure and compare them, for example:
  - booking-curve / **pickup models** from hotel & airline revenue management (additive and multiplicative pickup, the classical vs. advanced booking models, e.g. Weatherford & Kimes and related work)
  - **nowcasting with reporting delays** (epidemiology), **chain-ladder / claims reserving** (actuarial science), and similar "incomplete data that keeps arriving" problems
  - forecasting "remaining demand" vs. forecasting "total demand" directly
  - a 2D view of (check-in date × lead time) vs. a plain time series per city
- Which framing is most natural given a single cutoff, a 30-day horizon, and lead times that differ by check-in date (check-ins early in Azar are almost fully observed; late ones much less so)?
- What baselines should any model be compared against?

### 2. Prior work and similar solutions
- Search for Kaggle competitions, datasets, notebooks and winning solutions that are structurally similar. Examples to check, not an exhaustive list: Expedia hotel searches/recommendations, Airbnb-related datasets, Hotel Booking Demand, M5 Forecasting, Web Traffic Time Series, Favorita, Rossmann, and any competition with booking/search lead-time structure. For each one, summarize what was useful and what transfers to this task.
- Engineering blogs and papers from travel/rental/marketplace companies (Airbnb, Booking.com, Expedia, Vrbo, Uber, Lyft, DoorDash, Trivago, etc.) on demand forecasting, search-based demand signals, lead-time modeling, and pricing.
- Any public material from Iranian platforms (Jabama, Jajiga, Otaghak, Snapp Trip, Alibaba.ir), e.g. Persian tech blogs or Virgool posts, on demand/pricing forecasting.
- Academic literature on using **search data as a leading indicator** of bookings/travel demand.

### 3. EDA — what exploratory analysis is most informative for this problem?
- The booking/search curve: how searches accumulate by lead time, and how that shape differs by city, season, day of week and holidays.
- Distribution of demand across cities (concentration, long tail, sparsity, zeros), which matters a lot for WAPE.
- Seasonality and calendar effects: weekly patterns (in Iran the weekend is Thursday/Friday), Jalali calendar effects, and Iranian holidays. Note that the religious holidays follow the lunar Hijri calendar and move each year, plus specific dates like Shab-e Yalda at the end of Azar. Find which holidays and long weekends fall in Azar 1404 and in the same months of past years.
- Structural breaks and anomalies: sudden shocks, outages, logging changes, national events in 2025 that may have affected travel (e.g., the June 2025 conflict, internet disruptions), and how to detect them and handle them.
- Data quality checks: log_date > checkin, very long lead times, duplicates, cities missing from metadata, gaps in log dates.
- Geographic/regional patterns (province, lat/long, e.g. northern/coastal vs. desert destinations).

### 4. Preprocessing
- Densifying sparse data (missing rows = zero), defining the right grid (city × check-in × lead time).
- Handling outliers and anomalous periods, capping lead times, and handling searches logged after the check-in date.
- Calendar conversion pitfalls (Jalali vs. Gregorian, output must be in Gregorian).
- Transformations (log1p, etc.) and their interaction with a WAPE objective.

### 5. Feature engineering
- Already-observed searches up to the cutoff for each target check-in, cumulative searches at each lead time, and pickup ratios from history.
- Lag and rolling features at the city level and the check-in date level, plus same-period-last-year features if history allows.
- Calendar features (Jalali month, day of week, holidays, days to/from a holiday, long weekends, school/university calendars).
- Cross-city features: province/regional aggregates, geographic features, city embeddings or similarity, target encodings (done safely).
- Specifically: which features are **safe** at prediction time, and which only look available but would leak information.

### 6. Modeling
Compare these options, with pros and cons for this data size and structure:
- simple pickup / ratio baselines
- classical time-series models (ETS, ARIMA, Prophet)
- global gradient-boosting models (LightGBM/XGBoost/CatBoost) across cities
- hierarchical / grouped forecasting with reconciliation (city → province → total)
- Bayesian or hierarchical shrinkage for sparse cities
- simple deep learning (N-BEATS, TFT, DeepAR) and whether it's worth it here
- ensembles

Also research:
- **Loss choice vs. the WAPE metric**: WAPE is minimized by median-type predictions, so compare L1, Tweedie/Poisson and MSE, and explain why each fits or doesn't.
- Strategy for small/sparse cities: when shrinkage, pooling or clustering helps.
- **Clustering**: how to cluster cities sensibly (by demand pattern, geography, booking-curve shape), how to choose the number of clusters, and how to reason about the tradeoff between better WAPE through aggregation and the stated penalty for excessive aggregation. Is it better to forecast at city level and only pool information, rather than aggregate the output?
- Direct vs. recursive multi-horizon strategies, and one model per lead-time bucket vs. a single model.

### 7. Evaluation & validation
- How to build a **backtesting scheme that exactly mimics the real setup**: for several past months, cut the data at the last day of the previous month, use only log_dates ≤ cutoff, and forecast the full total demand for that month's check-ins.
- Rolling-origin / time-series cross-validation, and how many folds make sense.
- Pitfall: the full "true" demand for recent months may still be incomplete if searches for those check-ins keep arriving. How should that be handled?
- Reporting WAPE overall, by city size, by lead-time bucket and by day type. Analyzing errors and comparing against baselines.
- How to use the "evaluation" partial data correctly (as observed signal or calibration, not as the target).

### 8. Data leakage — list every leakage risk specific to this problem
Including but not limited to:
- using any searches with log_date after the cutoff
- computing "total demand" for training months that includes searches logged after that fold's cutoff
- features (target encodings, normalizations, cluster assignments, outlier thresholds) fitted on the full data instead of only on pre-cutoff data
- random train/test splits
- tuning hyperparameters on the same period used for the final score
- using future holiday or event information incorrectly (known future calendars are fine; realized future outcomes are not)

For each risk, explain the concrete safeguard.

### 9. Things I may have missed
Tell me what else an experienced data scientist would think about here, for example:
- uncertainty / prediction intervals
- business interpretation for pricing (why search demand matters for dynamic pricing)
- searches vs. unique users vs. bookings (search inflation from repeat searches, bots)
- cold-start cities
- reproducibility
- how to structure the technical report so the method and its evidence are easy to follow
- common mistakes in problems of this kind

## Output requirements
- A structured report following the sections above, ending with:
  1. a recommended end-to-end plan (step by step, in priority order, with what to try first and what is optional)
  2. a "leakage checklist"
  3. a short list of the most relevant sources/notebooks to read.
- Cite sources for every non-trivial claim and link to Kaggle notebooks, papers and blog posts.
- Clearly separate what is established practice from your own suggestions.
- No code, only concepts, reasoning, and references.
- Write the final report in Persian, keeping technical terms (WAPE, pickup model, leakage, LightGBM, …) in English.