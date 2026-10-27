"""Pipeline checks: data loading, features, split and the saved best model.

Run from the project root:  python -m pytest -v
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pytest

# Same approach as app/app.py: put src/ on the path so its modules can import each other by name
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from utils import load_data
from features import build_features, FEATURE_COLS, MAX_LAG, TARGET
from split import chronological_split
from predict import next_year_rainfall, predict_year, scenario_years

MODEL_FILE = ROOT / "models" / "best_model.joblib"
INFO_FILE = ROOT / "models" / "best_model_info.json"


# scope="module": load and build once, then share across the tests in this file
@pytest.fixture(scope="module")
def data():
    return load_data()


@pytest.fixture(scope="module")
def features(data):
    return build_features(data)


@pytest.fixture(scope="module")
def split(features):
    return chronological_split(features)


@pytest.fixture(scope="module")
def model():
    return joblib.load(MODEL_FILE)


@pytest.fixture(scope="module")
def info():
    return json.loads(INFO_FILE.read_text())


def test_load_data_returns_540_rows(data):
    # 45 years x 12 months, 1981-01 to 2025-12
    assert len(data) == 540
    assert data.index.min().strftime("%Y-%m") == "1981-01"
    assert data.index.max().strftime("%Y-%m") == "2025-12"
    assert TARGET in data.columns


def test_build_features_has_no_nan(data, features):
    # Only the first MAX_LAG months lack a full rainfall history, so exactly those should be dropped
    assert len(features) == len(data) - MAX_LAG
    assert not features.isna().any(axis=None)
    assert list(features[FEATURE_COLS].columns) == FEATURE_COLS


def test_chronological_split_has_no_date_overlap(split):
    X_train, X_test, y_train, y_test = split
    # No month may appear in both sets, and every training month must come before every test month
    assert X_train.index.intersection(X_test.index).empty
    assert X_train.index.max() < X_test.index.min()
    # 80/20 of the 534 usable months
    assert (len(X_train), len(X_test)) == (427, 107)
    assert X_train.index.equals(y_train.index) and X_test.index.equals(y_test.index)


def test_best_model_predicts_single_sample(model, split):
    X_test = split[1]
    # Double brackets keep it a one-row DataFrame, the same shape the dashboard sends
    pred = model.predict(X_test.iloc[[0]])
    assert pred.shape == (1,)
    assert np.isfinite(pred[0]) and pred[0] >= 0


def test_feature_order_matches_model_input(model, info):
    # sklearn stores the column names it was trained on; a different order would silently give wrong predictions
    assert list(model.feature_names_in_) == info["features"]
    assert info["n_features"] == model.n_features_in_ == len(info["features"])
    # The dashboard builds inputs with FEATURE_COLS, so that must match too
    assert info["features"] == FEATURE_COLS


def test_annual_prediction_matches_feature_table(data, model):
    # Predicting a past year from its own rainfall must give the same 12 inputs and outputs as the training table
    table, feats = predict_year(model, data.loc["2013-07":"2014-12", "Rainfall_mm"])
    expected = build_features(data, dropna=False).loc["2014", FEATURE_COLS]
    assert len(table) == 12 and feats.index.equals(expected.index)
    assert np.allclose(feats.to_numpy(dtype=float), expected.to_numpy(dtype=float))
    assert (table["Predicted_GWh"] <= table["Cap_GWh"]).all()


def test_next_year_uses_real_lead_in(data):
    rain = next_year_rainfall(data, [100.0] * 12)
    # Jul-Dec 2025 must be the recorded rainfall; only Jan-Dec 2026 comes from the scenario
    assert rain.index[0].strftime("%Y-%m") == "2025-07" and rain.index[-1].strftime("%Y-%m") == "2026-12"
    assert np.allclose(rain.iloc[:MAX_LAG], data["Rainfall_mm"].iloc[-MAX_LAG:])
    assert (rain.iloc[MAX_LAG:] == 100.0).all()


def test_scenario_years_are_training_years_in_order(data):
    years = scenario_years(data, last_train_year=2016)
    totals = data["Rainfall_mm"].groupby(data.index.year).sum()
    assert all(y <= 2016 for y in years.values())
    assert totals[years["Dry"]] < totals[years["Typical"]] < totals[years["Wet"]]
