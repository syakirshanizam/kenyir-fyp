# Report notes (fill in as I go)

## Data
- File used: data/kenyir_synthetic_generation.csv
- Train/test split dates: train 1981-07 to 2017-01 (427 months), test 2017-02 to 2025-12 (107 months), chronological 80/20 on the 534 rows left after dropping the first 6 months (see phase 2 below).
- Processed features: data/processed_features.csv (534 rows, 15 features + Generation_GWh, Date index).

## Features tried
| Feature | Helped? | Notes |
|---|---|---|

## Models and results (test set)
| Model | RMSE | MAE | R2 | Notes |
|---|---|---|---|---|
| Seasonal naive (train monthly mean) | 60.92 | 34.99 | 0.282 | reference only, no rainfall |
| MLR - rainfall only | 57.00 | 31.75 | 0.371 | Rainfall_mm only |
| MLR (official baseline) | 41.06 | 27.97 | 0.674 | all 15 features; train R2 0.715 |
| Random Forest - before tuning | 36.89 | 17.24 | 0.737 | n_estimators=300, rest default; CV RMSE 29.84 |
| Random Forest (tuned) | 36.15 | 17.07 | 0.747 | grid search, TimeSeriesSplit(5) on train only; CV RMSE 29.43 |
| XGBoost - before tuning | 36.18 | 16.41 | 0.747 | XGBRegressor(random_state=42) defaults; CV RMSE 31.80; train R2 1.000 (memorises) |
| XGBoost (tuned) | 37.52 | 17.31 | 0.728 | random search 200 x TimeSeriesSplit(5) on train only; CV RMSE 29.46; train R2 0.960 |

## Final hyperparameters
- Random Forest (models/random_forest.joblib): n_estimators=500, max_depth=10, min_samples_leaf=1, max_features=0.5, random_state=42 (other settings sklearn defaults). Chosen by GridSearchCV, TimeSeriesSplit(n_splits=5) on the training set, scoring neg_root_mean_squared_error.

- XGBoost (models/xgboost.joblib): n_estimators=100, learning_rate=0.05, max_depth=6, subsample=0.6, colsample_bytree=0.5, min_child_weight=5, random_state=42 (other settings xgboost defaults, e.g. reg_lambda=1). Chosen by RandomizedSearchCV (n_iter=200, random_state=42), TimeSeriesSplit(n_splits=5) on the training set, scoring neg_root_mean_squared_error.

## Problems and decisions
- 2026-10-21 (phase 0): src/generate_kenyir_dataset.py now reads and writes inside data/ using paths built from the script location. Not rerun, so the existing CSVs are unchanged. Added src/utils.py load_data() (parse Date, sort, Date index) so every notebook, script and the dashboard loads data the same way.

## Dashboard and UAT notes
- UAT materials ready (phase 9, 2026-10-27); details in the phase 9 section at the end. UAT not yet run.
- UI redesign (2026-11-10, branch ui-redesign): visual only. Dark navy theme with water-blue and amber accents, Inter font (.streamlit/config.toml), custom CSS (app/styles.css), one Plotly template and KPI cards/hero/sidebar helpers (app/ui_theme.py). st.metric replaced by HTML KPI cards with the same text. Checked with AppTest against the previous version: every KPI label/value/sub-line, chart, table and message identical on all pages and Predict interactions (UAT T8 still 296 GWh); only the synthetic banner moved from st.warning to a styled notice with the same text.

## EDA findings (2026-10-21, notebooks/01_eda.ipynb, figures in reports/figures/eda_*.png)
- Data quality: 540 monthly rows, 1981-01 to 2025-12. No missing values, no duplicate dates, no gaps. No cleaning needed. Synthetic generation averages 1,600 GWh/yr (matches calibration).
- Seasonality: one strong wet season (NE monsoon). Rainfall peaks Nov-Dec (~504 / ~585 mm), generation peaks Dec-Jan (~225 / ~180 GWh). Feb-Sep is low and stable.
- Same-month correlation: Pearson 0.70, Spearman 0.75.
- Two regimes in generation: a sloped band of ~70-200 GWh that rises with rainfall, and a jump to full 400 MW output (268.8-297.6 GWh by month length) in 53 of 540 months (~10%). No month lies between 200.0 and 268.8 GWh. Caused by the simulation rule "run at full output when lake > 97% of live storage" (src/generate_kenyir_dataset.py). Full output can happen with very little rain when the lake is already full (e.g. Mar 2023, 47 mm). A linear model cannot reproduce the jump; strongest argument for tree models.
- Lag correlation (Pearson / Spearman): lag0 0.70/0.75, lag1 0.58/0.57, lag2 0.36/0.43, lag3 0.13/0.23, lag4 0.01/0.10, lag5 -0.09/-0.01, lag6 -0.14/-0.12. Negative values at 5-6 come from the yearly cycle, not a real effect.
- Rolling rainfall sums: 3-month 0.78 (highest of anything tested), 6-month 0.60.
- Both variables right-skewed (skew 2.16 rainfall, 2.28 generation).
- Change over time: 1980s rainfall ~207 mm/month vs 2020s ~294 mm. First full-output month is Dec 1993 (simulated lake starts at ~138 m, 7 m below FSL, plus a drier 1980s).
- Split implication: test period is wetter (276 vs 229 mm mean) with more full-output months (23/108 ~21% vs 30/432 ~7%). Expect test scores to be lower than CV; explain in report, do not shuffle.
- Simulation diagnostics (explanation only, NOT model inputs): rainfall-inflow r = 0.94, inflow-generation r = 0.81. Spill only in Dec 2023 and Jan 2024. Lake level averages 142.6 m in full-output months vs 140.6 m otherwise. Lagged/rolling rainfall is the model's proxy for lake storage.
- Features to engineer next: current rainfall, lags 1-6 (1-2 clearly useful; keep 3-6 and check importance), 3- and 6-month rolling sum/mean, month + sin/cos, year (check it helps, since trees cannot extrapolate years). Optional: 12-month rolling sum as a lake-storage proxy.

## Features and split (2026-10-21, phase 2: src/features.py, src/split.py, notebooks/02_features.ipynb)
- Feature list (15, rainfall and calendar only; no simulation columns):
  - Rainfall_mm (current month)
  - Rain_lag1 to Rain_lag6 (rainfall 1-6 months earlier, `shift(k)`)
  - Rain_roll3_sum, Rain_roll6_sum, Rain_roll3_mean, Rain_roll6_mean (window includes the current month, `rolling(w)`)
  - Month (1-12), Month_sin, Month_cos (sin/cos of 2*pi*month/12)
  - Year
- Target: Generation_GWh (synthetic).
- Leakage check (`check_no_leakage`): lags equal rainfall k months earlier; adding 1,000 mm to all months after the midpoint leaves every earlier feature unchanged; control test confirms a centred (leaky) window IS caught. Passes.
- Dropped the first 6 rows (1981-01 to 1981-06) with NaN from lag6/roll6: 540 -> 534 rows.
- Split (`chronological_split`, train_frac=0.8, no shuffle): train 1981-07 to 2017-01 (427 rows), test 2017-02 to 2025-12 (107 rows). Boundary is one month later than the EDA preview because the 6 NaN rows are dropped first.
- Train vs test: mean generation 129.0 vs 153.9 GWh, mean rainfall 232.0 vs 272.6 mm, full-output months 31 vs 22 (~7% vs ~21%).
- Correlation with target: roll3 0.78, Rainfall_mm 0.70, roll6 0.60, lag1 0.57, Month_cos 0.51, lag2 0.35, Year 0.29, Month 0.18, lag6 -0.14, lag3 0.13, lag5 -0.10, Month_sin 0.05, lag4 0.00. Month_cos >> Month confirms the cyclical encoding is worth it.
- Decision for modelling: the 4 rolling columns are exact linear combinations of Rainfall_mm and lags (15 columns, rank 11 = perfect multicollinearity). Fine for RF/XGBoost; for MLR, predictions still work but coefficients are not interpretable. Decide in phase 3 whether MLR uses a reduced feature set (e.g. drop the rolling columns) if coefficients are to be discussed.

