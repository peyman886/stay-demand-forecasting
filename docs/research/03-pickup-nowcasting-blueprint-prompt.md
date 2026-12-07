# Research request 3: a pickup-based nowcasting blueprint

## Your Role and the Deliverable

You are a senior data scientist and research assistant. The project is a demand-forecasting task for a Pricing & Data Science team.

**Do not write any code.**

I want a thorough, well-sourced research report that explains how to approach this problem end to end, what others have done on similar problems, and what pitfalls to avoid.

Every recommendation should be concrete and actionable (a prescription), not just an analysis.

## Problem Summary

- An Iranian short-term rental platform (similar to Jabama, Jajiga, Otaghak, or Shab) logs user searches. Each record has `log_date` (when the search happened), `city_code`, `checkin` (the intended check-in date), and `search_count`. The data is pre-aggregated, and **a missing row means zero searches**.

- **Target:** Demand for a (city, checkin) pair equals the total number of searches for that pair across all log dates.

- **Forecast:** Demand must be forecast for every city and every check-in date in Azar 1404 (approximately November 22 to December 21, 2025, Gregorian), using data available as of Aban 30, 1404 (approximately November 21, 2025).

- **Files:**
  - `search_data.csv`: Historical data starting around 2023.
  - `evaluation.csv`: Same schema, containing partial, already observed searches for Azar 1404 check-ins (with `log_date ≤ Aban 30`).
  - `cities.csv`: Contains `city_code`, `province_code`, `lat`, and `long`.

- **Evaluation Metric:** WAPE = Sum of absolute forecast errors divided by the sum of actual demand, calculated over all (city or cluster, checkin) pairs.

- Cities may be grouped into clusters, with forecasts produced at the cluster level (along with a city-to-cluster mapping). However, excessive aggregation is penalized.

- **Deliverables:**
  - `results.csv`
  - Optional `clusters.csv`
  - Python code
  - A technical report in PDF format
  - `requirements.txt`

## Core Problem Framing to Investigate

The working hypothesis is that this is not a conventional time-series forecasting problem. It is closer to a **booking-curve / pickup forecasting (nowcasting)** problem in hotel and airline revenue management.

For each (city, checkin) pair, we have already observed part of the final demand, and we need to forecast the remaining pickup using lead-time information.

Please investigate the following:

### 1. Validate or Challenge This Framing

Validate this hypothesis or challenge it where appropriate.

Compare the following alternative approaches:

**A. Direct Forecasting**

Directly forecasting total final demand.

**B. Observed-so-far + Remaining Pickup Forecasting**

Forecasting the remaining demand and adding it to the demand already observed.

Cover:
- Additive pickup methods.
- Multiplicative / ratio-based pickup methods.
- Classical and advanced approaches.

**C. Global ML Model**

A global machine learning model (e.g., LightGBM) using (city, checkin, days-before-checkin) snapshots.

**D. Hierarchical / Statistical Models**

Statistical and hierarchical modeling approaches.

**E. Deep Learning**

Models such as TFT, N-BEATS, and DeepAR, and whether they are worthwhile given the available data size.

### 2. Define the Training Target and Build As-of Snapshots

Explain how the target variable should be defined during training.

Also explain how to construct historical **as-of snapshots** (simulated forecast origins) so that training exactly mirrors the real forecasting situation.

## Research Requirements

Conduct broad research and cite every source.

In particular, investigate the following areas:

### 1. Similar Problems and Published Solutions

**Hotel and Airline Revenue Management Literature**

Review academic literature on:
- Booking curves.
- Pickup models.
- Lead-time demand forecasting.
- Advance-booking models.

Include, for example, Weatherford & Kimes, Lee's work on advance bookings, and more recent machine learning papers.

**Industry Engineering Blogs and Papers**

Investigate engineering blogs and research papers from:
- Airbnb
- Booking.com
- Expedia
- Vrbo
- Trivago
- Uber
- Other relevant companies.

Focus on demand forecasting, search-volume forecasting, and pricing forecasting.

**Kaggle Competitions and Datasets**

Investigate competitions and datasets with similar structures, summarizing the winning or top-performing solutions, their features, and validation schemes.

Suggested candidates include:

