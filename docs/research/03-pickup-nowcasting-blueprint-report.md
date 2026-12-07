# Forecasting Azar 1404 Search Demand for an Iranian Short-Term Rental Platform: A Pickup-Based Nowcasting Blueprint

Treat this as a booking-curve / pickup nowcasting problem, not a plain time-series problem: for every (city, check-in) in Azar 1404, demand = searches already observed by Aban 30 + remaining pickup, and the strongest submission is a global LightGBM model that predicts only the remaining pickup from as-of snapshots built at past month-ends, benchmarked against classical additive/multiplicative pickup and submitted at city level.

## TL;DR
- **Framing:** The user's hypothesis holds. Hotel/airline revenue-management evidence (Weatherford & Kimes 2003; Lee 1990) and the closest Kaggle analogue (Recruit Restaurant, where lagged reservations drove the winning GBDT ensemble) both favour "on-the-books + pickup" over pure history; build training rows from simulated month-end origins so that every feature is computed only from log_date ≤ origin.
- **Model:** Start with classical additive and multiplicative pickup baselines by city × lead time, then a single global LightGBM on (city, check-in, origin) snapshots predicting remaining pickup with an L1/median-type objective (WAPE is minimised by the conditional median), with Tweedie as a bias-corrected alternative; ensemble and calibrate a single scale factor on the Aban→Azar backtests of 1402 and 1403.
- **Iran calendar:** Azar 1404 = 22 Nov–21 Dec 2025 (Aban 30 = Fri 21 Nov 2025); the only official holiday is Mon 3 Azar (24 Nov) for the martyrdom of Fatima, which fell on Thu 15 Azar 1403 and Sun 26 Azar 1402 — so YoY alignment must be done on the Hijri holiday, not on Jalali day-of-month; Shab-e Yalda is Sun 30 Azar (21 Dec 2025), and Tehran pollution closures hit 4–11 Azar 1404.

## 1. Executive Summary