## Baselines (2026-10-21, phase 3: src/evaluate.py, notebooks/03_baselines.ipynb, figures reports/figures/baselines_*.png)
- `src/evaluate.py`: `evaluate(y_true, y_pred, name)` returns RMSE, MAE, R2; `results_table()` sorts by RMSE. Every model in the project is scored with this code.
- Same split as phase 2 (train 427, test 107). No tuning, CV or randomness is involved in these three models, so the seed and TimeSeriesSplit are not used yet.
- Test results (RMSE / MAE / R2): MLR all features 41.06 / 27.97 / 0.674; MLR rainfall only 57.00 / 31.75 / 0.371; seasonal naive 60.92 / 34.99 / 0.282.
- MLR train R2 0.715 vs test 0.674: small gap, so no overfitting. Its errors come from the linear form.
- Rainfall-only line: Generation = 81.3 + 0.205 x Rainfall_mm. Current rain alone explains only ~37% of test variance; lags and season add the rest.
- Seasonal naive is worst because it ignores actual rain and the test period is wetter, with ~3x the share of full-output months.
- MLR residuals depend on the regime: mean +43.7 GWh (RMSE 72.4) in the 22 full-output months vs -19.9 GWh (RMSE 27.7) in the 85 normal months. Skewed histogram (mean -6.9). Biggest under-predictions are Feb/Mar 2022-2024 (low rain, lake still full, full output).
- MLR has no ceiling: 6 test months are predicted above the 400 MW cap (max 361.7 GWh in Dec 2022). Rainfall-only MLR: 3 months. Argument for tree models, which cannot predict above the training range.
- Largest single miss is Dec 2025 (residual -147.8): the simulation had 2 of 4 units out (Units_Available = 2, diagnostics file, explanation only), so the ceiling was 148.8 GWh. No rainfall model can predict an outage. Outages occur in 5/107 test months; expect this month to stay a big error for RF/XGBoost too.
- Multicollinearity decision (follows up phase 2): the official MLR keeps all 15 features. For coefficients, the 4 rolling columns are dropped: the 11-column model has full rank and gives IDENTICAL test predictions (max diff 1.6e-12 GWh), so it is the same fitted model and its coefficients are unique. The 15-column standardised coefficients are arbitrary (sklearn returns one of infinitely many solutions, e.g. roll3_sum and roll3_mean both 9.65).
- Standardised coefficients (GWh per +1 SD, StandardScaler fitted on train only): Rainfall_mm 32.53, Rain_lag1 17.42, Rain_lag2 9.41, Year 7.54, Month_cos -6.72, Month_sin 5.17, Month 3.89, Rain_lag4 2.81, Rain_lag3 2.12, Rain_lag5 0.98, Rain_lag6 -0.97. Current rain plus 1-2 months back dominate; lags 3-6 add almost nothing linearly; month terms act together as a seasonal adjustment.
- Saved: models/mlr.joblib (unscaled LinearRegression, 15 features in FEATURE_COLS order), reports/predictions_mlr.csv (Date, Actual_GWh, Predicted_GWh, Residual_GWh, 107 rows). Both reloaded and checked.
- Note: kenyir_simulation_details.csv stores dates as dd/mm/yyyy, so read it with `dayfirst=True`.

## Random Forest (2026-10-21, phase 4: notebooks/04_random_forest.ipynb, figures reports/figures/rf_*.png)
- Same 15 features, same split (train 427 / test 107), same `evaluate()`. Test set used only for the final scores.
- Before tuning: RandomForestRegressor(n_estimators=300, random_state=42), rest default. Test RMSE 36.89 / MAE 17.24 / R2 0.737. Train R2 0.960 (fully grown trees nearly memorise training data, so train score is not a fair measure).
- Tuning: GridSearchCV, TimeSeriesSplit(n_splits=5) inside X_train only, scoring neg_root_mean_squared_error. Grid: n_estimators [200, 500], max_depth [None, 5, 10], min_samples_leaf [1, 3, 5], max_features [1.0, 0.5, "sqrt"] = 54 combinations x 5 folds = 270 fits.
- CV folds validate on ~71 months each (1987-07 to 2017-01). Fold 1 (1987-1993) has no full-output months, so its RMSE is ~6.5 vs ~26-41 for folds 2-5. Full-output months per validation fold: 0, 5, 6, 10, 10.
- Best: n_estimators=500, max_depth=10, min_samples_leaf=1, max_features=0.5. CV RMSE 29.43 (std 12.4 across folds) vs 29.84 for the default model on the same folds.
- Top 10 settings all within 29.4-29.9 CV RMSE, far smaller than the ~12 GWh fold-to-fold std. All use min_samples_leaf=1. RF is not sensitive to hyperparameters here. Per fold, tuning helped in 3 of 5 folds (2, 4, 5), slightly worse in 1 and 3, all changes < 1.5 GWh.
- After tuning (refit on all 427 training months): test RMSE 36.15 / MAE 17.07 / R2 0.747. Small gain over default; the test set agrees with CV on the direction.
- vs MLR baseline: RMSE -12% (41.06 -> 36.15), MAE -39% (27.97 -> 17.07), R2 0.674 -> 0.747. The gain comes from the model type, not the tuning.
- Test RMSE (36.1) > CV RMSE (29.4): expected, the test period is wetter with ~3x the share of full-output months, plus the Dec 2025 outage.
- Residuals by regime (RF vs MLR): normal months (85) mean -5.1 / RMSE 19.6 vs -19.9 / 27.7 (big improvement, MLR bias mostly gone). Full-output months (22) mean +52.2 / RMSE 69.8 vs +43.7 / 72.4 (no improvement).
- No test prediction above the 400 MW cap (max 294.3 GWh, train max 297.6). Trees cannot predict outside the training range; MLR had 6 months above the cap.
- Biggest misses: Mar 2022 (+167.8), Mar 2024 (+150.2), Mar 2023 (+148.9), Dec 2025 (-135.5, 2 units out), Feb 2024 (+96.1), Jan 2021 (-70.8).
- Why Feb/Mar full-output months are missed: in training, the 31 full-output months are Dec 16, Jan 9, Nov 5, Mar 1, Feb 0, and only 1 had < 150 mm of rain. The test period has 6 full-output Feb/Mar months (2022-2024). A tree model can only repeat patterns it has seen.
- Why Jan 2021 is over-predicted (diagnostics, explanation only): full-output decision is made after inflow, before release. Level before release = Lake_Level_m + (Release_MCM + Spill_MCM) / 370. This separates the regimes exactly over the whole series (full-output months >= 144.42 m, other months with 4 units <= 144.31 m; threshold 125 + 0.97 x 20 = 144.4 m). Dec 2020 reached 144.88 m (full output); Jan 2021 reached 144.28 m, ~0.1 m short, so normal output (159.5 GWh). Rainfall cannot resolve a 10 cm level difference.
- Feature importance (impurity-based, tuned RF): Rainfall_mm 0.241, Rain_roll3_mean 0.241, Rain_roll3_sum 0.212, Year 0.044, Rain_roll6_sum 0.042, Rain_roll6_mean 0.040, Rain_lag1 0.036, Month_cos 0.027, Rain_lag6 0.024, Rain_lag4 0.021, Rain_lag2 0.017, Month 0.016, Rain_lag3 0.016, Rain_lag5 0.015, Month_sin 0.010.
- Grouped: 3-month rolling (sum+mean) 0.453, current rain 0.241, 6-month rolling 0.082, lags 3-6 0.076, lags 1-2 0.053, season 0.052, year 0.044. roll3_sum and roll3_mean are identical information to a tree, so their credit is split arbitrarily; read the combined value. Lags 1-2 look weak only because the 3-month window contains them.
- Limitation for the report: the remaining error is almost all in full-output months, which depend on lake level. Rainfall-only features can only partly estimate it. Lake level is a simulation output, so it is not allowed as an input.
- Saved: models/random_forest.joblib (tuned RF, 15 features in FEATURE_COLS order), reports/predictions_rf.csv (Date, Actual_GWh, Predicted_GWh, Residual_GWh, 107 rows). Both reloaded and checked. best_model.joblib is decided after XGBoost.

