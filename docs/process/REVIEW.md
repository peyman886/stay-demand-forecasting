# Final review

A last pass over every stage before calling the project final (2026-11-24): the strongest objection we could raise at
each step, the answer, and what changed. Verdicts: **fixed** (a real gap, now closed), **answered** (the objection
does not hold, with the evidence), **accepted** (a real limitation, stated in the report, not worth more work now).

| # | Stage | Objection | Answer | Verdict |
|---|---|---|---|---|
| 1 | Deliverables | The brief asks for `requirements.txt` and code that "runs without modification", but the docs only showed uv. | A fresh venv with `pip install -r requirements.txt` and `pip install --no-deps -e .` runs `sdf validate` cleanly; the pip route is now in the README, the run chapter and the report. `-e` matters: config and assets are found next to the code. | fixed |
| 2 | Deliverables | `outputs/submission.zip` was built before the research review (commit `9ae38c7`). | Rebuilt with `git archive` from the final commit. | fixed |
| 3 | Deliverables | The report's run commands skipped the `evaluate` step. | Corrected (eda → backtest → evaluate → forecast → export → report). | fixed |
| 4 | Framing | Searches are cut at lead 59 (~1.1 % unseen); if the graded truth counts longer leads, every forecast is ~1 % low. | The cut is the same in the history, in `evaluation.csv` (lead 1–59) and in every backtest label, so the definition is consistent; stated in the report. | accepted |
| 5 | Data | Five cities have coordinates outside their province code; bot-like spikes are left in. | Together 0.05 % of volume; the data codes are kept. Cleaning spikes made the model worse (E10). | answered |
| 6 | Features | 44 features, many correlated; more research features were available. | Trees are insensitive to correlated inputs; 28 more features improved the tuning folds but not the hold-out (E8), so they stay off. | answered |
| 7 | Features | A city the model never saw could crash it or be forecast badly. | Unknown codes map to "missing"; tested. Unseen cities are forecast ~15 % low (E11), stated as a limitation. | accepted |
| 8 | Model | The report did not explain the target, the base, the weight and why the loss is the WAPE numerator. | New report section with the derivation, the Tweedie case (`Σ base^(p−1) d_p(R, R̂)`), the way back to searches and a worked example. E13 measured what they are worth: without the weight or without the division the model is within the seed band on normal months (16.6 / 16.7 % vs 16.1 %) and better only in the war month, whose 28-day base was inflated; the report states that the evidence is modest. | fixed |
| 9 | Model | WAPE is minimised by the median; averaging L1 (median) with Tweedie (mean) pulls the forecast up. | The ensemble still under-forecasts R (calibration k = 1.05 > 1) and the average beat both members on normal months (E3/E4). | answered |
| 10 | Model | Hyperparameters were barely tuned. | A small grid (leaves, min leaf, learning rate, sampling) found nothing outside the seed band (E9). | answered |
| 11 | Validation | The hold-out was looked at many times (vetoes in E8–E13): selection on the hold-out. | Vetoes only ever rejected; no change was adopted because of the hold-out, so 9.8 % belongs to a model chosen on tuning folds alone. Added to the interview Q&A. | answered |
| 12 | Validation | Three hold-out months are few; no confidence interval on WAPE. | The headline gap (9.8 % vs 18.9 % for the best baseline) dwarfs the seed band and the model wins all 12 folds; close calls use the seed band. | accepted |
| 13 | Validation | Training origins are every 3 days, the real origin is a month end. | 3× weight on month-end origins was worse (E9). | answered |
| 14 | Leakage | The leakage table listed guards but not the kinds of leakage or the tests that enforce them. | The report now has a taxonomy (look-ahead, labels, global preprocessing, target encoding, random CV, model selection, calibration, exogenous future events, double counting, target data, side tools) with the guard and the test for each. | fixed |
| 15 | Calibration | k = 1.05 comes from models trained on less data than the final one. | The bias it corrects is stable across folds; with it the hold-out bias is −1.8 %. | answered |
| 16 | Intervals | Conformal coverage assumes the future looks like past folds; shocks break that. | Leave-one-fold-out coverage is 79–80 % on the hold-out; shocks after the cutoff are a stated limitation. | accepted |
| 17 | Forecast | +19.9 % year on year, while the pace at 30 Aban is +28 % and Mehr / Aban grew +26.5 % / +37.1 %: too low? | Azar 1403 was lifted by the Thursday 15 Azar holiday and the pollution closures; Azar 1404's pace is +33 % for nights 5–14 but only +6 % for 15–30, and the curve got shorter after the war. The model's growth error on the hold-out is at most 3.2 points, slightly low each time; the report gives the range up to the highest classical method. Adjusting by hand would be tuning on the target. | accepted |
| 18 | Engineering | The cube is presented as a speed-up without numbers. | Measured (`scripts/cube_benchmark.py`): 9× faster than direct Polars queries for the same three quantities, checked equal; the full 2.5 M-row table in 5.5 s. | fixed |
| 19 | Report | No scientific or industry sources. | 36 sources, each DOI checked on Crossref or page opened, cited in the text and listed at the end; the same list is on the glossary page (sync test). | fixed |
| 20 | Docs | Small staleness: the test-function count, the scripts list. | Updated. | fixed |
| 21 | Packaging | The zip carries `CLAUDE.md` and `docs/process/` (working notes). | Kept: they show how the work was done and contain nothing private. The owner can drop them before sending. | accepted |
| 22 | Structure | `features.py` mixed the production builders with nine research groups no model uses; `analysis.py` did not say it holds the EDA tables. | Research groups moved to `candidate_features.py`, `analysis.py` renamed `eda.py`; the rest of the layout (acyclic, one-way imports, one job per module) was kept. | fixed |

Nothing in this review changed the forecast: `outputs/results.csv` is byte-identical to v1.0.