1. **Unit of prediction:** one number per (city_code, check-in date) for the 30 check-in dates 22 Nov–21 Dec 2025; demand = total searches for that pair across all log dates, so part of it (log_date ≤ 21 Nov 2025) is already known exactly from evaluation.csv.
2. **Decompose the target:** final demand = observed-to-date O + remaining pickup R. Only R is uncertain, so model R, add O back, and never re-predict what is already observed. [Own reasoning, consistent with the RM pickup literature below.]
3. **Lead time at cutoff is 1–30 days** (check-in minus Aban 30). Short-lead check-ins (first days of Azar) are mostly "on the books"; late-Azar check-ins are mostly unobserved, so expect error to grow with lead time and to concentrate in late Azar, including Shab-e Yalda.
4. **Baselines first (must-have):** (a) last-year same-period aligned on Jalali date and on Hijri holiday, (b) additive pickup by city × lead time, (c) multiplicative/ratio-to-completion pickup by city × lead time with shrinkage toward cluster/national curves. Weatherford & Kimes found pickup-type methods among the most accurate and robust in hotel data, so these are serious contenders, not strawmen.\[1\]\[2\]
5. **Main model (must-have):** one global LightGBM across all cities, trained on as-of snapshots generated at many historical origins (all month-ends, plus weekly/daily origins for data volume), with features computed strictly from log_date ≤ origin, target = remaining pickup.
6. **Loss:** WAPE's denominator is fixed, so minimising WAPE is minimising total absolute error, whose per-cell optimum is the conditional median. Use L1 / quantile-0.5 objectives, or Tweedie/Poisson (which estimate the mean) followed by a single global down-scaling factor fitted on backtests. [Own reasoning.]
7. **Validation (must-have):** rolling-origin backtests that exactly replay "stand on the last day of month m, forecast every check-in of month m+1", with special weight on the Aban 30 1402 → Azar 1402 and Aban 30 1403 → Azar 1403 replays.
8. **Aggregation:** submit at city level (no clusters.csv) unless backtests show a large, robust gain for a few ultra-sparse cities. WAPE computed on clusters is mechanically lower because errors cancel inside a cluster, and the penalty is undisclosed; share information through the global model instead. Weatherford, Kimes & Scott (2001) found purely disaggregated hotel forecasts strongly outperformed the best aggregated ones.\[1\]
9. **Calendar features (must-have):** day-of-week with Iranian weekend (Thu/Fri), official holidays, bridge days, days-to/from holiday, Shab-e Yalda, and lunar-holiday alignment features; the Recruit "treat holidays as Saturday" trick and Walmart's year-to-year holiday alignment are directly transferable.\[3\]
10. **Regime shifts:** the June 2025 war (Iranian airspace closed 13 June; ceasefire 24 June; Iran's Civil Aviation Organization lifted all remaining restrictions on 2 August 2025) and Jabama's 1404 market reporting imply 1404 behaviour differs from 1402–1403; down-weight or flag that window and rely more on recent pickup velocity than on last-year levels.
11. **Leakage is the main failure mode:** any feature touching log_date > origin, target encodings computed on full history, clustering on full history, or random K-fold will inflate backtest scores; a 15-item checklist is in Section 5.
12. **Post-hoc calibration:** use evaluation.csv's observed-to-date for Azar 1404 vs the same as-of point in 1402/1403 as a YoY "pace" signal (like hotel "pace vs last year"), and calibrate scale only on backtests, never on Azar 1404 itself.
13. **Deep learning (TFT, N-BEATS, DeepAR) is a nice-to-have at most:** with only hundreds of cities and ~2 years of history, Kaggle evidence shows NNs mainly add ensemble diversity at this data size.\[3\]
14. **Report:** lead with the decomposition, the backtest table (WAPE by model × backtest month × lead bucket), a bias check, and a "what was known at cutoff" diagram; interviewers reward correct temporal hygiene more than leaderboard-style complexity. [Own reasoning.]

## 2. Problem Framing

### 2.1 What is known and unknown at the cutoff

- **Known at cutoff (Aban 30 1404 = 21 Nov 2025):** all searches with log_date ≤ 21 Nov 2025 for any check-in, including the partial on-the-books for every Azar 1404 check-in (evaluation.csv); full history of completed check-ins in search_data.csv; static city metadata; the official calendar for Azar 1404 (published in advance).
- **Unknown at cutoff:** all searches logged from 22 Nov 2025 onward; ad-hoc closures announced later (e.g., Tehran pollution closures from 4 Azar 1404); any shocks after the cutoff.\[4\]
- **Lead-time structure:** for check-in t, lead at cutoff h = t − 21 Nov 2025 ∈ {1,…,30}. The fraction of final demand already observed is a decreasing function of h, and its shape (the "search curve") varies by city, season and holiday status. [Own reasoning; to be verified in EDA.]

### 2.2 Alternative approaches compared

| Approach | Idea | Strengths | Weaknesses here | Verdict |
|---|---|---|---|---|
| A. Direct forecast of total demand | Treat D(c,t) as a daily series per city; forecast next 30 days (seasonal naive, ETS, last-year) | Simple; uses yearly seasonality | Ignores the on-the-books information that is already in hand; YoY alignment is distorted by lunar holidays and 2025 shocks | Baseline only |
| B1. Additive pickup | D̂ = O(h) + average historical pickup from h to 0 for comparable check-ins | Robust to small O; proven in hotel RM | Ignores level changes (growth/decline) | Strong baseline |
| B2. Multiplicative / ratio-to-completion | D̂ = O(h) / F(h), F = historical share of final demand observed at lead h | Scales with current level; captures growth | Unstable when O is small or zero; amplifies noise at long leads | Strong baseline with shrinkage |
| B3. Advanced pickup / combined | Pickup computed using only check-ins whose curves are complete at the relevant lead; or weighted average of historical and advance forecasts | Literature favourite | Needs careful censoring logic | Include as a variant |
| C. Global ML on snapshots | LightGBM on rows (city, check-in, origin) with O, recent pickup, curves, calendar, last-year features | Learns when to trust additive vs multiplicative logic, cross-city pooling | Leakage risk; needs correct snapshot generation | **Primary model** |
| D. Hierarchical / statistical | Bayesian pooling of completion curves by province/cluster; MinT reconciliation | Stabilises sparse cities | Reconciliation is only needed if multiple levels are forecast | Use pooling ideas inside B2/C |
| E. Deep learning (TFT, N-BEATS, DeepAR) | Global sequence models | Can learn curves end-to-end | Small data; heavy engineering; little evidence of gain at this size | Optional, ensemble diversity only |

### 2.3 Final recommendation

Adopt **B + C**: compute O exactly, predict R = D − O with a global LightGBM trained on simulated as-of snapshots, and use additive/multiplicative pickup forecasts both as benchmarks and as input features ("model-of-models"). This mirrors the RM practice of combining historical and advance-booking information and the Recruit Kaggle pattern where lagged reservations fed GBDTs.\[3\]\[5\] [Own reasoning synthesising the sources in Section 3.]

### 2.4 Training target and as-of snapshot construction

1. **Choose origins o.** Use every Jalali month-end in history (exact replica of the deployment situation), and add every 7th day (or every day) as extra origins to increase training volume; give month-end origins higher sample weight. [Own reasoning.]
2. **For each origin o, city c and check-in t with 1 ≤ t − o ≤ 30 (or "all check-ins in the next Jalali month")**, compute features using only rows with log_date ≤ o.
3. **Target:** R(c,t,o) = Σ over log_date > o of searches for (c,t) = D(c,t) − O(c,t,o). Keep a parallel target D for the direct-model ablation.
4. **Censoring rule:** a training row is valid only if the target window is complete in the data: last log_date in search_data ≥ t + k, where k is the 99th percentile of (log_date − checkin) for post-check-in searches observed in EDA (likely 0–2 days). Drop or flag rows with incomplete windows rather than treating missing future searches as zeros. [Own reasoning.]
5. **Grid completion:** create rows for every (c,t,o) combination, including those with O = 0 and R = 0; missing rows in the raw logs are true zeros per the assignment.
6. **Inference:** o = 21 Nov 2025, t = 22 Nov–21 Dec 2025, features from search_data ∪ evaluation (deduplicated), prediction = O + R̂, floored at O.

## 3. Literature and Prior-work Review

### 3.1 Academic revenue-management research

**Weatherford & Kimes (2003), "A comparison of forecasting methods for hotel revenue management," International Journal of Forecasting 19(3):401–415.** They tested seven methods including classical and advanced pickup, multiplicative pickup, exponential smoothing, moving averages, regression, booking curves and combinations. In the paper's own abstract: "Preliminary results using the Choice Hotel data show that pickup methods and regression produced the lowest error, while the booking curve and combination forecasts produced fairly inaccurate results," and on the Marriott data "exponential smoothing, pickup, and moving average models were the most robust." *Disagreement:* an AI-generated summary on academia.edu states that "combination forecasting methods outperformed single models", which conflicts with the Choice Hotels result as described in other summaries; the paper's results appear property- and dataset-dependent.\[5\] *Takeaway:* additive/advanced pickup is a genuinely strong benchmark; test both additive and multiplicative versions, and only trust a combination if backtests prove it.

**Weatherford, Kimes & Scott (2001), "Forecasting for hotel revenue management: testing aggregation against disaggregation," Cornell HRA Quarterly 42(4).** They found that "a purely disaggregated forecast (even though it meant forecasting smaller numbers) strongly outperformed even the best aggregated forecast."\[1\]\[6\] *Takeaway:* evidence against forecasting at cluster level and disaggregating; supports city-level forecasts with pooled learning.

**Lee (1990), "Airline reservations forecasting: probabilistic and statistical models of the booking process," MIT Flight Transportation Lab Report R90-5.** Lee distinguishes historical-bookings models from advance-bookings models and fits statistical models (including censored Poisson regression) to the booking process; the later literature treats it as a foundation of RM forecasting.\[7\] *Takeaway:* model the arrival process of searches over lead time (Poisson-like increments), and explicitly handle censoring of incomplete curves.

**Weatherford (2016), "The history of forecasting models in revenue management," Journal of Revenue and Pricing Management 15(3–4).** A survey of 80+ articles covering aggregation vs disaggregation, seasonality and forecast accuracy.\[8\] *Takeaway:* useful single citation in the technical report to position the pickup framing.

**Viverit, Heo, Pereira & Tiana (2023), "Application of machine learning to cluster hotel booking curves for hotel demand forecasting," International Journal of Hospitality Management 111.** They cluster historical booking curves with an ML algorithm and then apply the additive pickup model within clusters to forecast daily demand up to 8 weeks ahead; it beat traditional approaches on three hotels. A 2024 follow-up by Contessi et al. ("Decoding the future," International Journal of Hospitality Management 121:103802), tested on three European hotels over 2018–2022, combines PCA on booking curves with pickup and reports methods that "are significantly more accurate than both the additive and multiplicative pickup methods in almost all of the forecasts." *Takeaway:* cluster cities by the *shape* of their search curves (using pre-origin data only) and use the cluster's curve as a shrinkage prior for the city's completion ratio — sharing information without aggregating predictions.

**Das, Chadha & Banerjee (2021), "Multi-layered market forecast framework for hotel revenue management by continuously learning market dynamics," Journal of Revenue and Pricing Management 20:351–367 (PMC8007660).** The authors report that "the LightGBM model provided the best error rate with a MAPE of 2.65% at an aggregated market-level compared to other models and traditional time series model (SARIMAX)," with features including pickup, moving averages and days-before-arrival buckets. *Takeaway:* GBDT with pickup and lead-time-bucket features is an established design in hotel RM, not just a Kaggle habit.

### 3.2 Industry practice (Airbnb and others)

**Airbnb, "Learning Market Dynamics for Optimal Pricing."** Airbnb models the booking lead-time distribution per cluster of listings with shared demand profiles, assuming a Gamma distribution with parameters forecast from market signals.\[9\] *Takeaway:* a parametric (e.g., Gamma/Weibull) completion curve per city or curve-cluster is a compact, robust alternative to empirical ratios for sparse cities.

**Airbnb, "What COVID did to our forecasting models" and "When history fails you, borrow from geography."** Airbnb separated gross booking volume from lead-time composition (B-DARMA), found that lead-time compositions shifted persistently after shocks, and that mean lead time compressed during disruptions and lengthened during recovery; it propagated priors across geographies that were affected at different times.\[10\]\[11\] *Takeaway:* after the June 2025 war and other 1404 shocks, expect shorter search lead times in 1404 than in 1402–1403, so last-year completion ratios may overstate how much demand is still to come; estimate curves on recent origins and use cross-city information.

**Airbnb research on lead times (arXiv 2501.10535; Airbnb compositional lead-time paper).** Even small perturbations of the lead-time distribution materially change naive pickup forecasts, and detected breakpoints imply that relying on older data can produce errors.\[12\]\[13\] *Takeaway:* weight recent origins more and test sensitivity of the multiplicative method to curve drift.

**Booking.com, Expedia, Vrbo, Trivago, Uber.** This research pass did not retrieve primary engineering material from these companies on search-volume forecasting, so no specific claims are made about their methods; candidates should not cite them without reading the primary posts. [Gap acknowledged.]

### 3.3 Kaggle competitions

Bojer & Meldgaard's review of six Kaggle forecasting competitions (arXiv 2009.07701) is the most efficient single source; key numbers below come from it unless noted.\[3\]

- **Recruit Restaurant Visitor Forecasting (2018) — closest analogue.** 821 restaurants, horizon 1–39 days, with reservations made at different times in advance. The winner averaged LightGBM, XGBoost and feed-forward NNs, all using rolling statistics plus lagged reservation features; treating holidays as Saturdays (and adjacent days as Fridays/Mondays) gave a significant boost; some top teams trained horizon-specific models (one per day, or one per week as a compromise); NNs mainly added ensemble diversity; most used a hold-out, though 7th/8th place used K-fold. The winner was 27% better than seasonal naive (relative error 0.73).\[3\] *Takeaway:* reservations-to-date ≈ our searches-to-date; copy the holiday remapping, lead-bucket models, and hold-out-equals-horizon validation — but do not copy K-fold.
- **Rossmann (2015).** Winner used XGBoost with rolling statistics at multiple hierarchy levels and "event counters" (days until/into/after holidays).\[3\] *Takeaway:* add days-to-holiday and days-since-holiday counters for both check-in and log dates.
- **Corporación Favorita (2018).** Winner (LightGBM + NN) trained one model per horizon and used only the most recent 1–5 months of data, chosen by validation.\[3\] *Takeaway:* test training-window length explicitly — in a regime-shifted 2025, shorter windows may win.
- **Walmart Store Sales (2014).** All top-8 solutions aligned holidays year-to-year; 3rd place (weighted average of last year's two closest weeks, growth-adjusted) was only 4% worse than the winner.\[3\] *Takeaway:* a holiday-aligned last-year baseline is a strong, cheap benchmark; align on Hijri holidays, not Jalali day-of-month.
- **Wikipedia Web Traffic (2017).** Winner used RNN ensembles with quarter-, half-year- and year-ago lags; 145k series.\[3\] *Takeaway:* deep learning won only at large scale with no exogenous signals — not our situation.
- **M5 Accuracy (2020).** LightGBM dominated, the winner was an equal-weighted combination of LightGBM models, and Tweedie objectives were widely used for zero-heavy series; a 21st-place team noted that item-level errors cancelled when aggregated.\[14\]\[15\] *Takeaway:* Tweedie/Poisson suits zero-inflated counts, but M5's metric rewarded mean forecasts while WAPE rewards medians — bias-correct accordingly; the error-cancellation observation is exactly why cluster-level WAPE looks better.
- **Expedia Hotel Recommendations, Hotel Booking Demand, Airbnb datasets.** These are classification/recommendation or cancellation datasets rather than demand-curve forecasting; their main transferable insight is that lead time is among the strongest predictors of booking behaviour. [Own reasoning; not further researched here.]

### 3.4 Iranian platforms

- **Jabama** publicly launched "flexible-date search" in summer 1404, letting guests search several nearby dates instead of one exact date (Digiato).\[16\] *Takeaway:* if the platform being modelled made a similar product change, the mapping from one user search to (city, check-in) counts may have changed in 1404 — check for level shifts in searches per session around such launches. [Own reasoning.]
- **Jabama's Dey 1404 market report** (reported by DMBoard) states demand reached its lowest level in Dey 1404, with the steepest 1404 declines in the south, followed by Tehran and central regions, while northern markets were recovering; host dollar income fell 60%.\[17\]\[18\] This is post-cutoff and based partly on Google search trends for "اجاره ویلا", so it cannot be a model input, but it confirms that 1404 regional dynamics differ from prior years.
- No peer-reviewed or engineering-blog material on search-demand forecasting from Jajiga, Otaghak, Shab, Alibaba.ir or Snapptrip was found in this pass. [Gap acknowledged.]

## 4. Pipeline Recommendations

### 4.1 EDA

**Must-have**
1. **Lead-time distribution:** histogram of (checkin − log_date) weighted by search_count, overall and by city decile, season and Jalali month; quantify share of searches at lead 0, 1–7, 8–30, >30 days.
2. **Search curves:** for each completed check-in, cumulative share of final demand observed at lead h = 0…60; plot median and IQR by city tier, by DOW, holiday vs non-holiday, and Azar 1402 vs Azar 1403.
3. **Pace vs last year:** share of Azar 1404 demand already observed at Aban 30 (from evaluation.csv) versus the share observed at Aban 30 1403 and 1402 for Azar 1403/1402, per city and in total.
4. **Concentration:** cumulative share of total Azar demand by city rank; WAPE weight is volume-weighted, so the top cities (likely Tehran-adjacent northern destinations, Mashhad, Kish, Shiraz, Isfahan) will dominate.
5. **Sparsity:** per city, share of zero (c,t) cells and mean demand; define a "tail" segment.
6. **Anomalies:** rows with log_date > checkin; negative or zero counts; duplicates; single-day spikes > k×median (bot-like); check-ins far in the future; cities appearing late.
7. **Consistency:** overlap of search_data and evaluation.csv (same rows duplicated? different aggregation?), max log_date in each file.

**Nice-to-have**
- DOW effects on log dates (search activity) separately from check-in dates (trip intent); weekly search volume vs Tehran pollution days; Bayesian change-point detection on national weekly searches.

### 4.2 Preprocessing

**Must-have**
1. Parse all dates as Gregorian ISO dates; compute Jalali fields with a tested library (e.g., jdatetime or persiantools) and assert known anchors: 1 Azar 1404 = 2025-11-22, 30 Aban 1404 = 2025-11-21, 1 Azar 1403 = 2024-11-21, 1 Azar 1402 = 2023-11-22. [Own reasoning; anchors derived from published calendars.]
2. Build the complete grid (city × check-in × origin) with explicit zeros.
3. Union search_data and evaluation, dropping exact duplicates; if overlapping keys disagree, keep the evaluation version only after investigating.
4. Apply the censoring rule from 2.4 to all training targets.
5. Winsorise bot-like spikes per city at log-date level (e.g., cap daily searches at a rolling 99.5th percentile) for *features*; keep raw targets unless the spike is clearly artificial and absent from later data. [Own reasoning.]

**Nice-to-have**
- Treat cities with < 90 days of history as "cold start" and predict them from cluster curves and province-level priors.

### 4.3 Feature engineering

All features must be computed from log_date ≤ origin. Must-have unless marked.

- **On-the-books:** O(c,t,o); O split by lead bucket at search time; searches in the last 1/3/7/14 log days for (c,t); same for the city across all check-ins (city search momentum).
- **Pickup velocity and acceleration:** ratio of last-7-day to previous-7-day searches for the city; for the specific check-in.
- **Historical completion ratios:** F(h) by city, by curve-cluster, by DOW and holiday-type, estimated on check-ins completed before the origin (shrunk toward cluster/national values with weight ∝ city volume).
- **Pickup baselines as features:** additive-pickup forecast and multiplicative-pickup forecast for (c,t,o).
- **Last-year features:** demand for the same Jalali date last year, the same Gregorian date, and the date with the same Hijri holiday alignment; last-year O at the same lead; YoY pace = O_this / O_last-year-same-lead.
- **Calendar (check-in):** DOW, Iranian weekend flag (Thu/Fri), official holiday, bridge day, days to/from nearest holiday, holiday-cluster length (e.g., Thu–Fri or Fri–Mon blocks), Shab-e Yalda flag, Jalali month/day.
- **Calendar (origin):** DOW of origin (search activity varies by weekday).
- **Geography:** lat/long, province, coastal flag (Caspian / Persian Gulf), distance to Tehran, Mashhad, Isfahan, Tabriz, Shiraz; climate-zone flag (Nice-to-have).
- **City statistics:** rolling 90/365-day mean demand and zero-share (as-of origin).
- **Regime indicators:** flag for origins/check-ins in 13 June–early August 2025 and other identified breaks (Nice-to-have: let the model learn or simply exclude those origins).
- **Lead time h** and its interactions with city tier.

**Leakage-prone features and safe computation:** target encodings and city means must be expanding-window as-of the origin; curve clusters must be fit on pre-origin data per backtest fold; holiday features may use only the officially published calendar (ad-hoc pollution closures are not known in advance).

### 4.4 Clustering and aggregation

- **Must-have:** share information *without* aggregating outputs — a single global LightGBM, curve-cluster shrinkage of completion ratios, province-level priors.
- **Mechanical cancellation:** cluster WAPE = Σ|Σ errors| / Σy ≤ Σ Σ|errors| / Σy, so any clustering lowers measured WAPE even with zero modelling gain; the assignment explicitly penalises "excessive aggregation", so a reviewer will discount this gain. [Own reasoning.]
- **Decision rule:** submit city-level by default. Consider clustering only the bottom tail (e.g., cities jointly < 1–2% of volume) into province-level clusters if (i) backtest WAPE gain persists across all Aban→Azar replays and (ii) the number of clusters remains close to the number of cities. Because WAPE is volume-weighted, the tail contributes little error anyway, so the expected gain is small. [Own reasoning.]
- **Disaggregation:** if clusters are used for estimation (e.g., curve shape), forecasts should stay at city level; MinT reconciliation (Wickramasuriya, Athanasopoulos & Hyndman, JASA 2019) minimises the trace of the reconciled forecast-error covariance and is the principled tool if you produce both city and province forecasts, but it is a Nice-to-have here.\[19\]\[20\]

### 4.5 Modeling (simple → sophisticated)

1. **M0 – Last-year aligned:** D̂ = D(last year, aligned) × YoY pace factor. Must-have.
2. **M1 – Seasonal naive / recent level:** average of last 4 same-DOW check-ins' final demand (only completed ones). Must-have.
3. **M2 – Additive pickup:** D̂ = O + median historical pickup at lead h for city (shrunk). Must-have.
4. **M3 – Multiplicative pickup:** D̂ = O / F̂(h), with F̂ shrunk and floored; blend with M2 when O is small. Must-have.
5. **M4 – Global LightGBM on remaining pickup R.** Objectives to compare: L1 (regression_l1), quantile α = 0.5, Tweedie (variance power 1.1–1.5), Poisson. Must-have.
6. **M5 – Ensemble:** weighted blend of M2/M3/M4 (weights from backtests), optionally per lead bucket. Must-have.
7. **M6 – Horizon-bucket models** (1–7, 8–14, 15–30) à la Favorita/Recruit. Nice-to-have.
8. **M7 – Deep learning** (DeepAR/TFT). Nice-to-have, diversity only.

**Loss/bias notes:**
- Mean-targeting objectives (Tweedie, Poisson, L2) systematically over-predict in WAPE terms for right-skewed cells; fit a single multiplicative correction on backtests. [Own reasoning.]
- Log-target L2 regression estimates the geometric mean (closer to the median), which is reasonably aligned with WAPE but under-predicts the mean; if using it, check bias on backtests rather than applying the textbook exp(σ²/2) correction blindly. [Own reasoning.]
- **Predict R, not D:** O is exact, so modelling R removes irreducible noise from the target and lets the model specialise on lead-time dynamics. Run the D-target ablation in the report to show this. [Own reasoning.]
- **Post-hoc calibration:** floor predictions at O; fit one scale factor per lead bucket on Aban→Azar backtests; compare evaluation.csv's 1404 pace vs prior years as a sanity check on the overall level.

### 4.6 Evaluation and validation

**Must-have**
1. **Rolling-origin backtests:** origins at each Jalali month-end over the last 12–18 months with complete targets; for each, forecast all check-ins of the next month; retrain per fold using only pre-origin data (expanding window).
2. **Seasonal anchor folds:** Aban 30 1402 → Azar 1402 and Aban 30 1403 → Azar 1403 reported separately; tune hyperparameters on non-final folds, report the latest fold as untouched hold-out.
3. **Breakdowns:** WAPE by city (top 20 and tail), by lead bucket, by check-in DOW, holiday vs non-holiday; contribution of each city to total absolute error.
4. **Bias:** Σŷ/Σy per fold and per lead bucket; target |bias| < 3–5%. [Own reasoning.]
5. **Model selection:** pick the model/ensemble with the best mean WAPE across Azar folds *and* acceptable worst-fold WAPE; prefer simpler if within ~1%.

**Nice-to-have**
- Prediction intervals via quantile LightGBM (α = 0.1/0.9) or residual bootstrapping by lead bucket; report empirical coverage on backtests.

### 4.7 Reporting and what interviewers look for

[Own reasoning throughout.]
- **Stand-out elements:** a one-page diagram of the as-of snapshot design; a baseline ladder table (M0→M5) showing the incremental value of each step; explicit leakage checklist; honest limitations (regime shifts, unknown closures).
- **Common candidate mistakes:** random train/test split; predicting D from features that include post-cutoff searches; ignoring evaluation.csv's observed part; summing O and a full-D prediction (double counting); Jalali/Gregorian off-by-one errors; clustering everything into a handful of groups to "win" WAPE; non-reproducible code (hard-coded paths, missing seeds, unpinned requirements).
- **Interpretability:** SHAP/feature-importance by lead bucket, showing that O and completion ratios dominate at short leads while calendar and last-year features dominate at long leads.

## 5. Leakage Checklist

| # | Leakage scenario | How it happens | Prevention |
|---|---|---|---|
| 1 | Post-origin searches in features | Aggregating all rows for (c,t) regardless of log_date | Filter log_date ≤ origin before every feature computation; unit test that features are invariant to deleting future rows |
| 2 | Complete demand for still-open check-ins | Using D(c,t′) for t′ > origin − k as "last week's demand" | Lag features only from check-ins whose windows were complete at the origin |
| 3 | Right-censored targets | Training on check-ins whose search window extends beyond data end | Censoring rule in 2.4 |
| 4 | Full-history target encodings | City mean demand computed on all years | Expanding-window encodings as-of origin |
| 5 | Full-history completion curves | F(h) estimated including check-ins after origin | Recompute curves per fold |
| 6 | Clustering on full data | Cities clustered by full-history curves | Fit clustering per fold on pre-origin data; freeze for inference |
| 7 | Random K-fold | Rows from the same check-in period in train and test | Time-based folds only; group by origin |
| 8 | Overlapping origins | Daily origins give near-duplicate rows straddling fold boundary | Gap ≥ 30 days between last training origin's target window and test origin |
| 9 | Hyperparameter tuning on test | Picking parameters on the Azar 1403 fold reported as final | Nested: tune on earlier folds, report latest untouched |
| 10 | Calibration on Azar 1404 | Scaling to match evaluation.csv totals using knowledge of post-cutoff searches | Calibrate only on backtests; evaluation.csv contains only pre-cutoff rows, use it as features only |
| 11 | Ad-hoc closures as features | Using actual pollution closure dates of Azar 1404 | Only use calendar known at origin; at most a "pollution season" prior |
| 12 | Normalisation on full data | Scalers fitted on all rows | Fit per fold on training rows (trees mostly need none) |
| 13 | Growth/trend features using future | YoY ratio computed with completed future months | As-of computation only |
| 14 | Duplicate rows across files | Same searches counted in search_data and evaluation | Deduplicate before computing O |
| 15 | Feature selection on full data | Choosing features by correlation with full-history targets | Select within folds |

## 6. Iran-Specific Calendar and Context Notes for Azar 1404

### 6.1 Verified date conversions

| Item | Jalali | Gregorian | Day |
|---|---|---|---|
| Forecast cutoff | 30 Aban 1404 | 21 Nov 2025 | Friday |
| Azar 1404 window | 1–30 Azar 1404 | 22 Nov – 21 Dec 2025 | Sat → Sun |
| Azar 1403 window | 1–30 Azar 1403 | 21 Nov – 20 Dec 2024 | Thu → Fri |
| Azar 1402 window | 1–30 Azar 1402 | 22 Nov – 21 Dec 2023 | Wed → Thu |

The Azar 1404 ↔ 22 Nov–21 Dec 2025 mapping is confirmed by several published calendars (e.g., Kavantamin, Proone).\[21\]\[22\] The 1403 offset by one day comes from the Jalali leap year 1403; always convert with a library and assert the anchors above. [Own reasoning for the leap-year explanation.]

### 6.2 Official holidays and lunar-shift alignment

| Year | Fatima's martyrdom (3 Jumada al-Thani) | Gregorian | DOW | Implication |
|---|---|---|---|---|
| 1402 | 26 Azar 1402 | 17 Dec 2023 | Sunday | Isolated Sunday holiday; Sat bridge possible |
| 1403 | 15 Azar 1403 | 5 Dec 2024 | Thursday | Natural Thu–Fri long weekend |
| 1404 | 3 Azar 1404 | 24 Nov 2025 | Monday | Fri 21 Nov – Mon 24 Nov with Sat/Sun bridge days; lead time only 3 days at cutoff\[22\]\[23\] |

- Multiple Persian news outlets confirm that 3 Azar 1404 is the only official non-Friday holiday in Azar 1404.\[23\]\[24\]\[25\]\[26\] A widely circulated headline claiming "Sunday and Monday next week are holidays" was clickbait: the same article states that only Monday 3 Azar is an official holiday and Sunday 2 Azar remains a working day nationally.\[27\] Sunday 2 Azar closures were local (e.g., offices and schools in Tabriz and several East Azerbaijan cities, plus school closures in Mashhad and elsewhere) for pollution and influenza.\[28\]\[29\]\[30\]
- The holiday is defined in the Hijri calendar (3 Jumada al-Thani, established by a 1378 law) and moves roughly 11 days earlier each Jalali year, so it falls on different Jalali days and weekdays in each Azar; align YoY features on the holiday, not on Jalali day-of-month.\[27\]\[31\]\[32\]
- **Non-holiday occasions:** 20 Azar 1404 (11 Dec 2025) is Fatima's birthday / Women's & Mother's Day (not a holiday);\[21\]\[25\] Shab-e Yalda is the night of 30 Azar — Sun 21 Dec 2025 in 1404, Fri 20 Dec 2024 in 1403, Thu 21 Dec 2023 in 1402. Yalda is a family-visiting night, so check-in demand may dip or shift; the effect is different when it falls on the weekend (1402, 1403) vs a Sunday (1404). [Own reasoning; verify in EDA.]

### 6.3 Weekend rules and their 2024–2025 changes

- Friday is the official weekend; many government offices are closed or half-day on Thursday.\[33\]\[34\]\[35\]
- In May 2024 parliament voted (136–66) to make Saturday the second weekend day; the Guardian Council rejected it and returned it to parliament.\[35\]\[36\]\[37\]
- In March 2025 parliament voted for Thursday as the second weekend day; in May 2025 it re-approved the bill with a 42.5-hour week to meet Guardian Council objections. As of autumn 2025 the amendment to Article 87 was still not final; the Expediency Council's supervisory board had outstanding objections, and the wording had been softened from "obliged" to "permitted."\[36\]\[38\]\[39\]\[40\]\[41\]\[42\]\[43\]
- In practice, the Interior Ministry ordered Thursday office closures nationwide until 31 Shahrivar 1404 for energy saving; in autumn 1404 several provinces extended Thursday closures or remote work, and on 9 Azar 1404 Tehran province counties moved offices to remote work on Thursdays for pollution and energy reasons.\[44\]\[45\]\[46\]\[47\]\[48\]\[49\]
- *Implication:* Thursday check-ins in 1404 may behave more like weekend days than in 1402; include a "Thursday-closure regime" indicator by origin date. [Own reasoning.]

### 6.4 Pollution and cold closures (short-notice trip triggers)

| Year | Tehran closures in Azar | Gregorian |
|---|---|---|
| 1402 | School-only online days: 11, 13, 14–16, 28–30 Azar; offices open | 2, 4, 5–7, 19–21 Dec 2023\[50\]\[51\]\[52\]\[53\]\[54\] |
| 1403 | 18–19 Azar schools online, offices at 50%; 21–22 Azar schools, universities and offices closed; 25–28 Azar closures for cold/energy shortage | 8–9 Dec, 11–12 Dec, 15–18 Dec 2024\[55\]\[56\]\[57\]\[58\] |
| 1404 | Kindergartens closed 1–5 Azar; schools/universities online and offices remote at managers' discretion 4–5 and 8 Azar, extended to 10 Azar; normal from 12 Azar; primary schools online 15–16 Azar | 22–26 Nov, 25–26 & 29 Nov–1 Dec, 3 Dec, 6–7 Dec 2025\[59\]\[60\]\[61\]\[62\]\[63\] |

- At the cutoff (30 Aban 1404), news already reported AQI above 150 at 12 Tehran monitoring points and an emergency committee meeting, so a pollution episode was visible in advance; recent search velocity should capture the early reaction.\[64\] [Own reasoning.]
- Closures announced after the cutoff cannot be features, but they explain backtest residuals; in 1403 the closures were full office closures (a stronger travel trigger) whereas in 1402 they were mostly school-only.\[50\]\[57\]\[65\]\[66\]

### 6.5 Seasonality, geography and structural breaks

- Azar is late autumn: Caspian-coast (Gilan, Mazandaran) demand is driven by short weekend trips from Tehran; southern warm-winter destinations (Kish, Qeshm, Bandar Abbas) enter their high season. [Own reasoning; verify in EDA.]
- **June 2025 war:** Iran closed its airspace on 13 June 2025; ceasefire on 24 June; phased reopening from 26 June; most airports resumed daytime operations in early July (Isfahan and Tabriz later, Tabriz on 5 July); on 17 July Iran's Civil Aviation Organization said all airports were back in service except Mehrabad, which remained "on a restricted schedule of 4:00 a.m. to 7:00 p.m.", and on Saturday 2 August 2025 the CAO lifted all remaining restrictions, stating "From now on, all airlines and travel agencies can once again offer 24-hour flight services and ticket sales."
- **1404 regional divergence:** Jabama's report (post-cutoff) describes the south as the weakest region of 1404 and the north as recovering — supports region-specific trend features and shorter training windows.\[17\]
- **Detection:** change-point tests on weekly national and regional search totals; compare lead-time distributions by quarter (Airbnb found lead-time compositions shift persistently after shocks).\[10\]

## 7. Risks, Limitations, and Open Questions

1. **Does search_data end exactly on Aban 30 1404, and does evaluation.csv overlap it?** Determines censoring and double counting.
2. **How common are log_date > checkin rows?** They are part of "demand across all log dates"; if material, the remaining pickup includes post-check-in searches.
3. **Is 1404 pace different from 1402/1403?** If observed-to-date for Azar 1404 is far below last year at the same lead, last-year features must be down-weighted.
4. **Lead-time compression after the war:** test whether 1404 curves complete faster; if so, multiplicative pickup with old curves will over-forecast.
5. **Product/logging changes** (e.g., flexible-date search) may inflate counts per user; look for level shifts.
6. **Aggregation penalty is unknown:** city-level submission avoids the risk; report a sensitivity table if clusters are tested.
7. **Unknown post-cutoff shocks** (pollution closures, internet disruptions, security events) are irreducible; quantify with intervals.
8. **Bot traffic:** verify whether spikes persist and coincide with real events before removing them.
9. **Unverified details:** exact Tehran closure dates on 12, 19 and 27 Azar 1402 and the scope of Tehran-city Thursday remote work in 1404 rely on secondary news snippets.

## 8. Suggested Work Plan

1. Load data; assert schema, date ranges and Jalali anchors; deduplicate across files (½ day).
2. Build the complete grid and the as-of snapshot generator with a unit test proving no post-origin rows are used (1 day).
3. EDA: lead-time distribution, search curves, concentration, sparsity, anomalies, YoY pace for Azar 1402/1403/1404 (1 day).
4. Implement baselines M0–M3 and the rolling-origin backtest harness; produce the first WAPE table (1 day).
5. Feature engineering per 4.3 with as-of computation; LightGBM on R with L1, quantile, Tweedie and Poisson objectives (1–2 days).
6. Ensemble, bias calibration per lead bucket, ablations (R vs D target, training-window length, regime exclusion) (1 day).
7. Optional: tail-only clustering test; quantile intervals (½ day).
8. Final fit at origin 21 Nov 2025; produce results.csv with cluster_code = city_code, Gregorian check-in and predicted_demand ≥ observed; sanity-check totals vs pace (½ day).
9. Write the PDF report: framing, snapshot diagram, backtest tables, error decomposition, calendar notes, leakage checklist, limitations; pin requirements.txt and run end-to-end from a clean environment (1 day).

## 9. Sources

Sources are attributed inline throughout this report (named authors, journals, companies and outlets). The principal evidence base comprises: Weatherford & Kimes (2003, IJF); Weatherford, Kimes & Scott (2001, Cornell HRA Quarterly); Lee (1990, MIT FTL Report R90-5); Weatherford (2016, JRPM); Viverit et al. (2023, IJHM) and Contessi et al. (2024, IJHM 121:103802); Das, Chadha & Banerjee (2021, JRPM 20:351–367); Airbnb's engineering blog and research papers on lead-time dynamics; Bojer & Meldgaard's review of Kaggle forecasting competitions (arXiv 2009.07701); M5 competition write-ups; Wickramasuriya, Athanasopoulos & Hyndman (2019, JASA); Persian news coverage of the 1402–1404 calendars, holidays and closures (Eghtesad Online, Bahesab, Hamshahri Online, Asriran, Afkar News, Mehr, Tabnak, Jamaran and others); New Arab, IFP News and Tehran Times on weekend legislation; Al Arabiya, China Daily, Anadolu and Anewz on the 2025 airspace closure; Digiato and DMBoard on Jabama.

## Sources

1. [(PDF) A Comparison of Forecasting Methods for Hotel Revenue Management](https://www.researchgate.net/publication/222332655_A_Comparison_of_Forecasting_Methods_for_Hotel_Revenue_Management)
2. [Hotel Revenue Forecasting Methods](https://www.scribd.com/document/458543972/Weatherford)
3. [Kaggle forecasting competitions: An overlooked learning opportunity](https://arxiv.org/pdf/2009.07701)
4. [فوری / تکلیف تعطیلی تهران مشخص شد + جزییات](https://www.eghtesadonline.com/fa/news/2102335/%D9%81%D9%88%D8%B1%DB%8C-%D8%AA%DA%A9%D9%84%DB%8C%D9%81-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%85%D8%B4%D8%AE%D8%B5-%D8%B4%D8%AF-%D8%AC%D8%B2%DB%8C%DB%8C%D8%A7%D8%AA)
5. [(PDF) A comparison of forecasting methods for hotel revenue management](https://www.academia.edu/50176127/A_comparison_of_forecasting_methods_for_hotel_revenue_management)
6. [Larry Weatherford - Google Scholar](https://scholar.google.com/citations?user=mpwtiUMAAAAJ&hl=en)
7. [ANALYZING THE USE OF AN ADVANCE BOOKING CURVE IN FORECASTING HOTEL RESERVATIONS](https://faculty.sites.iastate.edu/ytpoon/files/inline-files/JTTM%202015.pdf)
8. [The history of forecasting models in revenue management](https://link.springer.com/article/10.1057/rpm.2016.18)
9. [Learning Market Dynamics for Optimal Pricing](https://medium.com/airbnb-engineering/learning-market-dynamics-for-optimal-pricing-97cffbcc53e3)
10. [The Airbnb Tech Blog](https://thenote.app/post/en/rss-the-airbnb-tech-blog-medium-93qsfye4ef)
11. [When history fails you, borrow from geography](https://airbnb.tech/data/when-history-fails-you-borrow-from-geography/)
12. [Lead Times in Flux: Analyzing Airbnb Booking Dynamics During Global Upheavals (2018-2022)](https://arxiv.org/html/2501.10535v1)
13. [Comparative Analysis and Distributional Fitting of Compositional ...](https://airbnb.tech/wp-content/uploads/sites/19/2025/10/Comparative_Analysis_and_Distributional_Fitting_of_Compositional_Lead_Time_Distributions_in_Hospitality_Booking_Data-2.pdf)
14. [21st Place Solution (Nodalpoints)](https://www.kaggle.com/c/m5-forecasting-accuracy/discussion/164685)
15. [Demand Forecasting in Python: Baselines, Honest Backtests and the Leaks That Fake Accuracy - DEV Community](https://dev.to/alexandrav/demand-forecasting-in-python-baselines-honest-backtests-and-the-leaks-that-fake-accuracy-39kj)
16. [رونمایی از قابلیت‌های جدید جاباما در تابستان ۱۴۰۴](https://digiato.com/iran-technology-news/unveiling-new-jabama-capabilities-summer-1404)
17. [تقاضا برای رزرو اقامتگاه](https://iranianstartup.com/%D8%AA%D9%82%D8%A7%D8%B6%D8%A7-%D8%A8%D8%B1%D8%A7%DB%8C-%D8%B1%D8%B2%D8%B1%D9%88-%D8%A7%D9%82%D8%A7%D9%85%D8%AA%DA%AF%D8%A7%D9%87-%DA%A9%D8%A7%D9%87%D8%B4-%DB%8C%D8%A7%D9%81%D8%AA/)
18. [درآمد دلاری میزبان‌های جاباما ۶۰٪ کاهش یافته اما در دو هفته اخیر، نرخ اشغال اقامتگاه‌ها ۴۳٪ رشد کرد - دی‌ام برد | DMBoard](https://dmboard.media/news/jabama-report-dey1404/)
19. [Optimal forecast reconciliation for hierarchical and grouped time series through trace minimization](https://robjhyndman.com/publications/mint/)
20. [Properties of point forecast reconciliation approaches](https://arxiv.org/pdf/2103.11129)
21. [کاملترین تقویم آذر 1404، مناسبت ها و تعطیلات رسمی تقویم آذر ماه 1404](https://kavantamin.com/mag/%D9%85%D9%86%D8%A7%D8%B3%D8%A8%D8%AA-%D9%87%D8%A7-%D9%88-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%D8%A7%D8%AA-%D8%B1%D8%B3%D9%85%DB%8C-%D8%AA%D9%82%D9%88%DB%8C%D9%85-%D8%A2%D8%B0%D8%B1%D9%85%D8%A7%D9%87-1404/)
22. [مهمترین رویدادها و مناسبت های تقویم آذر 1404](https://proone.ir/%D8%AA%D9%82%D9%88%DB%8C%D9%85-%D8%A2%D8%B0%D8%B1-1404-%D8%AF%D8%B1-%DB%8C%DA%A9-%D9%86%DA%AF%D8%A7%D9%87/)
23. [تعطیلی رسمی فردا؛ ۳ آذر ۱۴۰۴ سراسر کشور تعطیل شد](https://www.fartaknews.com/%D8%A8%D8%AE%D8%B4-%D8%A7%D8%AC%D8%AA%D9%85%D8%A7%D8%B9%DB%8C-78/541864-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%B1%D8%B3%D9%85%DB%8C-%D9%81%D8%B1%D8%AF%D8%A7-%D8%A2%D8%B0%D8%B1-%D8%B3%D8%B1%D8%A7%D8%B3%D8%B1-%DA%A9%D8%B4%D9%88%D8%B1-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
24. [تقویم آذر 1404؛ تعطیلی ها، مناسبت ها و روزهای قمر در عقرب](https://www.delgarm.com/5kvpllx.a367384)
25. [تقویم آذر 1404 با مناسبت ها و تعطیلی رسمی + عکس تقویم آذر 1404 - ستاره](https://setare.com/fa/news/759731/%D8%AA%D9%82%D9%88%DB%8C%D9%85-%D8%A2%D8%B0%D8%B1-%D8%A8%D8%A7-%D9%85%D9%86%D8%A7%D8%B3%D8%A8%D8%AA-%D9%87%D8%A7/)
26. [تقویم آذر 1404 چند روز تعطیلات داره؟+ مناسبت های مهم](https://namnak.com/azar-month-calendar.p112546)
27. [فوری/ یکشنبه و دوشنبه هفته آینده تعطیل شد](https://www.eghtesadonline.com/fa/news/2101230/%D9%81%D9%88%D8%B1%DB%8C-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%D9%88-%D8%AF%D9%88%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D9%81%D8%AA%D9%87-%D8%A2%DB%8C%D9%86%D8%AF%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
28. [مدارس و ادارات کدام استان‌ها یکشنبه ۲ آذر تعطیل یا غیرحضوری است؟](https://www.yjc.ir/fa/news/9028241/%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D9%88-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%DA%A9%D8%AF%D8%A7%D9%85-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86%E2%80%8C%D9%87%D8%A7-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%DB%B2-%D8%A2%D8%B0%D8%B1-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%DB%8C%D8%A7-%D8%BA%DB%8C%D8%B1%D8%AD%D8%B6%D9%88%D8%B1%DB%8C-%D8%A7%D8%B3%D8%AA)
29. [وضعیت تعطیلی ادارات و مدارس فردا یکشنبه در استان‌های سراسر کشور](https://snn.ir/fa/news/1334829/%D9%88%D8%B6%D8%B9%DB%8C%D8%AA-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D9%88-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D9%81%D8%B1%D8%AF%D8%A7-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%D8%AF%D8%B1-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86%E2%80%8C%D9%87%D8%A7%DB%8C-%D8%B3%D8%B1%D8%A7%D8%B3%D8%B1-%DA%A9%D8%B4%D9%88%D8%B1)
30. [فوری/ اطلاعیه تعطیلی ادارات و مدارس فردا یکشنبه ۲ آذر ۱۴۰۴](https://www.eghtesadonline.com/fa/news/2101902/%D9%81%D9%88%D8%B1%DB%8C-%D8%A7%D8%B7%D9%84%D8%A7%D8%B9%DB%8C%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D9%88-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D9%81%D8%B1%D8%AF%D8%A7-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%DB%B2-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B4)
31. [یک تعطیلی به تقویم اضافه شد](https://www.fardanews.com/%D8%A8%D8%AE%D8%B4-%D8%AC%D8%A7%D9%85%D8%B9%D9%87-80/1330863-%DB%8C%DA%A9-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A8%D9%87-%D8%AA%D9%82%D9%88%DB%8C%D9%85-%D8%A7%D8%B6%D8%A7%D9%81%D9%87-%D8%B4%D8%AF)
32. [۱۵ آذر تعطیل رسمی اعلام شد](https://nabzebourse.com/fa/news/87867/%DB%B1%DB%B5-%D8%A2%D8%B0%D8%B1-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B1%D8%B3%D9%85%DB%8C-%D8%A7%D8%B9%D9%84%D8%A7%D9%85-%D8%B4%D8%AF)
33. [Iranian Parliament Votes To Add Saturday As Second Official Weekend Day - Iran Front Page](https://ifpnews.com/iranian-parliament-saturday-second-official-weekend-day/)
34. [Iran lawmakers vote for reducing weekly working hours 40](https://www.sharghdaily.com/Section-politics-6/979717-iran-lawmakers-vote-for-reducing-weekly-working-hours)
35. [Iranian press review: Authorities face backlash for allowing Turkish drone into airspace](https://www.middleeasteye.net/news/iranian-press-review-authorities-under-fire-allowing-turkish-spy-drone-iran-airspace)
36. [Parliament votes for Thursdays to become Iran’s 2nd weekend day - Tehran Times](https://www.tehrantimes.com/news/510549/Parliament-votes-for-Thursdays-to-become-Iran-s-2nd-weekend-day)
37. [Iran lawmakers back switch to Friday–Saturday weekend](https://www.newarab.com/news/iran-lawmakers-back-switch-friday-saturday-weekend)
38. [اصرار مجلس بر تعطیلی پنجشنبه‌ها و کاهش ساعت اداری کارکنان دولت](https://aftabnews.ir/fa/news/990085/%D8%A7%D8%B5%D8%B1%D8%A7%D8%B1-%D9%85%D8%AC%D9%84%D8%B3-%D8%A8%D8%B1-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87%E2%80%8C%D9%87%D8%A7-%D9%88-%DA%A9%D8%A7%D9%87%D8%B4-%D8%B3%D8%A7%D8%B9%D8%AA-%D8%A7%D8%AF%D8%A7%D8%B1%DB%8C-%DA%A9%D8%A7%D8%B1%DA%A9%D9%86%D8%A7%D9%86-%D8%AF%D9%88%D9%84%D8%AA)
39. [جزئیات تغییر و اصلاح لایحه تعطیلی «پنج‌شنبه‌ها» - تابناک](https://www.tabnak.ir/fa/news/1306313/%D8%AC%D8%B2%D8%A6%DB%8C%D8%A7%D8%AA-%D8%AA%D8%BA%DB%8C%DB%8C%D8%B1-%D9%88-%D8%A7%D8%B5%D9%84%D8%A7%D8%AD-%D9%84%D8%A7%DB%8C%D8%AD%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%E2%80%8C%D8%B4%D9%86%D8%A8%D9%87%E2%80%8C%D9%87%D8%A7)
40. [ایراد شورای نگهبان به مصوبه تعطیلی پنجشنه‌ها رفع شد](https://donya-e-eqtesad.com/%D8%A8%D8%AE%D8%B4-%D8%B3%D8%A7%DB%8C%D8%AA-%D8%AE%D9%88%D8%A7%D9%86-62/4181179-%D8%A7%DB%8C%D8%B1%D8%A7%D8%AF-%D8%B4%D9%88%D8%B1%D8%A7%DB%8C-%D9%86%DA%AF%D9%87%D8%A8%D8%A7%D9%86-%D8%A8%D9%87-%D9%85%D8%B5%D9%88%D8%A8%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D9%87-%D9%87%D8%A7-%D8%B1%D9%81%D8%B9-%D8%B4%D8%AF)
41. [اصلاح لایحه تعطیلی پنجشنبه‌ها و کاهش ساعت کاری برای تامین نظر شورای نگهبان - پایگاه خبری اختبار](https://www.ekhtebar.ir/%D8%A7%D8%B5%D9%84%D8%A7%D8%AD-%D9%84%D8%A7%DB%8C%D8%AD%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87%D9%87%D8%A7-%D9%88-%DA%A9%D8%A7%D9%87%D8%B4/)
42. [آخرین وضعیت تعطیلی پنجشنبه‌ها در سال ۱۴۰۴](https://milli.gold/news/%D8%A2%D8%AE%D8%B1%DB%8C%D9%86-%D9%88%D8%B6%D8%B9%DB%8C%D8%AA-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87%D9%87%D8%A7-%D8%AF%D8%B1-%D8%B3%D8%A7%D9%84/)
43. [Iranian Parliament Reapproves Reduced Working Hours, Thursday Closures To Address Guardian Council Concerns - Iran Front Page](https://ifpnews.com/iranian-parliament-reduced-working-hours-thursday-closures-guardian-council-concerns/)
44. [مجلس، تعطیلی پنجشنبه‌ها را تصویب کرد](https://ensafnews.com/593330/%D9%85%D8%AC%D9%84%D8%B3%D8%8C-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87%D9%87%D8%A7-%D8%B1%D8%A7-%D8%AA%D8%B5%D9%88%DB%8C%D8%A8-%DA%A9%D8%B1%D8%AF/)
45. [نامه وزارت کشور درباره تعطیلی ادارات، بانک‌ها، بیمه‌ها و شهرداری‌ها در روزهای پنجشنبه - پایگاه خبری اختبار](https://www.ekhtebar.ir/%D9%86%D8%A7%D9%85%D9%87-%D9%88%D8%B2%D8%A7%D8%B1%D8%AA-%DA%A9%D8%B4%D9%88%D8%B1-%D8%AF%D8%B1%D8%A8%D8%A7%D8%B1%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA%D8%8C/)
46. [جزئیات تعطیلی و دورکاری پنجشنبه ها در استان های مختلف تا پایان ۱۴۰۴](https://shahrebours.com/%D8%AC%D8%B2%D8%A6%DB%8C%D8%A7%D8%AA-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%88-%D8%AF%D9%88%D8%B1%DA%A9%D8%A7%D8%B1%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D8%A7-%D8%AF)
47. [🟥 «اطلاعیه رسمی: ادارات ۱۶ استان تا پایان سال پنج‌شنبه‌ها تعطیل خواهند بود»](https://apahkam.ir/%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D8%A7/)
48. [فوری/ ادارات شهرستان‌های تهران پنجشنبه ها دورکار شدند](https://donya-e-eqtesad.com/%D8%A8%D8%AE%D8%B4-%D8%B3%D8%A7%DB%8C%D8%AA-%D8%AE%D9%88%D8%A7%D9%86-62/4232921-%D9%81%D9%88%D8%B1%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%B4%D9%87%D8%B1%D8%B3%D8%AA%D8%A7%D9%86-%D9%87%D8%A7%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D8%A7-%D8%AF%D9%88%D8%B1%DA%A9%D8%A7%D8%B1-%D8%B4%D8%AF%D9%86%D8%AF)
49. [موافقت استاندار با دورکاری ادارات شهرستان‌های تهران در روزهای پنجشنبه - خبرگزاری مهر](https://www.mehrnews.com/news/6673353/%D9%85%D9%88%D8%A7%D9%81%D9%82%D8%AA-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86%D8%AF%D8%A7%D8%B1-%D8%A8%D8%A7-%D8%AF%D9%88%D8%B1%DA%A9%D8%A7%D8%B1%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%B4%D9%87%D8%B1%D8%B3%D8%AA%D8%A7%D9%86-%D9%87%D8%A7%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%AF%D8%B1-%D8%B1%D9%88%D8%B2%D9%87%D8%A7%DB%8C)
50. [وضعیت تعطیلی ادارات تهران دوشنبه ۱۳ آذر به علت آلودگی هوا](https://www.delgarm.com/%D9%88%D8%B6%D8%B9%DB%8C%D8%AA-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%AF%D9%88%D8%B4%D9%86%D8%A8%D9%87-13-%D8%A2%D8%B0%D8%B1-%D8%A8%D9%87-%D8%B9%D9%84%D8%AA-%D8%A2%D9%84%D9%88%D8%AF%DA%AF%DB%8C-%D9%87%D9%88%D8%A7.a304310)
51. [مدارس استان تهران تا پایان هفته تعطیل شد](https://tabnak.ir/fa/news/1208415/%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%AA%D8%A7-%D9%BE%D8%A7%DB%8C%D8%A7%D9%86-%D9%87%D9%81%D8%AA%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
52. [مدارس تهران تعطیل شد، فردا (13 آذر 1402)](https://www.jamaran.news/%D8%A8%D8%AE%D8%B4-%D8%AC%DB%8C-%D9%BE%D9%84%D8%A7%D8%B3-70/1615805-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D9%87%D8%AF%D9%87%D8%A7%DB%8C-%DA%A9%D9%88%D8%AF%DA%A9-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%A7%D8%A8%D8%AA%D8%AF%D8%A7%DB%8C%DB%8C-%D9%85%D8%AA%D9%88%D8%B3%D8%B7-%D8%AF%D9%88%D8%B1%D9%87-%D8%A7%D9%88%D9%84-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%81%D8%B1%D8%AF%D8%A7-%D8%A2%D8%B0%D8%B1)
53. [آخرین جزئیات تعطیلی مدارس تهران؛ فردا یکشنبه (آذر ۱۴۰۲) - ایمنا](https://www.imna.ir/news/708780/%D8%A2%D8%AE%D8%B1%DB%8C%D9%86-%D8%AC%D8%B2%D8%A6%DB%8C%D8%A7%D8%AA-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%81%D8%B1%D8%AF%D8%A7-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B2)
54. [کلیه مدارس تهران و البرز «غیرحضوری» شد](https://tabnak.ir/fa/news/1211114/%DA%A9%D9%84%DB%8C%D9%87-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%88-%D8%A7%D9%84%D8%A8%D8%B1%D8%B2-%D8%BA%DB%8C%D8%B1%D8%AD%D8%B6%D9%88%D8%B1%DB%8C-%D8%B4%D8%AF)
55. [تعطیلی مدارس تهران به دلیل آلودگی هوا در روزهای 18 و 19 آذر](https://www.ghatreh.com/news/nn14030920905010413568/%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%AF%D9%84%DB%8C%D9%84-%D8%A2%D9%84%D9%88%D8%AF%DA%AF%DB%8C-%D9%87%D9%88%D8%A7-%D8%B1%D9%88%D8%B2%D9%87%D8%A7%DB%8C-%D8%A2%D8%B0%D8%B1-%D8%AF%D8%B1%D8%B5%D8%AF-%DA%A9%D8%A7%D8%B1%DA%A9%D9%86%D8%A7%D9%86)
56. [آموزش غیرحضوری مدارس، تعطیلی دانشگاه ها، ادارات و بانک ها در استان تهران - خبرگزاری مهر](https://www.mehrnews.com/news/6318187/%D8%A2%D9%85%D9%88%D8%B2%D8%B4-%D8%BA%DB%8C%D8%B1%D8%AD%D8%B6%D9%88%D8%B1%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%AF%D8%A7%D9%86%D8%B4%DA%AF%D8%A7%D9%87-%D9%87%D8%A7-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D9%88-%D8%A8%D8%A7%D9%86%DA%A9-%D9%87%D8%A7-%D8%AF%D8%B1)
57. [فوری / اطلاعیه تعطیلی مدارس تهران فردا ۲۱ آذر ۱۴۰۳](https://www.eghtesadonline.com/fa/news/2024507/%D9%81%D9%88%D8%B1%DB%8C-%D8%A7%D8%B7%D9%84%D8%A7%D8%B9%DB%8C%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%81%D8%B1%D8%AF%D8%A7-%DB%B2%DB%B1-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3)
58. [فوری / تعطیلی مدارس تهران فردا ۲۸ آذر ۱۴۰۳](https://www.eghtesadonline.com/fa/news/2025859/%D9%81%D9%88%D8%B1%DB%8C-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%81%D8%B1%D8%AF%D8%A7-%DB%B2%DB%B8-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3)
59. [فوری / اطلاعیه تعطیلی ادارات فردا یکشنبه ۲ آذر ۱۴۰۴ + به‌روزرسانی لحظه‌ای](https://www.eghtesadonline.com/fa/news/2101924/%D9%81%D9%88%D8%B1%DB%8C-%D8%A7%D8%B7%D9%84%D8%A7%D8%B9%DB%8C%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D9%81%D8%B1%D8%AF%D8%A7-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%DB%B2-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B4-%D8%A8%D9%87%E2%80%8C%D8%B1%D9%88%D8%B2%D8%B1%D8%B3%D8%A7%D9%86%DB%8C-%D9%84%D8%AD%D8%B8%D9%87%E2%80%8C%D8%A7%DB%8C)
60. [مدارس و دانشگاه‌های تهران غیرحضوری شد، دورکاری ادارات با نظر مدیران - خبرگزاری مهر](https://www.mehrnews.com/news/6670894/%D9%85%D8%B1%D8%A7%DA%A9%D8%B2-%D8%A2%D9%85%D9%88%D8%B2%D8%B4%DB%8C-%D8%A8%D8%B1%D8%AE%DB%8C-%D8%B4%D9%87%D8%B1-%D9%87%D8%A7%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%85%D8%AC%D8%A7%D8%B2%DB%8C-%D8%B4%D8%AF-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%AF%D9%88%D8%B1%DA%A9%D8%A7%D8%B1)
61. [تعیین تکلیف تعطیلی مدارس تهران/ابتدایی تعطیل شد - تابناک](https://www.tabnak.ir/fa/news/1344112/%D8%AA%D8%B9%DB%8C%DB%8C%D9%86-%D8%AA%DA%A9%D9%84%DB%8C%D9%81-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86%D8%A7%D8%A8%D8%AA%D8%AF%D8%A7%DB%8C%DB%8C-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
62. [مدارس و دانشگاه‌های تهران تعطیل شد/ وضعیت فعالیت ادارات، بانک‌ها و اصناف اعلام شد](https://donya-e-eqtesad.com/%D8%A8%D8%AE%D8%B4-%D8%B3%D8%A7%DB%8C%D8%AA-%D8%AE%D9%88%D8%A7%D9%86-62/4231216-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AF%D8%A7%D9%86%D8%B4%DA%AF%D8%A7%D9%87-%D9%87%D8%A7%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF-%D9%88%D8%B6%D8%B9%DB%8C%D8%AA-%D9%81%D8%B9%D8%A7%D9%84%DB%8C%D8%AA-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%A8%D8%A7%D9%86%DA%A9-%D9%87%D8%A7-%D8%A7%D8%B5%D9%86%D8%A7%D9%81-%D8%A7%D8%B9%D9%84%D8%A7%D9%85-%D8%B4%D8%AF)
63. [تمدید دورکاری ادارات در برخی شهرهای استان تهران؛ مراکز آموزشی مجازی شد - خبرگزاری مهر](https://www.mehrnews.com/news/6674481/%D8%AA%D9%85%D8%AF%DB%8C%D8%AF-%D8%AF%D9%88%D8%B1%DA%A9%D8%A7%D8%B1%DB%8C-%D8%A8%D8%B1%D8%AE%DB%8C-%D8%B4%D9%87%D8%B1%D9%87%D8%A7-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%85%D8%B1%D8%A7%DA%A9%D8%B2-%D8%A2%D9%85%D9%88%D8%B2%D8%B4%DB%8C-%D9%85%D8%AC%D8%A7%D8%B2%DB%8C)
64. [فوری / تهران فردا شنبه ۱ آذر ۱۴۰۴ تعطیل شد؟](https://www.eghtesadonline.com/fa/news/2101732/%D9%81%D9%88%D8%B1%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%81%D8%B1%D8%AF%D8%A7-%D8%B4%D9%86%D8%A8%D9%87-%DB%B1-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B4-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
65. [تعطیلی مدارس، دانشگاه‌ها و ادارات استان تهران به دلیل آلودگی هوا](https://www.asriran.com/fa/news/1020493/%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AF%D8%A7%D9%86%D8%B4%DA%AF%D8%A7%D9%87%E2%80%8C%D9%87%D8%A7-%D9%88-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%A8%D9%87-%D8%AF%D9%84%DB%8C%D9%84-%D8%A2%D9%84%D9%88%D8%AF%DA%AF%DB%8C-%D9%87%D9%88%D8%A7)
66. [تعطیلی مدارس تهران به دلیل آلودگی هوا در ۱۹ آذر/ ۵۰ درصد کارکنان دولتی تهران تعطیل شدند](https://www.afkarnews.com/%D8%A8%D8%AE%D8%B4-%D8%A7%D8%AC%D8%AA%D9%85%D8%A7%D8%B9%DB%8C-5/1283437-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%A8%D9%87-%D8%AF%D9%84%DB%8C%D9%84-%D8%A2%D9%84%D9%88%D8%AF%DA%AF%DB%8C-%D9%87%D9%88%D8%A7-%D8%AF%D8%B1-%D8%A2%D8%B0%D8%B1-%D8%AF%D8%B1%D8%B5%D8%AF-%DA%A9%D8%A7%D8%B1%DA%A9%D9%86%D8%A7%D9%86-%D8%AF%D9%88%D9%84%D8%AA%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF%D9%86%D8%AF)