## XGBoost (2026-10-21, phase 5: notebooks/05_xgboost.ipynb, figures reports/figures/xgb_*.png)
- Same 15 features, same split (train 427 / test 107), same `evaluate()`. Test set used only for final scores and for permutation importance (explanation only, nothing refitted).
- Before tuning: XGBRegressor(random_state=42), defaults read back from the booster: n_estimators 100, learning_rate 0.3, max_depth 6, subsample 1, colsample_bytree 1, min_child_weight 1, reg_lambda 1. Test RMSE 36.18 / MAE 16.41 / R2 0.747. Train RMSE 0.02 GWh, R2 1.000: memorises the training data (strong overfitting).
- Tuning: RandomizedSearchCV, n_iter=200 (of 12,000 grid combinations), TimeSeriesSplit(n_splits=5) inside X_train only, scoring neg_root_mean_squared_error, random_state=42. Space: n_estimators [100, 200, 300, 500, 800], learning_rate [0.01, 0.03, 0.05, 0.1, 0.2], max_depth [2, 3, 4, 5, 6, 8], subsample [0.6, 0.7, 0.8, 0.9, 1.0], colsample_bytree [0.5, 0.7, 0.8, 1.0], min_child_weight [1, 3, 5, 10]. 1,000 fits, about 30 s.
- Best: n_estimators=100, learning_rate=0.05, max_depth=6, subsample=0.6, colsample_bytree=0.5, min_child_weight=5. CV RMSE 29.46 (std 12.1) vs 31.80 for the default on the same folds (-7%). Per fold: 7.20 / 39.62 / 35.44 / 38.88 / 26.14 (default 8.25 / 43.04 / 34.78 / 42.16 / 30.78); better in 4 of 5 folds, fold 3 +0.66.
- Top 10 settings within 29.46-29.81 CV RMSE (fold std ~12). subsample=0.6 in all ten. A max_depth=2 setting ties the best (29.46). Many 800-tree x small-learning-rate settings score about the same as 100 x 0.05 (learning rate and n_estimators trade off).
- After tuning (refit on all 427 training months): test RMSE 37.52 / MAE 17.31 / R2 0.728. Slightly WORSE than the default on the test set, although better in CV. Reported as is. The default is not chosen after the fact, because choosing by test score would use the test set for model selection.
- Why CV and test disagree: about 75% of the extra squared error of the tuned model comes from Dec 2025 alone (outage month, 2 of 4 units out, actual 148.8 GWh; tuned predicts 302.0, default 273.3). Excluding Dec 2025 (explanation only): default 34.28 / tuned 34.63 / RF 33.85 RMSE, so the three tree models are about level on months rainfall can explain.
- vs other models (full test set): beats MLR (RMSE 37.52 vs 41.06, MAE 17.31 vs 27.97, R2 0.728 vs 0.674); slightly behind tuned RF (36.15 / 17.07 / 0.747). CV RMSE practically equal to RF (29.46 vs 29.43).
- Overfitting check (train vs test): default XGB train RMSE 0.02 / R2 1.000 vs test 36.18 / 0.747 (R2 gap 0.253); tuned XGB train 9.93 / 0.960 vs test 37.52 / 0.728 (gap 0.233); tuned RF train 9.76 / 0.962 vs test 36.15 / 0.747 (gap 0.215). Tuning removed the memorising; the remaining gap is mostly the harder test period (wetter, 3x full-output share, unseen dry full-output Feb/Mar, outage), not overfitting.
- Training vs validation error against n_estimators (5 TimeSeriesSplit folds on the training set, up to 1,000 trees, eval_set records only): default settings: train RMSE -> 0 within ~50 trees, validation flat at 31.8 (minimum at 41 trees). Tuned settings: validation minimum 29.5 at 99 trees, which matches the chosen n_estimators=100. Beyond that, train keeps falling (8.2 at 100, 1.6 at 500, 0.3 at 1,000) while validation rises only slightly (to 29.95 at 1,000): mild overfitting only.
- Residuals by regime (tuned XGB): normal months (85) mean -5.7 / RMSE 22.0; full-output months (22) mean +45.5 / RMSE 70.6. Default XGB -3.8 / 18.7 and +47.1 / 70.8. Full-output months are not fixed by any model (RF 69.8, MLR 72.4).
- Predictions above the 400 MW cap: 4 test months (Dec 2018 307.8, Dec 2022 334.0, Jan 2023 313.4, Dec 2025 302.0; training max 297.6). Boosting ADDS tree outputs, so it can exceed the training range (RF averages, so it cannot). Much smaller than MLR's overshoot (max 361.7). The default XGB also has 4 months above the cap, but by at most 8 GWh (max 305.8). Option for the dashboard: clip displayed predictions to the cap.
- Biggest misses (tuned): Mar 2023 +166.8, Mar 2024 +157.2, Mar 2022 +157.1, Dec 2025 -153.2, Feb 2024 +106.3, Jan 2021 -84.6, Feb 2017 -77.5. Same causes as RF (lake still full in dry post-monsoon months, outage, lake 0.1 m below threshold in Jan 2021).
- Gain importance (tuned, normalised): Rainfall_mm 0.180, Rain_roll3_sum 0.152, Rain_roll3_mean 0.141, Rain_roll6_sum 0.075, Month_cos 0.054, Rain_roll6_mean 0.048, Rain_lag6 0.045, Rain_lag1 0.044, Month 0.044, Month_sin 0.043, Year 0.043, Rain_lag2 0.035, Rain_lag5 0.035, Rain_lag4 0.031, Rain_lag3 0.029. Spread more evenly than RF (colsample_bytree=0.5 forces use of weaker features; gain is an average per split).
- Permutation importance (test set, 30 repeats, increase in RMSE in GWh): Rain_roll3_sum 10.74, Rainfall_mm 7.23, Rain_roll6_sum 4.21, Rain_roll3_mean 4.08, Rain_roll6_mean 1.29, Rain_lag6 1.06, Month_cos 0.47, Rain_lag1 0.37, Rain_lag4 0.28, Month 0.14, Rain_lag3 0.02, Year 0.00, Rain_lag2 -0.06, Month_sin -0.14, Rain_lag5 -0.33. On new data the model relies almost only on recent rainfall. Year = 0 exactly: every test year is beyond every training year, so all test months fall on the same side of every Year split. Duplicated columns (roll3 sum/mean) are underestimated by permutation.
- Saved: models/xgboost.joblib (tuned XGB, 15 features in FEATURE_COLS order), reports/predictions_xgb.csv (Date, Actual_GWh, Predicted_GWh, Residual_GWh, 107 rows). Both reloaded and checked. best_model.joblib is decided in phase 6.
- Note for phase 6 / report: the proposed XGBoost does not beat the RF on the full test set (37.52 vs 36.15 RMSE). Differences between the three tree variants are within CV noise and mostly driven by one outage month.