- Recruit Restaurant Visitor Forecasting (reservations made ahead of time → actual visits; a very close analogy to our problem).
- Expedia Hotel Recommendations.
- Hotel Booking Demand.
- Airbnb datasets.
- M5 Forecasting (hierarchical forecasting and WAPE-like metrics).
- Corporación Favorita.
- Rossmann.
- Web Traffic Time Series.

Find additional relevant examples as well.

For each case, explain:
- What approaches did the winning or top-performing solutions use?
- Which features did they engineer?
- What validation strategies did they apply?

**Iranian Platforms**

Investigate whether Iranian travel or rental platforms have published technical materials or research related to demand patterns or demand forecasting.

Platforms to investigate:
- Jabama
- Jajiga
- Otaghak
- Shab
- Alibaba.ir
- Snapptrip

### 2. Iran-Specific Calendar and Context Effects

Investigate the following:

**Persian (Jalali) Calendar vs. Gregorian Calendar**

- Differences between the Jalali and Gregorian calendars.
- Potential date-conversion pitfalls and errors.

**Weekends and Official Holidays**

- The Iranian weekend (Thursday and Friday, including any recent changes).
- Official holidays within the Azar 1404 forecasting window.
- Lunar religious holidays, which shift approximately 11 days each year and therefore create different year-over-year alignments across the Jalali, Gregorian, and Hijri calendars.
- Shab-e Yalda (Azar 30).
- Long weekends and bridge holidays (بین‌التعطیلی).

**Seasonality and Weather**

Azar is in late autumn.

Investigate differences in demand patterns across geographical regions:

- Northern Iranian cities and Caspian coastal destinations.
- Southern destinations such as Kish, Qeshm, and the Persian Gulf region.

Also investigate how air pollution and resulting closures in Tehran and other major cities may trigger short-notice trips.

**Structural Breaks**

Investigate potential structural changes between 2023 and 2025, including:

- The June 2025 conflict and war.
- Flight disruptions.
- Inflation and economic shocks.
- Internet disruptions.
- Platform growth or changes in marketing activities.

Explain how to detect and handle regime shifts.

### 3. The Full Data Science Pipeline

For each stage, provide concrete, prioritized recommendations specific to this dataset.

**A. Problem Understanding**

- What exactly is the unit of prediction?
- What is known versus unknown at the cutoff date?
- What is the lead-time structure?

**B. Exploratory Data Analysis (EDA)**

Identify the most important analyses and visualizations.

Suggested analyses include:

- Lead-time distribution (`checkin - log_date`) and how it varies across cities and seasons.
- Search or booking curves: cumulative share of final demand observed at different numbers of days before check-in.
- Demand concentration: how much of the total WAPE weight comes from the top cities.
- Sparsity and zero inflation by city.
- Day-of-week and holiday effects on both check-in dates and search log dates.
- Year-over-year comparisons of Azar 1402 and Azar 1403.
- The share of Azar 1404 demand already observed in `evaluation.csv`, compared with the same observation point in previous years.
- Records where `log_date > checkin` and other potential anomalies.

**C. Preprocessing**

Provide recommendations for:

- Filling implicit zeros and determining how to construct the complete data grid.
- Handling right-censored targets for recent check-in dates whose search windows are not yet complete.
- Managing outliers and bot-like spikes.
- Date parsing and conversion.
- Handling cities with very short historical records.
- Checking overlap and consistency between `search_data.csv` and `evaluation.csv`.

**D. Feature Engineering**

Investigate the following features:

- Observed searches up to the cutoff and at different lead times.
- Searches during the last 7, 14, and 30 days.
- Recent pickup velocity and acceleration.
- Same-period-last-year demand, aligned by Jalali, Gregorian, and Hijri dates.
- Historical booking-curve completion ratios by city or cluster.
- Calendar features, including:
  - Day of week.
  - Official holidays.
  - Days until holidays.
  - Bridge holidays.
  - Shab-e Yalda.
- City-level statistics and target encodings.
- Geographical features:
  - Latitude and longitude.
  - Province.
  - Coastal versus non-coastal status.
  - Distance to Tehran or other major travel-origin markets.
- Cross-city and cluster-level demand aggregates.
- Trend and growth features.

Identify which features are leakage-prone and explain how to compute them safely.

