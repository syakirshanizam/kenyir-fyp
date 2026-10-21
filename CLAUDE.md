# Project: Rainfall-Driven Hydropower Generation Prediction (Kenyir)

Final Year Project (UTP). Predict monthly hydropower generation from rainfall using
Multiple Linear Regression (baseline), Random Forest (comparison) and XGBoost (proposed
improved model), then deploy the best model in an interactive dashboard.

## Data
- Modelling file: `data/kenyir_synthetic_generation.csv` (Date, Rainfall_mm, Generation_GWh), monthly, 1981-01 to 2025-12, 540 rows.
- Diagnostics only: `data/kenyir_simulation_details.csv` (inflow, release, spill, lake level, units available). Do NOT use these columns as model inputs. Use them only for plots and explanation in the report.
- Rainfall source: NASA POWER (`data/POWER_Point_Monthly_19810101_20251231_005d02N_102d91E_LST.csv`).
- Generation is SYNTHETIC. It comes from a water-balance simulation (`src/generate_kenyir_dataset.py`) calibrated to Kenyir's published ~1,600 GWh/yr. Always label results as "synthetic target" in plots, dashboard text and documentation.
- Target column: `Generation_GWh`. Do not use any other generation column name.

## Modelling rules
- Chronological split only: earliest 80% train, latest 20% test. Never shuffle.
- Use `TimeSeriesSplit` for cross-validation and hyperparameter tuning. The test set is touched once, at the end.
- Features: current rainfall, lagged rainfall (1 to 6 months), rolling rainfall sums/means (3 and 6 months), month (and optionally sin/cos of month), year.
- All lag and rolling features must use past data only (no leakage from the future).
- Models: LinearRegression, RandomForestRegressor, XGBRegressor. Same data, same split, same metrics for all three.
- Metrics: RMSE, MAE, R2. Report all three for every model on the test set.
- Fixed random seed: 42.
- Tune XGBoost: learning_rate, max_depth, n_estimators.
- Save the selected model with joblib to `models/best_model.joblib`.

## Dashboard
- Streamlit app in `app/`.
- Pages/sections: rainfall trend, generation trend, actual vs predicted, model performance (RMSE, MAE, R2), user input prediction (enter rainfall values, get predicted GWh).
- Show a visible note that generation data is synthetic.

## Code style
- Python, pandas, numpy, scikit-learn, xgboost, matplotlib/seaborn, streamlit.
- Keep notebooks in `notebooks/`, reusable code in `src/`.
- Short comments explaining why, not what. I need to be able to explain every line in my viva.
- Make small changes and run the code after each step. Explain what changed.

## Report notes
- Log decisions, chosen features, final hyperparameters and metrics in `report_notes.md` as work progresses.