## Comparison and final model (2026-10-22, phase 6: notebooks/06_comparison.ipynb, figures reports/figures/comparison_*.png)
- Nothing retrained or re-tuned. Saved models only loaded and asked to predict. Checks passed: all prediction files cover the same 107 test months (2017-02 to 2025-12) with the same actuals; all three saved models use the 15 features in FEATURE_COLS order; reloading each model reproduces its saved predictions (max diff 7e-6 GWh, XGBoost float32).
- Seasonal naive and rainfall-only MLR predictions were not saved in phase 3. Recreated with the exact phase 3 code (closed-form, train data only, no hyperparameters or randomness). Scores match phase 3. Now saved as reports/predictions_naive.csv and reports/predictions_mlr_rain.csv.

### Final results table (test set, synthetic target; best per column in bold)
| Model | RMSE | MAE | R2 | RMSE 95% CI (block bootstrap) | Train R2 |
|---|---|---|---|---|---|
| Seasonal naive | 60.92 | 34.98 | 0.282 | 44.2 - 76.0 | 0.439 |
| MLR (rainfall only) | 57.00 | 31.75 | 0.371 | 38.3 - 73.5 | 0.522 |
| MLR (all features) | 41.06 | 27.96 | 0.674 | 31.3 - 50.2 | 0.715 |
| **Random Forest (tuned)** | **36.15** | **17.07** | **0.747** | 23.2 - 47.1 | 0.962 |
| XGBoost (tuned) | 37.52 | 17.31 | 0.728 | 24.0 - 49.2 | 0.960 |
(Saved as reports/final_results.csv. Naive MAE is 34.985, shown as 34.99 in the phase 3 table and 34.98 here; same value.)

### Error analysis (explanation only; diagnostics file never used as input)
- By calendar month: Apr-Oct tree-model RMSE only 3-11 GWh (MLR 13-23, worse than seasonal naive 6-14). Nearly all error is Nov-Mar. March is the worst month for every model (RF 90, XGB 93, MLR 84): Mar 2022-2024 full output with little rain.
- Wet season defined from training rainfall only (months with mean above the overall 232 mm): Oct-Dec. RMSE wet / dry: RF 33.9 / 36.9, XGB 35.1 / 38.3, MLR 44.7 / 39.8, rain-only 49.4 / 59.4, naive 69.3 / 57.8. 78% of tree-model squared error is in the "dry" season, because Jan-Mar includes the post-monsoon full-output months. Hard part = how long full output lasts after the monsoon.
- By operating condition (test months: 80 normal, 20 full output without spill, 2 spill, 5 outage). RMSE RF / XGB / MLR: normal 13.3 / 14.7 / 22.7 (MLR mean residual -18.3, over-predicts all ordinary months); full output 72.4 / 73.9 / 75.1 (all under-predict by ~50 GWh, no model fixes it); spill (Dec 2023, Jan 2024) 34.1 / 16.1 / 33.9 (XGB best, boosting reaches the cap in extreme rain; only 2 months); outage 60.9 / 68.9 / 69.2 (almost all Dec 2025; the other 4 outage months ran at normal dry-season output, so no effect).
- All ten largest misses have the same sign for all three main models. Three causes: (1) full output continues after the monsoon with little rain (Mar 2022/2023/2024, Feb 2024, Jan 2019, Jan 2025, Nov 2017), under-predicted 50-170 GWh; (2) full output stops just below the 144.4 m threshold (Feb 2017 level before release 143.69 m, Jan 2021 144.28 m), over-predicted 50-85 GWh; (3) Dec 2025 outage (2 units), over-predicted 135-153 GWh. The tree models gain in ordinary months, not in the big misses.

### Significance (paired circular block bootstrap: 1,000 resamples, 6-month blocks, seed 42)
- Circular blocks (wrap from Dec 2025 to Feb 2017) so every month has the same chance of being drawn. With non-circular blocks Dec 2025 (outage, last month) appeared in only ~16% of resamples vs ~66% for other months, which biased the comparison. All models scored on the same resampled months each time (paired), so the differences can be tested directly.
- Differences vs RF (positive = RF better), 95% interval:
  - Seasonal naive: RMSE +24.8 [14.6, 34.8], MAE +17.9 [10.3, 27.3]. Significant.
  - MLR rainfall only: RMSE +20.9 [8.5, 31.0], MAE +14.7 [7.8, 22.7]. Significant.
  - MLR all features: RMSE +4.9 [0.1, 9.8] (RF better in 98%), only just significant, and with non-circular blocks it was [-0.2, 10.8] (just includes 0), so borderline. MAE +10.9 [7.7, 14.0] (100%), clearly significant.
  - XGBoost: RMSE +1.37 [-0.96, 3.40] (RF better in 85%), MAE +0.24 [-1.21, 1.65] (61%). NOT significant.
- RF has the lowest RMSE of all five in 84% of resamples, XGBoost in 14%, MLR 2%.

### Final model selection
- Selected: **Random Forest (tuned)** (n_estimators=500, max_depth=10, min_samples_leaf=1, max_features=0.5, random_state=42). Copied (not refitted) from models/random_forest.joblib to models/best_model.joblib, reload verified. models/best_model_info.json holds model name, class, hyperparameters, the 15 features in order, train 1981-07 to 2017-01 (427), test 2017-02 to 2025-12 (107), test metrics, RMSE CI, CV RMSE.
- Reasons: lowest RMSE, lowest MAE and highest R2 (all three criteria, no trade-off); best CV RMSE (29.43 vs XGB 29.46) and slightly smaller train-test R2 gap (0.215 vs 0.233); same order on CV and test, so the choice does not depend on the test set; never predicts above the 400 MW cap (XGB: 4 test months, max 334.0 GWh), which matters for dashboard user inputs.
- Honest conclusion: the proposed XGBoost does NOT beat RF, and RF vs XGB is statistically indistinguishable on this test set. RF is chosen for being marginally ahead on every metric and check, not for being clearly superior. Why XGB shows no advantage: small, simple data (427 months, 15 features); the remaining error is missing information (lake level near threshold, outages) that no algorithm can learn from rainfall; boosting can leave the training range, which helps in the 2 spill months but costs it in Dec 2025 (~75% of its extra squared error; without Dec 2025 RF 33.85 vs XGB 34.63).
- Tree models vs MLR baseline: real improvement. MAE -39% (clearly significant), RMSE -12% (borderline), mostly in the 80 normal months (RMSE 13-15 vs 23).
- MLR has the smallest train-test gap (0.041), but because it underfits (train R2 only 0.715), not because it generalises better.

## Fair tuning check (2026-10-22, phase 6b: notebooks/06b_fair_tuning_check.ipynb, figures reports/figures/fair_tuning_*.png)
- Purpose: check that RF vs XGBoost was compared on an equal tuning budget. Test set, split (train 1981-07 to 2017-01, 427; test 2017-02 to 2025-12, 107), 15 features, seed 42 and metrics unchanged (asserted in the notebook). All search settings were fixed before any result was seen; nothing chosen from test scores. Phase 6 results above and models/best_model.joblib are NOT changed; they stay the original record.

