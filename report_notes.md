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
| MLR | | | | |
| Random Forest | | | | |
| XGBoost | | | | |

## Final hyperparameters

## Problems and decisions
- 2026-10-21 (phase 0): src/generate_kenyir_dataset.py now reads and writes inside data/ using paths built from the script location. Not rerun, so the existing CSVs are unchanged. Added src/utils.py load_data() (parse Date, sort, Date index) so every notebook, script and the dashboard loads data the same way.

## Dashboard and UAT notes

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
