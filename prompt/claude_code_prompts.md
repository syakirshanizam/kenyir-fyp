# Claude Code Prompts: Kenyir Rainfall-Hydropower FYP

How to use this file:
- Run the phases in order. Do not skip ahead.
- Paste one prompt at a time. Wait for it to finish and check the "Checkpoint" before moving on.
- If a phase goes wrong, do not stack more prompts on top. Use `git restore .` or `git checkout -- <file>` to go back to the last commit, then retry with a clearer prompt.
- If you open a new Claude Code session, paste the "Resume prompt" at the bottom first.
- Every phase ends with a git commit, so you always have a safe point to return to.

---

## Phase 0: Verify the project setup

```text
Read CLAUDE.md first and follow its rules.

Task: verify the project setup. Do not build any models.

1. List the project folder structure and confirm these exist: data/kenyir_synthetic_generation.csv, data/kenyir_simulation_details.csv, the NASA POWER rainfall CSV in data/, src/generate_kenyir_dataset.py, and the folders notebooks/, models/, app/.
2. Check that the Python environment has pandas, numpy, scikit-learn, xgboost, matplotlib, seaborn, streamlit, joblib and jupyter installed. Install anything missing into the current virtual environment and update requirements.txt.
3. In src/generate_kenyir_dataset.py, change the file paths so the script reads and writes inside data/ and works when run from the project root. Do NOT rerun it and do NOT overwrite the existing CSVs. Just fix the paths.
4. Create a file src/utils.py with a function load_data() that reads data/kenyir_synthetic_generation.csv, parses Date, sorts by Date, sets Date as the index and returns the DataFrame. Add a small test at the bottom under if __name__ == "__main__" that prints the shape and date range.
5. Run src/utils.py to confirm it works.
6. Make sure git is initialised and make a commit with the message "phase 0: setup verified".

At the end, tell me what you changed and anything that looked wrong.
```

Checkpoint: the shape prints as 540 rows with dates from 1981-01-01 to 2025-12-01, and the commit exists (`git log --oneline`).

---

## Phase 1: Exploratory data analysis

```text
Read CLAUDE.md first and follow its rules.

Task: exploratory data analysis (EDA) only. Do not build any models yet.

1. Create notebooks/01_eda.ipynb and use load_data() from src/utils.py.
2. Print the shape, dtypes, date range, missing values, duplicate dates and summary statistics.
3. Plot rainfall over time and generation over time (two stacked subplots, shared x-axis). Label the generation axis "Generation (GWh, synthetic)".
4. Plot the average monthly seasonal profile for rainfall and generation (mean by calendar month).
5. Plot a scatter of Rainfall_mm vs Generation_GWh for the same month, and print the Pearson and Spearman correlations.
6. Compute and plot the correlation between Generation_GWh and rainfall lagged by 0 to 6 months, so I can see which lags matter.
7. Add a box plot of generation by month, and a histogram of both variables.
8. Also load data/kenyir_simulation_details.csv and plot Lake_Level_m, Inflow_MCM and Spill_MCM over time, for explanation only. These columns must not be used as model inputs.
9. Under each plot, add a short markdown cell explaining what it shows in plain language I can explain in my viva.
10. At the end, add a markdown summary of key findings and which features look worth engineering.

Rules: pandas, matplotlib and seaborn only. Simple, commented code. Save every figure as a PNG in a new folder reports/figures/ (use clear filenames like eda_rainfall_vs_generation.png). Run the notebook top to bottom, fix errors, then tell me the main findings. Append a short EDA entry to report_notes.md. Commit with the message "phase 1: eda".
```

Checkpoint: you can see the lag-correlation plot and you understand which lags matter. Write one sentence yourself about what you see before moving on.

---

## Phase 2: Feature engineering and data split