### Budgets used in phases 4 and 5
| Model | Search | Params tuned | Candidates | Space size | CV | Fits | Scoring |
|---|---|---|---|---|---|---|---|
| RF (phase 4) | GridSearchCV | 4 | 54 | 54 | TimeSeriesSplit(5), train only | 270 | neg RMSE |
| XGB (phase 5) | RandomizedSearchCV (n_iter=200, random_state=42) | 6 | 200 | 12,000 | TimeSeriesSplit(5), train only | 1,000 | neg RMSE |
- RF ranges: n_estimators [200, 500], max_depth [None, 5, 10], min_samples_leaf [1, 3, 5], max_features [1.0, 0.5, "sqrt"]. XGB ranges: as listed in phase 5.
- Verdict: NOT comparable. XGBoost got 3.7x the candidates, more parameters and a different search method. The imbalance favoured XGBoost (the proposed model). Same folds and scoring, so phase 6 numbers are valid, but the comparison was not equal-effort.

### Equal-budget re-tuning (both models)
- Same method for both: RandomizedSearchCV, n_iter=200 (the larger earlier budget, so neither model gets less than before), TimeSeriesSplit(n_splits=5) on the 427 training months only, scoring neg_root_mean_squared_error, random_state=42 (search and model), models single-threaded, search n_jobs=-1, error_score="raise". 1,000 fits each (RF 77 s, XGB 25 s).
- XGBoost space (9 params): n_estimators integer 50-1000; learning_rate log-uniform 0.005-0.3; max_depth integer 2-10; subsample uniform 0.5-1.0; colsample_bytree uniform 0.3-1.0; min_child_weight integer 1-20; reg_lambda log-uniform 0.01-100; reg_alpha log-uniform 0.001-100; gamma log-uniform 0.01-200 (loss is in GWh^2, so 200 prunes small splits).
- Random Forest space (5 params): n_estimators integer 50-1000; max_depth one of [None, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20]; min_samples_leaf integer 1-20; min_samples_split integer 2-40; max_features uniform 0.2-1.0 (0.2 = 3 features = same as "sqrt").
- Matched ranges where parameters mean the same thing: n_estimators 50-1000 for both; XGB min_child_weight 1-20 = RF min_samples_leaf 1-20 (for squared error, min_child_weight is the minimum number of months in a leaf).
- Selection by mean CV RMSE only (best_index_).
- Best RF (6b) (models/random_forest_6b.joblib): n_estimators=870, max_depth=None, min_samples_leaf=1, min_samples_split=3, max_features=0.3858, random_state=42. CV RMSE 29.35 (folds 6.73 / 40.45 / 35.29 / 38.58 / 25.69, std 12.40).
- Best XGB (6b) (models/xgboost_6b.joblib): n_estimators=376, learning_rate=0.0447, max_depth=9, subsample=0.875, colsample_bytree=0.6901, min_child_weight=17, reg_lambda=0.0185, reg_alpha=0.9483, gamma=50.30, random_state=42. CV RMSE 29.49 (folds 8.40 / 41.55 / 33.44 / 39.29 / 24.75, std 12.04).
- Earlier settings re-cross-validated on the same folds reproduce phase 4 / 5: RF 29.43, XGB 29.46. The wider XGB space did not find a better CV point than the phase 5 space (29.49 vs 29.46): 200 random draws spread over 9 dimensions are thinner than over 6.
- Search convergence (best-so-far CV RMSE vs candidates): XGB flat after ~102 candidates. RF's best was found late (~candidate 190); the next best RF was 29.65, so its 0.08 gain over phase 4 may be search luck. All four CV values are within 0.15 GWh, against a fold std of ~12 GWh.
- Top-10 CV RMSE: RF 29.35-30.59, XGB 29.49-29.87. XGB top two are very different (376 trees x lr 0.045 x depth 9 x gamma 50 vs 965 trees x lr 0.010 x depth 6), so many settings perform the same.
- Train vs test: RF (6b) train RMSE 10.10 / R2 0.959, test R2 0.755 (gap 0.205); XGB (6b) train 7.43 / 0.978, test 0.720 (gap 0.258, slightly more overfitting than phase 5's 0.233).

### Physical ceiling (clipping)
- Rule: prediction <= 400 MW x 24 h x days in month / 1000 (268.8-297.6 GWh). Physical rule fixed in advance; applied after prediction to ALL models the same way; not used in tuning or selection. No actual month (train or test) is above it. Only the upper limit is applied; no model predicted below 0 on the test set.
- Test months above the ceiling: MLR 6 (max 361.7), RF phase 4 0 (max 294.3), XGB phase 5 4 (max 334.0), RF 6b 0 (max 293.1), XGB 6b 4 (max 330.6). Clipped months: Dec 2018, Dec 2022, Jan 2023, Nov 2023, Dec 2023, Jan 2024, Nov 2025, Dec 2025 (each model only its own overshoots). Most are full-output months where actual = ceiling, so clipping turns an overshoot into an exact hit.

### Final table (test set, evaluated once; synthetic target)
| Model | Candidates | CV RMSE | RMSE | MAE | R2 | RMSE clipped | MAE clipped | R2 clipped |
|---|---|---|---|---|---|---|---|---|
| MLR (all features) | - | - | 41.06 | 27.96 | 0.674 | 40.20 | 26.41 | 0.687 |
| Random Forest (phase 4 grid) | 54 | 29.43 | 36.15 | 17.07 | 0.747 | 36.15 | 17.07 | 0.747 |
| XGBoost (phase 5 random) | 200 | 29.46 | 37.52 | 17.31 | 0.728 | 37.14 | 16.68 | 0.733 |
| Random Forest (6b equal budget) | 200 | 29.35 | 35.62 | 17.20 | 0.755 | 35.62 | 17.20 | 0.755 |
| XGBoost (6b equal budget) | 200 | 29.49 | 38.03 | 17.79 | 0.720 | 37.85 | 17.22 | 0.723 |
(Saved as reports/fair_tuning_results.csv; parameters in reports/fair_tuning_params.json; predictions in reports/predictions_rf_6b.csv and predictions_xgb_6b.csv, with a clipped column.)

### Paired circular block bootstrap, RF vs XGB (1,000 resamples, 6-month blocks, seed 42, same as phase 6)
- Difference = XGB minus RF, positive = RF better; [95% interval]; share of resamples RF better. Saved as reports/fair_tuning_bootstrap.csv.
- 6b pair, unclipped: RMSE +2.42 [-2.60, 6.49] (83%), MAE +0.59 [-1.16, 2.41] (70%). Not significant.
- 6b pair, clipped: RMSE +2.24 [-2.71, 6.24] (82%), MAE +0.02 [-1.61, 1.65] (49%). Not significant.
- Phase 4/5 pair, unclipped: RMSE +1.37 [-0.96, 3.40] (85%), MAE +0.24 [-1.21, 1.65] (61%). Reproduces phase 6 exactly (asserted).
- Phase 4/5 pair, clipped: RMSE +0.99 [-1.11, 2.84] (79%), MAE -0.38 [-1.63, 0.74] (25%, i.e. XGB better in 75%). Not significant.

### Conclusion (phase 6b)
- The phase 4/5 budgets were unequal, in XGBoost's favour. With an equal budget and a wider XGBoost space, **XGBoost does not improve**: CV RMSE 29.49 (vs RF 29.35) and test 38.03 / 17.79 / 0.720 (vs RF 35.62 / 17.20 / 0.755). RF vs XGB is still not statistically significant in any version (unclipped or clipped, either pair).
- Clipping is a sound physical rule. It changes nothing for RF (never above the ceiling), and helps MLR (RMSE -0.86, MAE -1.56) and XGBoost (phase 5: RMSE -0.38, MAE -0.63; 6b: RMSE -0.18, MAE -0.57). After clipping, RF still has the lowest RMSE and highest R2; on MAE the clipped phase 5 XGBoost (16.68) is slightly ahead of phase 4 RF (17.07), and the 6b pair is level (17.22 vs 17.20), all within noise.
- The phase 6 conclusion stands: RF and XGBoost are statistically indistinguishable here, and RF is marginally ahead on RMSE and R2. The tuning imbalance did not cause RF's lead.
- best_model.joblib not changed in 6b. On the allowed criterion (CV RMSE) RF 6b is marginally better than RF phase 4 (29.35 vs 29.43), but the gap is negligible vs fold std (~12) and may be search luck, so switching is optional. Recommendation for the dashboard: clip displayed predictions to the ceiling for whichever model is used.

## Robustness (2026-10-23, phase 7: notebooks/07_robustness.ipynb, tables reports/robustness_*.csv, figures reports/figures/robustness_*.png)
- Models: MLR (phase 3), Random Forest = selected best model (phase 4, n_estimators=500, max_depth=10, min_samples_leaf=1, max_features=0.5), XGBoost (phase 5, as compared in phase 6), plus the 6b equal-budget pair as a cross-check. Hyperparameters loaded from the saved models; retraining with seed 42 reproduces every saved model's test predictions (checked). Nothing selected from test results; best_model.joblib unchanged.

### Leakage check (all 7 passed; reports/robustness_leakage_checks.csv)
- src/features.check_no_leakage passes (lags = past rainfall; changing future rainfall changes no earlier feature; control test catches a centred window).
- Stricter: features rebuilt from data up to each month only are identical to the full-series features in 540 of 540 months.
- Simulation outputs (Inflow_MCM, Release_MCM, Spill_MCM, Lake_Level_m, Units_Available): none in the feature list; target not in the feature list. Rainfall_mm in the diagnostics file equals the input rainfall in all 540 months.
- No feature is a disguised copy of a simulation output: highest |r| 0.938 (Rainfall_mm vs Inflow_MCM), expected because the simulator computes inflow from rainfall.
- Train ends 2017-01, test starts 2017-02; all saved models use exactly the 15 FEATURE_COLS in order.

### Feature ablation (selected RF, same hyperparameters, 80/20; reports/robustness_ablation.csv)
| Feature set | n | CV RMSE (train) | Test RMSE | Test MAE | Test R2 |
|---|---|---|---|---|---|
| (a) Current rainfall only | 1 | 39.87 | 57.92 | 28.09 | 0.351 |
| (b) Rainfall + lags 1-6 | 7 | 33.58 | 45.38 | 22.26 | 0.602 |
| (c) Rainfall + rolling | 5 | 31.04 | 38.18 | 17.15 | 0.718 |
| (d) All rainfall, no Month/Year | 11 | 30.49 | 37.75 | 18.23 | 0.724 |
| (e) All features | 15 | 29.43 | 36.15 | 17.07 | 0.747 |
- CV and test give the same order. Rolling features give the biggest gain (proxy for lake storage); lags alone help less because the 3-month window already contains lags 1-2. Month/Year add ~1.6 GWh test RMSE (CV ~1.1).

### Expanding-window validation (TimeSeriesSplit(5) on all 534 months, tuned hyperparameters; reports/robustness_timeseries_cv_*.csv)
- Folds validate 1988-12..1996-04, 1996-05..2003-09, 2003-10..2011-02, 2011-03..2018-07, 2018-08..2025-12 (89 months each). Caveat: folds 1-4 overlap the period used for tuning (slightly favours the trees); fold 5 is in the test period.
- Mean (sd) over folds: RMSE MLR 34.87 (6.36), RF 33.83 (7.09), XGB 33.86 (7.40), RF 6b 33.57 (7.16), XGB 6b 34.53 (7.53). R2 MLR 0.594 (0.104), RF 0.588 (0.195), XGB 0.590 (0.184). MAE MLR 23.34, RF 15.46, XGB 15.45.
- RMSE per fold MLR / RF / XGB: 31.42 / 35.78 / 34.54; 27.04 / 27.57 / 27.85; 39.19 / 41.28 / 41.48; 33.57 / 25.27 / 24.92; 43.12 / 39.24 / 40.52. MLR has the lowest RMSE in folds 1-3.
- Why: full-output months. Full-output months in the training part of each fold: 0, 5, 8, 21, 34. Fold 1's training data has none (max 200 GWh), so trees predict at most ~172 GWh, while MLR extrapolates to 245. Normal-month RMSE: trees better in every fold (fold 1: RF 6.7, XGB 7.0, MLR 17.2). Full-output-month RMSE: trees worse in folds 1-3 (fold 1: 148 / 143 vs 112). RMSE squares errors, so a few full-output months decide the RMSE order. On MAE, both trees beat MLR in every fold.
- Variation between periods (sd 6-7 GWh) is much larger than the mean differences between models (about 1 GWh).

### Seed stability (seeds 42, 1, 7, 123, 2024; 80/20; reports/robustness_seeds*.csv)
- Test RMSE mean (sd): RF 35.94 (0.29), XGB 37.50 (0.19), RF 6b 35.80 (0.21), XGB 6b 38.35 (0.25); MLR 41.06 (no randomness). MAE: RF 16.95 (0.09), XGB 17.72 (0.51). R2: RF 0.750, XGB 0.728.
- RF beats XGB with every seed; worst RF seed 36.19 < best XGB seed 37.20 (6b pair: 36.07 < 38.03). Order RF < XGB < MLR for all 5 seeds. Seed 42 reproduces the original results.

### 70/30 chronological split (train 1981-07 to 2012-07, 373; test 2012-08 to 2025-12, 161; reports/robustness_split_70_30*.csv)
- A. Same tuned hyperparameters (caveat: tuned with CV on months up to 2017-01, partly inside this test period): RMSE / MAE / R2 MLR 38.80 / 28.65 / 0.685; RF 33.47 / 15.92 / 0.765; XGB 35.12 / 16.74 / 0.742; RF 6b 32.70 / 15.80 / 0.776; XGB 6b 35.70 / 17.29 / 0.733.
- B. Re-tuned on the 70% training set only (6b procedure: RandomizedSearchCV 200 candidates, TimeSeriesSplit(5), same spaces, seed 42): RF CV 29.95, picked n_estimators=870, max_depth=None, min_samples_leaf=1, min_samples_split=3, max_features=0.3858 (same as RF 6b); XGB CV 28.75, picked n_estimators=965, learning_rate=0.0104, max_depth=6, subsample=0.6505, colsample_bytree=0.8881, min_child_weight=4, reg_lambda=0.0187, reg_alpha=2.7506, gamma=0.486 (6b's second-best). Test: RF 32.70 / 15.80 / 0.776; XGB 34.18 / 16.74 / 0.755; MLR 38.80.
- Ranking unchanged in A and B: RF < XGB < MLR (RMSE and MAE). In B, XGB had the better CV but worse test RMSE: the two swap places within noise.
- Paired circular block bootstrap (1,000, 6-month blocks, seed 42), XGB - RF RMSE: original pair +1.65 [-0.97, 4.25] (RF better 87%); 6b pair +3.00 [-1.10, 7.09] (92%); re-tuned pair +1.48 [-0.45, 3.53] (92%). None significant.

### Ranking across all 14 scenarios (reports/robustness_ranking_summary.csv)
- RF beats XGB on RMSE in 12 of 14 (exceptions: fold 1 by 1.24, fold 4 by 0.34). On MAE the RF/XGB order is mixed.
- Both trees beat MLR on RMSE in 11 of 14 (not in folds 1-3) and on MAE in 14 of 14.
- Conclusion: stable results: no leakage; trees beat MLR on MAE everywhere and on RMSE whenever training contains enough full-output months (all main test settings); RF marginally ahead of XGB on RMSE, robust to seed and split but small and not significant (effectively a tie); rolling rainfall is the key feature group. Not stable: RMSE vs MLR in early periods with few full-output months, a data-coverage effect explained by trees not extrapolating beyond the training range.

### Limitations (also in notebooks/07_robustness.ipynb section 7)
- The target is synthetic. Generation_GWh is not measured plant output; it comes from a water-balance simulation (src/generate_kenyir_dataset.py) calibrated to Kenyir's published ~1,600 GWh per year.
- The target is generated from the same rainfall the models use. The simulator turns NASA POWER rainfall into inflow, lake level and release, and from those into generation, so the models learn to invert a known chain from rainfall to generation. Part of the accuracy comes from this shared origin (rainfall vs simulated inflow r = 0.94); the same accuracy should not be expected on real station data.
- Outages are random and cannot be predicted from rainfall. The simulator removes units using random draws (e.g. Dec 2025, 2 of 4 units out); these months stay large errors for every model and make test scores depend on which outages fall in the test period. The simulator also multiplies inflow by random lognormal noise, a second part of the target rainfall cannot explain.
- Results measure how well the models recover the simulated relationship, not real plant behaviour. Real operation also depends on dispatch, grid demand, maintenance planning and catchment processes the simulation simplifies (fixed runoff coefficient, constant 110 mm/month evaporation, 97% live-storage rule for full output).
- Lake level is not an input. The largest remaining errors depend on lake level near the full-output threshold, which is a simulation output and not allowed as a feature; rainfall history is only a proxy.
- Small test sets: 107 test months (80/20) with 22 full-output and 5 outage months, so a few months decide the RMSE ranking; RF vs XGB bootstrap intervals include zero.
- Rainfall is NASA POWER gridded data for one point (5.02 N, 102.91 E), not a catchment gauge average.
- Tuning overlap in robustness checks: in expanding-window folds 1-4 and 70/30 version A, the tuned hyperparameters had already seen some evaluated months during CV; 70/30 version B is the clean check.

## Dashboard (2026-10-23, phase 8: app/app.py, src/predict.py)
- Run with `streamlit run app/app.py` from the project root. Streamlit 1.66.1, Plotly 7.1.0 (added to requirements.txt) for interactive charts with hover.
- Uses models/best_model.joblib (Random Forest, phase 4) and models/best_model_info.json (model name, training period). Test-set metrics from reports/final_results.csv; test predictions from reports/predictions_rf.csv, predictions_xgb.csv, predictions_mlr.csv. Nothing is retrained in the app.
- Pages (sidebar): Overview (project description, synthetic-data warning, key numbers); Rainfall Trends (month-range slider, monthly line + 12-month average, seasonal profile with min/max on hover, annual totals of complete years); Generation Trends (same, plus the 400 MW monthly ceiling line, months at full power, annual totals vs the published ~1,600 GWh/yr line); Actual vs Predicted (test period, best model by default, switch to XGBoost or MLR, option to overlay all three, predicted-vs-actual scatter, largest misses); Model Performance (table of RMSE / MAE / R2 / RMSE 95% range for all five models, best model highlighted, bar charts with RMSE bootstrap whiskers, plain-language note that RF vs XGB is not significant); Predict.
- Synthetic note: warning banner on every page that shows generation data, in the sidebar and in the footer of every page (footer also names the project and the rainfall source).
- Caching: st.cache_data for the dataset, results table, prediction files, model info and training features; st.cache_resource for the model object.
- Predict page: user picks month and year, enters rainfall for that month and the 6 months before (pre-filled with the 1981-2025 average for each calendar month; reset button). Features are built by src/predict.build_input_row, which calls src/features.build_features on the 7 months (no duplicated feature logic). Check: for Dec 1990, Feb 2017 and Dec 2025 the helper gives exactly the training features, and Dec 2025 reproduces the saved prediction (284.33 GWh).
- Decisions on the Predict page:
  - Prediction is limited to the physical maximum (400 MW x hours in the month), the rule from phase 6b. RF never exceeds it in practice; the app says so if it ever happens.
  - Input validation (src/predict.validate_rainfall): empty and negative values are errors; > 2,000 mm per month is an error (record month 1,292 mm); > 1,292 mm is a warning (more rain than any month since 1981).
  - Out-of-range caution (src/predict.unusual_inputs): warns when a rainfall input (current, lags, 3- and 6-month totals) is outside the range seen for that calendar month in training (1981-07 to 2017-01), with a 5 mm / 2% margin so recorded values are not flagged after rounding. Year is not checked (every future year is outside training; trees treat it like the latest training years).
  - Explanation text compares the last-3-month rainfall with the usual amount for those months and the prediction with the usual generation for that month (1981-2025 averages), and states the test MAE (about +/-17 GWh) and that the output is the synthetic series.
- Testing (Streamlit AppTest, headless, plus a real `streamlit run` start-up): all six pages load with no exceptions; model switching and overlay work; server starts with no errors or warnings in the terminal, health check ok, page HTTP 200. Not clicked through in a real browser.
- Predict tests (year 2026; rainfall oldest to newest):
  - Dry: June, Dec-Jun = 40, 20, 30, 30, 40, 50, 25 mm -> 88 GWh (usual 106; 31% of the 288 GWh maximum). Caution shown: drier than any June in training.
  - Normal: September, pre-filled averages Mar-Sep = 140, 127, 164, 156, 169, 199, 205 mm -> 115 GWh (usual 111; 40% of maximum). No warning.
  - Very wet (actual Jun-Dec 2014 rainfall): December, 185, 186, 228, 124, 318, 553, 1,184 mm -> 289 GWh (usual 225; 97% of the 298 GWh maximum, "at or near full power"). Simulated Dec 2014 was 297.6. No warning.
  - Extreme wet beyond the record: December, 200, 260, 300, 420, 650, 900, 1,150 mm -> 270 GWh. Caution shown (3-month total 2,700 mm vs training maximum 2,054 for December).
  - Negative value and 5,000 mm both give a friendly error and no prediction; 1,500 mm gives the record warning plus the caution.
- Sensitivity sweep (all 7 months scaled from the averages; * = caution shown): June 89*, 97*, 102, 109, 116, 124*, 136*, 219* GWh for x0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0; September 90*, 98*, 104, 115, 125, 131*, 179*, 241*; December 106*, 125*, 194, 268, 292, 258*, 256*, 251*. Within the training range the prediction rises with rainfall for every month, but not linearly (steps, then a jump towards full output, flat near the ceiling).
- Limitation found: December falls from 292 to ~255 GWh when all months are scaled 1.5x or more. Cause: unusually wet Jun-Sep before December (1.5x average = 1,094 mm, above any training year's Jun-Sep total of at most 1,027 mm). Scaling only Oct-Dec keeps December at ~292-296 GWh (near the ceiling, as expected). The Random Forest has no examples of this combination, and tree models cannot extrapolate, so its response there is not physical. The model was not changed; the app shows the caution in exactly these cases.

## Tests and UAT materials (2026-10-27, phase 9: tests/test_pipeline.py, docs/, src/analyse_uat.py)
- pytest 9.1.1 added to requirements.txt. `python -m pytest -v`: 5 passed, nothing needed fixing:
  - load_data() returns 540 rows (1981-01 to 2025-12, Generation_GWh present);
  - build_features() drops exactly 6 rows (MAX_LAG) and leaves no NaN (534 rows, columns in FEATURE_COLS order);
  - chronological_split() has no shared months, train ends before test starts, 427 train / 107 test;
  - models/best_model.joblib loads and predicts one test row (finite, >= 0);
  - feature order in best_model_info.json == model.feature_names_in_ == FEATURE_COLS (15 features).
- UAT plan (docs/uat_plan.md): 5-10 UTP students/staff (mix of non-experts and at least one domain tester, anonymous IDs P01...), ~25-30 min sessions, 10 tasks covering every page. Task done = correct answer without help within the time limit.
- Expected answers computed from the data and the saved RF model (re-check if the model changes): 2010-2015 average 247 mm/month, wettest Dec 2014 (1,184 mm); wettest months Nov-Dec; highest generation year 2023 (2,279 GWh); largest RF test miss Mar 2022 (actual 298, predicted 130); best model RF, RMSE 36.15; wet scenario Dec 2026 (Jun-Dec 150, 180, 200, 250, 400, 700, 900 mm) -> 296 GWh; dry scenario Aug 2026 (Feb-Aug 100, 110, 100, 120, 120, 130, 120 mm) -> 101 GWh (usual 112). Neither scenario triggers the out-of-range caution.
- Acceptance targets: overall task completion >= 80%, each task >= 60%, mean score >= 3.5/5 in each questionnaire category, and every tester completes T2 (understands the data is synthetic).
- Questionnaire (docs/uat_questionnaire.md): 12 Likert items (1-5), 3 per category (ease of use, clarity, navigation, usefulness of predictions), all positively worded to keep them simple; 3 open-ended questions.
- docs/uat_results_template.csv: one row per tester; Tn_done (yes/no), Tn_time_s, the 12 item codes, open1-3, comments. src/analyse_uat.py prints the pooled mean (and SD) per category, completion rate and median time (completed attempts only) per task, overall completion, and PASS / BELOW TARGET against the plan's targets. Blank Likert answers are skipped, not counted as 0; invalid yes/no or out-of-range scores stop the script with the tester ID. Checked on a made-up 3-tester file (not committed): results matched hand calculation.
- docs/user_guide.md: one-page guide to run and use the dashboard.

## Annual prediction on the Predict page, first version (2026-10-27; superseded by phase 8d below)
- Predict page now has two parts: (1) whole-year prediction from a past rainfall pattern, (2) the existing one-month prediction from user-entered rainfall (unchanged).
- Rainfall pattern options: "typical year" (1981-2025 average of each calendar month) or "same rainfall as" any past year 1982-2025 (1981 excluded: its January would need Jul-Dec 1980). The pattern covers 18 months (Jul of the previous year to Dec), because January needs 6 months of history.
- src/predict.py: year_months(), scenario_rainfall(), predict_year(). predict_year uses build_features (same as training), predicts 12 months, limits each to the 400 MW monthly maximum and sums them. New test (tests/test_pipeline.py, 6 passed): predicting 2014 from its own rainfall gives exactly the training feature rows for 2014.
- Results for 2026: typical year 1,611 GWh (published ~1,600); range over past-year patterns 1,283 GWh (like 1982, driest, 1,793 mm) to 2,045 GWh (like 2023, wettest, 4,237 mm); mean 1,627. Predicted total vs pattern rainfall: r = 0.87.
- Annual accuracy shown on the page, computed from reports/predictions_rf.csv (real rainfall, full test years 2018-2025): mean absolute error 114 GWh (about 5-6% of the annual total). Under-predicts the wet years 2022 (-184), 2023 (-234), 2024 (-335 GWh); other years within 60 GWh.
- Caution: the out-of-range check (unusual_inputs) is run for each of the 12 months. Patterns from 2017 and 2019-2025 have 1-12 months outside the training range for that calendar month (2022-2024: 11-12), which matches the under-prediction of those wet years. Typical year and 1982-2016 patterns: no months flagged.
- For a past year, the page also shows that year's simulated generation for reference, and notes that the model sees only rainfall (the simulation also tracks lake level and outages).
- Year box removed (same day): the predicted total is identical for every future year (checked 2018, 2026, 2027, 2028 leap year, 2050, 2100 for typical, 2014 and 2023 patterns), because the trees treat every Year after 2017 the same. The page uses the year after the data ends (2026) only to date the months, and says why there is no year to choose.

## Annual prediction reworked: planning range + editable forecast (2026-10-27, phase 8d)
- Why: the first version (choose any of 44 past years) only replayed past rainfall and looked like re-predicting history. The model converts rainfall into generation; it cannot forecast rainfall. The section is now framed as: "a rainfall scenario or an external rainfall forecast in, expected generation out".
- Planning range for next year (2026), shown as three numbers: Dry 1,566 GWh (rain like 1981, 2,263 mm), Typical 1,695 GWh (like 1985, 2,846 mm), Wet 1,981 GWh (like 2009, 3,417 mm). Scenario years: the training year (1981-2016) whose annual rainfall is closest to the 10th, 50th and 90th percentile of all 1981-2025 years (2,218 / 2,846 / 3,413 mm). Training years only, so each pattern is one the model learned from (nearest-to-percentile years from the test period, e.g. 2019 for dry, had 7-8 months outside the training range).
- Lead-in is real: Jan-Jun 2026 depend on the recorded Jul-Dec 2025 rainfall (2,627 mm vs a usual 1,921; Nov 2025 1,094 mm, Aug 2025 388 mm). That is why even the typical scenario is above the usual 1,600 GWh (Jan 2026 about 245-283 GWh in every scenario) and the dry scenario is only 34 GWh below usual.
- Editable table (st.data_editor) pre-filled from the chosen scenario: users can type a rainfall forecast. Cleared or out-of-range cells use the same validation as the monthly form (validate_rainfall; 0-2,000 mm).
- Caution now names the months that are outside the training range. Jan and Feb are flagged in every scenario, because Aug 2025 (388 mm) was wetter than any training August (max 353 mm) and is their lag-5/lag-6 input.
- Year box removed earlier in this phase: the Random Forest's highest split on Year is 2015.5 (6,403 Year splits checked), so every year from 2016 on is treated the same; any future year gives an identical total (checked 2018-2100). Limitation for the report: Year only separates periods up to 2015, and trees cannot extrapolate a trend beyond the training data.
- Code: src/predict.py scenario_years(), next_year_rainfall(), predict_year() (scenario_rainfall() from the first version removed). Tests: 8 passed (new: annual prediction matches the training feature table for 2014; next-year lead-in is the recorded Jul-Dec 2025; scenario years are training years in dry < typical < wet order). AppTest: planning range, scenario switch, editing a cell, clearing a cell (error, no prediction), monthly form (still 296 GWh for UAT T8), all pages load.
- UAT: T4 (wettest months) replaced by "expected generation next year from a dry to a wet year" (1,566 to 1,981 GWh). Future work: connect a seasonal rainfall forecast (e.g. ECMWF SEAS5) with bias correction to NASA POWER, to turn the scenario tool into an operational forecast.
