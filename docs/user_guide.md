# Kenyir Hydropower Dashboard: User Guide

The dashboard shows monthly rainfall and hydropower generation at Kenyir (1981 to 2025), compares three prediction models, and predicts a month's generation from rainfall that you enter.

> **Note:** the generation figures are **synthetic**. They come from a water-balance simulation calibrated to Kenyir's published ~1,600 GWh per year, not from measured station output. Rainfall is from NASA POWER.

## 1. Start the dashboard

**First time only** (in a terminal, from the project folder):
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**Every time:**
```
.venv\Scripts\activate
streamlit run app/app.py
```
The dashboard opens in your browser at <http://localhost:8501>. To stop it, press **Ctrl + C** in the terminal.

## 2. Pages

Use the menu on the left to move between pages.

| Page | What it shows | How to use it |
|------|---------------|---------------|
| **Overview** | What the project does, the data period, the best model and its typical error. | Start here. |
| **Rainfall Trends** | Monthly rainfall, the average for each month of the year, and yearly totals. | Drag the two ends of the **period slider** to choose the years. Hover over a chart to see exact values. |
| **Generation Trends** | Monthly generation (synthetic) against the plant maximum, the seasonal pattern, and yearly totals against the published ~1,600 GWh. | Same period slider as Rainfall Trends. |
| **Actual vs Predicted** | How close each model came on Feb 2017 to Dec 2025, months the models never saw while learning. | Pick a model at the top. Tick "Also show the other models" to compare them. The "Largest misses" table lists the worst months. |
| **Model Performance** | RMSE, MAE and R² for every model. The best model is marked ★. | RMSE and MAE are typical errors in GWh (lower is better). R² is how much of the ups and downs the model explains (higher is better, 1 = perfect). |
| **Predict** | (1) Next year's generation: a dry / typical / wet range, or a forecast from rainfall you type in. (2) A generation estimate for one month from your own rainfall. | See section 3. |

## 3. Make a prediction

**Next year (top of the Predict page):**

The model turns rainfall into generation. It does not forecast rainfall itself.
1. **Planning range:** three numbers show next year's generation if it is a **dry**, **typical** or **wet** year. Each uses the rainfall of a real past year.
2. **Month by month:** pick *Dry*, *Typical* or *Wet* to fill the table with that year's rainfall. To use a rainfall forecast, click a cell and type your own value. The result changes to "your rainfall". **Reset table to scenario** undoes your edits.
3. The page shows the annual total, a chart of monthly rainfall and generation, and the model's typical annual error (about ±114 GWh). January to June also use the rainfall already recorded in July to December of the year before. A caution names any month whose inputs are outside what the model learned from.

**One month, with your own rainfall (below the whole-year section):**
1. Choose the **month to predict** and the **year**.
2. Enter the rainfall (mm) for that month and the **6 months before it**. The first box is the month you are predicting. Each box starts with the long-term average for that month, so change only the months you want to.
3. Press **Predict generation**.

The result shows:
- the **predicted generation** (GWh),
- how it compares with the **usual** value for that month,
- what share of the **plant maximum** (400 MW for the whole month) it represents,
- a short explanation, and the model's typical error (about ±17 GWh).

Press **Reset rainfall to averages** to start again.

**Messages you may see:**
- **Red error box:** a value is empty, negative or above 2,000 mm. Fix it and press Predict again.
- **"Treat this prediction with caution":** your rainfall is outside what the model saw for that month while learning (1981 to 2017). The model cannot go beyond the patterns it learned, so the number is less reliable.
- **Prediction stops rising:** generation cannot go above the plant maximum (about 269 to 298 GWh per month, depending on the number of days).

## 4. Problems

| Problem | Fix |
|---------|-----|
| `streamlit` is not recognised, or `ModuleNotFoundError` | Activate the environment (`.venv\Scripts\activate`), then run `pip install -r requirements.txt`. |
| "Port 8501 is already in use" | Close the other dashboard, or run `streamlit run app/app.py --server.port 8502`. |
| Model file not found | `models/best_model.joblib` must exist. It is created by `notebooks/06_comparison.ipynb`. |
| Page looks stuck | Refresh the browser page (F5). |

To check that the data, features, split and saved model are working, run `python -m pytest` from the project folder.