```text
Read CLAUDE.md first and follow its rules. Use the EDA findings in report_notes.md to guide feature choices.

Task: build the features and the train/test split. Do not train any models yet.

1. Create src/features.py with a function build_features(df) that returns a feature DataFrame with these columns:
   - Rainfall_mm (current month)
   - Rain_lag1 to Rain_lag6 (previous 1 to 6 months)
   - Rain_roll3_sum and Rain_roll6_sum (sum of the previous 3 and 6 months, INCLUDING the current month)
   - Rain_roll3_mean and Rain_roll6_mean
   - Month (1 to 12), Month_sin and Month_cos
   - Year
   and the target Generation_GWh.
2. All lag and rolling features must use only current and past data. Add an assertion or a quick test that proves there is no future leakage (for example, shifting the data and checking values line up).
3. Drop the first rows that contain NaN because of lags, and print how many rows were dropped.
4. Create src/split.py with a function chronological_split(df, train_frac=0.8) that returns X_train, X_test, y_train, y_test. Earliest 80 percent is train and latest 20 percent is test. Never shuffle. Print the exact date ranges and row counts of both sets.
5. Create notebooks/02_features.ipynb that uses these functions, shows df.head(), the correlation of each feature with the target (bar chart sorted by absolute correlation), and a plot showing the train/test split on the generation time series. Add a markdown explanation under each output.
6. Save the processed dataset to data/processed_features.csv.

Rules: keep the code simple and commented. Run everything, fix errors, then summarise what was created. Append the feature list and split dates to report_notes.md. Commit with the message "phase 2: features and split".
```

Checkpoint: the train and test date ranges do not overlap, and the test set is the latest period (roughly 2017 to 2025).

---

## Phase 3: Baseline and sanity-check models

```text
Read CLAUDE.md first and follow its rules.

Task: build the evaluation helper and the baseline models. Do not train Random Forest or XGBoost yet.

1. Create src/evaluate.py with a function evaluate(y_true, y_pred, name) that returns RMSE, MAE and R2 in a dict, and a function results_table(list_of_dicts) that returns a sorted DataFrame.
2. Create notebooks/03_baselines.ipynb that uses the split from src/split.py and trains:
   a) Naive seasonal baseline: predict each test month using the mean generation of the same calendar month in the training set.
   b) Multiple Linear Regression using ALL engineered features (this is my official baseline model).
   c) Multiple Linear Regression using ONLY current-month rainfall (Rainfall_mm), to show how weak rainfall alone is.
3. Evaluate all three on the test set and show the results in one table.
4. Plot actual vs predicted over time for the test set for each model, and an actual-vs-predicted scatter with the 45 degree line.
5. Plot the residuals over time and a residual histogram for the MLR with all features.
6. Print the MLR coefficients (use standardised features for interpretation only) and explain which features matter most.
7. Add a markdown explanation under each output in plain language.
8. Save the MLR model to models/mlr.joblib and the test predictions to reports/predictions_mlr.csv.

Rules: scikit-learn only. Fixed seed 42 where relevant. Run everything, fix errors, then tell me the metrics. Append results to report_notes.md. Commit with the message "phase 3: baselines".
```

Checkpoint: MLR with all features should beat the rainfall-only model clearly. If it does not, tell Claude Code to check for a bug before continuing.

---

## Phase 4: Random Forest

```text
Read CLAUDE.md first and follow its rules.

Task: build the Random Forest comparison model.

1. Create notebooks/04_random_forest.ipynb using the same features and split as before.
2. Train a RandomForestRegressor with default-ish settings first (n_estimators=300, random_state=42) and evaluate it on the test set using src/evaluate.py.
3. Then tune it with GridSearchCV or RandomizedSearchCV using TimeSeriesSplit (n_splits=5) on the TRAINING set only. Search n_estimators, max_depth, min_samples_leaf and max_features with a sensible small grid. Use neg_root_mean_squared_error as scoring.
4. Print the best parameters and the cross-validated RMSE. Retrain on the full training set with the best parameters and evaluate once on the test set.
5. Show before-tuning vs after-tuning metrics in one table.
6. Plot actual vs predicted over time, the actual-vs-predicted scatter, residuals, and the feature importance bar chart (top 15).
7. Add a markdown explanation under each output.
8. Save the tuned model to models/random_forest.joblib and the test predictions to reports/predictions_rf.csv.

Rules: never use the test set for tuning. Run everything, fix errors, then report the metrics. Append results and best parameters to report_notes.md. Commit with the message "phase 4: random forest".
```