**E. Clustering and Aggregation Strategy**

Investigate how to leverage information shared across cities without necessarily aggregating predictions.

Consider:
- Global models.
- Hierarchical pooling.
- Embeddings.

Compare these approaches with actual cluster-level forecasting.

Given the WAPE metric and the penalty for excessive aggregation, determine under what circumstances cluster-level forecasting is worthwhile.

Also investigate whether cluster-level forecasts should be disaggregated back to individual cities.

Potential approaches include:
- Top-down.
- Middle-out.
- MinT reconciliation.

**F. Modeling**

Design a modeling progression from the simplest to the most sophisticated approaches.

For example:

- Last-year same-period forecasting.
- Seasonal naive forecasting.
- Pickup methods.
- Ratio-to-completion methods.
- Gradient Boosting models (GBDT).
- Ensembles.

Investigate the following:

- Appropriate loss functions given the WAPE metric.
- L1 and median objectives.
- Tweedie and Poisson objectives.
- Bias introduced by log transformations and how to correct it.
- Whether it is better to predict total demand directly or only the remaining pickup.
- Model ensembling.
- Post-hoc calibration using partially observed Azar 1404 data.

**G. Evaluation and Validation**

Design a rolling-origin / time-series backtesting strategy that exactly simulates the real forecasting situation.

In other words, forecasting next month's demand using information available up to the final day of the current month.

For example:
- Use the end of previous months as forecasting origins.
- Pay particular attention to simulating the Aban-to-Azar transition in previous years.

Also investigate:

- WAPE by city.
- WAPE by lead time.
- WAPE by day of week (DOW).
- Error decomposition to identify which cities contribute most to the total error.
- Forecast bias checks.
- How to select the final model.

### 4. Data Leakage: A Critical Issue

Provide an explicit and comprehensive checklist of all possible ways leakage can occur in this setup, along with prevention strategies.

The following cases must be covered:

- Using searches with `log_date` after the cutoff in feature construction.
- Using final, complete demand for check-in dates whose search windows extend beyond the cutoff.
- Computing target encodings or city statistics using the entire historical dataset, including future information.
- Using random K-fold instead of temporal splits.
- Clustering cities using post-cutoff data.
- Hyperparameter tuning on the test period.
- Calendar or holiday features that implicitly encode future information.
- Fitting normalization using the entire dataset.

### 5. Additional Considerations

Identify anything else a strong senior data scientist should consider.

For example:

- Forecast uncertainty and prediction intervals.
- Robustness under different conditions.
- Model interpretability and how to communicate it in the report.
- What makes a technical report stand out.
- Common mistakes in this type of problem.

## Expected Output Structure

Structure the report exactly as follows:

### 1. Executive Summary

Provide 10–15 key bullet points summarizing the recommended overall approach and main recommendations.

### 2. Problem Framing

Compare the alternative approaches and provide a clear final recommendation with supporting reasoning.

### 3. Literature and Prior-work Review

Review academic research, industry practices, and Kaggle competitions.

For each case, provide a 2–4 sentence takeaway explaining what can be borrowed and applied to the current problem.

### 4. Pipeline Recommendations

Provide prioritized and actionable recommendations for:

- EDA.
- Preprocessing.
- Feature Engineering.
- Clustering.
- Modeling.
- Evaluation.

Clearly distinguish essential tasks (Must-have) from lower-priority or optional enhancements (Nice-to-have).

### 5. Leakage Checklist

Provide a comprehensive checklist of potential data leakage scenarios and how to prevent them.

### 6. Iran-Specific Calendar and Context Notes for Azar 1404

List the specific relevant dates, holidays, and events, supported by reliable sources.

### 7. Risks, Limitations, and Open Questions

Identify risks, limitations, and uncertainties that need to be verified through data analysis.

### 8. Suggested Work Plan

Provide an ordered, step-by-step execution plan for completing the project.

### 9. Sources

Provide a complete list of all sources used, including direct links.

## Final Requirements

Be specific, precise, and evidence-based.

Whenever a claim is based on a source, cite that source.

If a recommendation comes from your own reasoning rather than directly from a published source, explicitly identify it as your own reasoning.

If sources disagree, explain the disagreement and present the different viewpoints.