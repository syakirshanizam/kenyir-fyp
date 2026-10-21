"""Evaluation helpers: the same three metrics for every model, so results are directly comparable."""
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def evaluate(y_true, y_pred, name):
    """Return RMSE, MAE and R2 for one model's predictions as a dict (one row of the results table)."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    # A length mismatch would otherwise give a confusing error deep inside sklearn
    assert y_true.shape == y_pred.shape, f"{name}: {y_true.shape} actual vs {y_pred.shape} predicted"

    return {
        "Model": name,
        # RMSE squares errors first, so big misses (e.g. full-output months) count extra
        "RMSE": root_mean_squared_error(y_true, y_pred),
        # MAE is the typical miss in GWh, every error weighted equally
        "MAE": mean_absolute_error(y_true, y_pred),
        # R2 = share of the variance explained (1 = perfect, 0 = no better than predicting the mean)
        "R2": r2_score(y_true, y_pred),
    }


def results_table(results, sort_by="RMSE"):
    """Combine evaluate() dicts into one DataFrame, best model first (lowest RMSE by default)."""
    table = pd.DataFrame(results).set_index("Model")
    # Lower is better for RMSE/MAE, higher is better for R2
    ascending = sort_by != "R2"
    return table.sort_values(sort_by, ascending=ascending)