Checkpoint: the best parameters are saved in `report_notes.md`, and the test set was used only once, at the end.

---

## Phase 5: XGBoost (proposed improved model)

```text
Read CLAUDE.md first and follow its rules.

Task: build and tune the XGBoost model, which is my proposed improved model.

1. Create notebooks/05_xgboost.ipynb using the same features and split as before.
2. Train a default XGBRegressor (random_state=42) and evaluate it on the test set.
3. Tune it using RandomizedSearchCV or GridSearchCV with TimeSeriesSplit (n_splits=5) on the TRAINING set only. Tune learning_rate, max_depth and n_estimators as stated in my report, and also subsample, colsample_bytree and min_child_weight. Use neg_root_mean_squared_error as scoring.
4. Print the best parameters and cross-validated RMSE. Retrain on the full training set with the best parameters and evaluate once on the test set.
5. Show default vs tuned metrics in one table.
6. Plot actual vs predicted over time, the scatter with 45 degree line, residuals, and the feature importance (use both built-in gain importance and permutation importance on the test set, side by side).
7. Check for overfitting: compare training metrics vs test metrics and show a learning curve or training vs validation error against n_estimators.
8. Add a markdown explanation under each output.
9. Save the tuned model to models/xgboost.joblib and the test predictions to reports/predictions_xgb.csv.

Rules: never use the test set for tuning. Run everything, fix errors, then report the metrics. Append results and best parameters to report_notes.md. Commit with the message "phase 5: xgboost".
```

Checkpoint: you have a train vs test comparison. If train R2 is near 1 and test R2 is much lower, the model is overfitting, so ask Claude Code to tighten the regularisation (lower depth, add reg_lambda).

---

## Phase 6: Model comparison and final selection

```text
Read CLAUDE.md first and follow its rules.

Task: compare all models fairly and select the best one.

1. Create notebooks/06_comparison.ipynb. Load the saved models and the saved predictions from reports/. Do not retrain anything. Confirm all models were evaluated on the same test set (check the dates match).
2. Build one results table with these rows: Seasonal naive, MLR (rainfall only), MLR (all features), Random Forest (tuned), XGBoost (tuned). Columns: RMSE, MAE, R2. Highlight the best value per metric.
3. Plot all model predictions against the actual values on one chart, and a grouped bar chart of RMSE, MAE and R2.
4. Add an error analysis: RMSE by calendar month and by wet vs dry season for each model, and show where each model fails (for example, spill months or outage months). You may use data/kenyir_simulation_details.csv ONLY to explain these errors, not to train anything.
5. Test whether the differences are meaningful: compute bootstrap confidence intervals (1000 resamples, block bootstrap with blocks of 6 months) for the RMSE of each model on the test set.
6. Select the final model using the criteria in my report: lowest RMSE, lowest MAE, highest R2, with the best balance of accuracy and generalisation. Explain the choice in markdown. If the models are statistically close, say so honestly.
7. Copy the selected model to models/best_model.joblib and write models/best_model_info.json with the model name, feature list (in order), train and test date ranges, and the test metrics.
8. Export the final results table as reports/final_results.csv and all key figures as PNGs in reports/figures/.

Rules: be honest if the proposed XGBoost model does not win, and explain why. Append the final table and conclusion to report_notes.md. Commit with the message "phase 6: comparison and best model".
```

Checkpoint: `best_model.joblib` and `best_model_info.json` exist. If XGBoost did not win, that is still a valid result for your report. Do not force it.

---

## Phase 7: Robustness and validity checks

