# Rainfall-Driven Hydropower Generation Prediction (Kenyir)

Final Year Project, Universiti Teknologi PETRONAS.

Predicts monthly hydropower generation from rainfall using Multiple Linear Regression,
Random Forest and XGBoost, with an interactive Streamlit dashboard.

Note: the generation data is synthetic, produced by a reservoir water-balance simulation
driven by NASA POWER rainfall and calibrated to published Kenyir plant figures.

## Folder layout
```
data/        input datasets (NASA POWER rainfall, synthetic generation, simulation details)
notebooks/   EDA, feature engineering, modelling
src/         reusable code, including generate_kenyir_dataset.py
models/      saved trained model (joblib)
app/         Streamlit dashboard
report_notes.md   running notes for the final report
```

## Setup
```
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

## Run
```
streamlit run app/app.py
```

## Tests
```
python -m pytest -v
```

## User acceptance testing
See `docs/`: `uat_plan.md`, `uat_questionnaire.md`, `uat_results_template.csv` and `user_guide.md`.
Analyse filled results with `python src/analyse_uat.py docs/uat_results.csv`.