```text
Read CLAUDE.md first and follow its rules.

Task: run validity checks so I can defend the results in my viva.

1. Create notebooks/07_robustness.ipynb.
2. Feature ablation: retrain the best model with these feature sets and compare test RMSE, MAE and R2: (a) current rainfall only, (b) current rainfall plus lags, (c) current rainfall plus rolling features, (d) all rainfall features without Month/Year, (e) all features. Use the same tuned hyperparameters. Show one table and one bar chart.
3. Time-based validation: run an expanding-window evaluation with TimeSeriesSplit (n_splits=5) for MLR, Random Forest and XGBoost using the tuned parameters, and show the mean and standard deviation of RMSE and R2 per model.
4. Seed stability: retrain Random Forest and XGBoost with 5 different random seeds and report the mean and standard deviation of test metrics.
5. Leakage check: confirm no feature uses future data, and confirm that no column from kenyir_simulation_details.csv is in the feature list.
6. Different split check: repeat the comparison with a 70/30 chronological split and report whether the model ranking changes.
7. Add a markdown section called "Limitations" listing honestly: the target is synthetic and generated from the same rainfall by a simulator, outage randomness is unpredictable from rainfall, and results show how well models recover the simulated relationship rather than real plant behaviour.
8. Save the tables to reports/ and figures to reports/figures/.

Run everything, fix errors, then summarise whether the results are stable. Append key findings and the limitations text to report_notes.md. Commit with the message "phase 7: robustness".
```

Checkpoint: the ranking of models stays the same across splits and seeds, or you know why it does not.

---

## Phase 8: Streamlit dashboard

```text
Read CLAUDE.md first and follow its rules.

Task: build the Streamlit dashboard in app/app.py using models/best_model.joblib and models/best_model_info.json.

Requirements (from my project objectives):
1. Sidebar navigation with these sections: Overview, Rainfall Trends, Generation Trends, Actual vs Predicted, Model Performance, Predict.
2. Overview: short description of the project and a clearly visible note that the generation data is SYNTHETIC (water-balance simulation driven by NASA POWER rainfall, calibrated to published Kenyir figures).
3. Rainfall Trends: interactive line chart with a date range slider, plus monthly seasonal profile and annual totals.
4. Generation Trends: same for generation (GWh), plus annual totals compared to the published ~1,600 GWh/yr.
5. Actual vs Predicted: show the test-period actual vs predicted generation for the best model, with an option to switch to other models (MLR, Random Forest, XGBoost) using the saved predictions in reports/.
6. Model Performance: table of RMSE, MAE and R2 for all models (from reports/final_results.csv) and a bar chart, with the best model highlighted.
7. Predict: let the user choose a month and enter rainfall for the current month and the previous 6 months (pre-filled with historical monthly averages for that calendar month). Build the same features as src/features.py, call the model, and show the predicted generation in GWh with a short plain-language explanation. Validate inputs (no negative values, sensible maximum) and show friendly error messages.
8. Use st.cache_data and st.cache_resource so it loads fast. Use Plotly or Altair for interactive charts (add to requirements.txt).
9. Keep the layout clean, with simple wording that a non-technical user can understand. Add a footer with project name and the synthetic data note.

Rules: reuse the code in src/ (do not duplicate feature logic). Make sure the app runs with: streamlit run app/app.py. Run it, check there are no errors in the terminal, and test the Predict page with at least three different inputs (dry month, normal month, very wet month). Report the results of those tests. Commit with the message "phase 8: dashboard".
```

Checkpoint: the app opens, every page loads, and the Predict page gives sensible numbers (higher rainfall history should generally give higher generation, but not exactly linearly).

---

## Phase 9: Dashboard testing and UAT materials

```text
Read CLAUDE.md first and follow its rules.

Task: prepare the dashboard testing and user acceptance testing (UAT) materials.

1. Create tests/test_pipeline.py with pytest tests for: load_data() returns 540 rows, build_features() has no NaN after dropping lag rows, the chronological split has no date overlap, the saved best model loads and predicts a single sample, and the feature order in best_model_info.json matches the model input. Run pytest and fix anything that fails.
2. Create docs/uat_plan.md containing: purpose, who the testers are (5 to 10 students or staff), a list of 8 to 10 test tasks (for example "find the rainfall trend for 2010 to 2015", "predict generation for a wet month", "find which model performed best"), and success criteria for each task.
3. Create docs/uat_questionnaire.md with a Likert-scale (1 to 5) questionnaire covering ease of use, clarity of information, navigation and usefulness of predictions, plus 3 open-ended questions. Keep the wording simple.
4. Create docs/uat_results_template.csv with columns for tester ID, task completion (yes/no), time taken, each Likert answer, and comments, and create a small script src/analyse_uat.py that reads a filled version of this CSV and prints the mean score per category and a task completion rate.
5. Create docs/user_guide.md: a one-page guide on how to run and use the dashboard.

Commit with the message "phase 9: tests and uat materials".
```

Checkpoint: all pytest tests pass. Now actually run the UAT with real testers and fill in the CSV. Claude Code cannot do this part for you.

---

## Phase 10: Cleanup, reproducibility and GitHub

```text
Read CLAUDE.md first and follow its rules.

Task: clean up and make the project reproducible.

1. Review the whole project for leftover scratch code, unused files, hard-coded absolute paths and unclear names. List what you find, then fix it. Do not delete any data or saved models.
2. Create a run_all.py (or a Makefile) that reproduces the pipeline from the CSVs: build features, split, train and evaluate all models, save the best model and results. It must give the same results as the notebooks (seed 42).
3. Update README.md with: project summary, synthetic data note, folder layout, setup steps, how to reproduce the results, how to run the dashboard, and the final results table from reports/final_results.csv.
4. Make sure requirements.txt is complete and pinned to the versions currently installed (pip freeze for the needed packages only).
5. Check that .gitignore does not exclude anything needed (data, models, reports) and does exclude .venv and cache files.
6. Check for secrets or API keys in the repo and report if any are found.
7. Run run_all.py and the test suite one final time, then confirm everything passes.
8. Commit with the message "phase 10: cleanup and reproducibility", then show me the commands to push to GitHub and to tag this version as v1.0.

Report what you changed and anything I should double check.
```

Checkpoint: a fresh clone of the repo can be set up and run following only the README.

---

## Phase 11: Report support (Final Report, Chapters 4 and 5)

Use these after development is complete. Always check the numbers against your own results before pasting anything into your report, and rewrite in your own words.

```text
Read CLAUDE.md and report_notes.md first.

Task: prepare the results material for my final report. Do not invent any numbers. Use only values from reports/final_results.csv, models/best_model_info.json and the notebooks.

1. Create docs/results_for_report.md containing:
   a) Dataset description: sources, date range, number of rows, variables, how the synthetic generation data was produced (list the published plant figures and the assumptions used in src/generate_kenyir_dataset.py).
   b) Data preparation summary: cleaning steps, features created (with a table), split dates and row counts.
   c) Model configurations: the final hyperparameters for each model and the tuning method.
   d) Results: the final comparison table, and a list of the figures in reports/figures/ with suggested captions and which section each belongs in.
   e) Discussion points: which model performed best and why, which features mattered most, how the results compare with the literature in my interim report (Ekanayake et al., Qi et al., Atalay and Zor, Chowdhury et al.) in terms of the general pattern only, and what the error analysis showed.
   f) Limitations and threats to validity, including the synthetic target.
   g) Future work suggestions.
2. Create docs/figure_list.csv with columns: filename, suggested caption, suggested section.
3. Flag any result that looks suspicious or too good to be true, and explain what to double check.

Commit with the message "phase 11: report material".
```

---

## Resume prompt (use when you start a new Claude Code session)

```text
Read CLAUDE.md and report_notes.md first. Then run git log --oneline and list the project files in notebooks/, src/, models/, reports/ and app/. Tell me which phase of my project appears to be completed last, what the latest results are, and what the next step should be. Do not change anything yet.
```

---

## General tips
- If Claude Code asks for permission to run commands, read what it will run before approving.
- If a notebook breaks halfway, say: "Restart the kernel, run all cells from the top, and fix the first error you see."
- If you do not understand something it wrote, ask: "Explain this code line by line as if I need to present it to my supervisor."
- Never let it edit the data files in `data/`. If it tries, stop it.
- After each phase, spend two minutes reading `report_notes.md`. It becomes your report outline.
