"""Single-month prediction helpers used by the dashboard. Feature logic comes from features.py (not copied)."""
import pandas as pd
from features import build_features, FEATURE_COLS, MAX_LAG

PLANT_MW = 400               # 4 x 100 MW units at Kenyir
MAX_INPUT_RAIN_MM = 2000.0   # above this an entry is treated as a typing mistake (record month is ~1,292 mm)


def monthly_cap_gwh(month):
    """Most the plant can generate in a month: 400 MW running every hour of that month, in GWh."""
    return PLANT_MW * 24 * pd.Timestamp(month).days_in_month / 1000


def input_months(year, month):
    """The 7 months the user enters: 6 months before the target month, then the target month (oldest first)."""
    target = pd.Timestamp(year=year, month=month, day=1)
    # MAX_LAG + 1 months so that lag6 and the 6-month rolling window are complete for the target month
    return pd.date_range(end=target, periods=MAX_LAG + 1, freq="MS")


def validate_rainfall(values, labels):
    """Return a list of plain-language error messages (empty list = all inputs are usable)."""
    errors = []
    for v, label in zip(values, labels):
        if v is None:
            errors.append(f"{label}: please enter a rainfall amount (0 or more).")
        elif v < 0:
            errors.append(f"{label}: rainfall cannot be negative.")
        elif v > MAX_INPUT_RAIN_MM:
            errors.append(f"{label}: {v:,.0f} mm is unrealistically high for one month "
                          f"(the wettest month since 1981 had about 1,292 mm). Please check the value.")
    return errors


def build_input_row(year, month, rainfall):
    """Turn 7 monthly rainfall values (oldest first) into the model's 15 features for the target month."""
    months = input_months(year, month)
    if len(rainfall) != len(months):
        raise ValueError(f"Expected {len(months)} rainfall values, got {len(rainfall)}")
    history = pd.DataFrame({"Rainfall_mm": [float(r) for r in rainfall]}, index=months)
    # Same function as training, so lags, rolling sums and month/year terms are built identically
    row = build_features(history, dropna=False).iloc[[-1]][FEATURE_COLS]
    assert not row.isna().any(axis=None), "7 months of rainfall should fill every lag and rolling window"
    return row


def unusual_inputs(row, train_features):
    """Rainfall inputs of the target month that lie outside the range seen for the same calendar month in training.

    Tree models cannot extrapolate, so outside this range the prediction may stop rising (or even fall) with more rain.
    Returns a list of (plain-language name, value, training min, training max).
    """
    same_month = train_features[train_features["Month"] == row["Month"].iloc[0]]
    # Calendar terms are skipped (every future Year is outside training); the *_mean columns repeat the *_sum ones
    cols = [c for c in FEATURE_COLS if c.startswith("Rain") and not c.endswith("_mean")]
    out = []
    for col in cols:
        value, lo, hi = row[col].iloc[0], same_month[col].min(), same_month[col].max()
        # Small margin (5 mm or 2%) so a value equal to a recorded month after rounding is not flagged
        if value < lo - max(5, 0.02 * lo) or value > hi + max(5, 0.02 * hi):
            out.append((feature_label(col), value, lo, hi))
    return out


def feature_label(col):
    """Plain-language name of a rainfall feature, for messages shown to users."""
    if col == "Rainfall_mm":
        return "this month's rainfall"
    if col.startswith("Rain_lag"):
        k = int(col.replace("Rain_lag", ""))
        return f"rainfall {k} month{'s' if k > 1 else ''} before"
    window = col.replace("Rain_roll", "").split("_")[0]
    return f"{window}-month rainfall total"


def year_months(year):
    """The 18 months needed to predict every month of a year: Jul-Dec of the year before, then Jan-Dec."""
    # January needs rainfall from the 6 months before it, so the lead-in starts in July of the previous year
    return pd.date_range(start=pd.Timestamp(year=year - 1, month=7, day=1), periods=MAX_LAG + 12, freq="MS")


def scenario_rainfall(history, year, pattern):
    """18 months of rainfall for `year` (see year_months), taken from past records.

    pattern = "average": the 1981-2025 average for each calendar month (a typical year).
    pattern = a past year P: the rainfall actually recorded from Jul P-1 to Dec P, i.e. "what if `year` is like P".
    """
    months = year_months(year)
    rain = history["Rainfall_mm"]
    if pattern == "average":
        avg = rain.groupby(rain.index.month).mean()
        values = [avg[m.month] for m in months]
    else:
        values = rain.loc[f"{pattern - 1}-07":f"{pattern}-12"].to_numpy()
        if len(values) != len(months):
            raise ValueError(f"Not enough rainfall records for {pattern} (needs Jul {pattern - 1} to Dec {pattern})")
    return pd.Series(values, index=months, name="Rainfall_mm")


def predict_year(model, rainfall):
    """Predicted generation for each month of a year from 18 months of rainfall (output of scenario_rainfall).

    Returns (table, features): the table has one row per month with rainfall, prediction (limited to the plant
    maximum) and the monthly maximum; the features are the 12 model input rows, used for the out-of-range check.
    """
    # Same feature function as training; the first MAX_LAG rows are only lead-in history, so they are dropped
    feats = build_features(rainfall.to_frame(), dropna=False).iloc[MAX_LAG:][FEATURE_COLS]
    assert not feats.isna().any(axis=None), "18 months of rainfall should fill every lag and rolling window"
    caps = pd.Series([monthly_cap_gwh(m) for m in feats.index], index=feats.index)
    raw = pd.Series(model.predict(feats), index=feats.index)
    table = pd.DataFrame({"Rainfall_mm": feats["Rainfall_mm"], "Predicted_GWh": raw.clip(upper=caps),
                          "Cap_GWh": caps})
    return table, feats


def predict_generation(model, year, month, rainfall):
    """Predicted generation (GWh) for the target month, limited to the plant's physical maximum.

    Returns (prediction, uncapped model output, feature row, monthly cap).
    """
    row = build_input_row(year, month, rainfall)
    raw = float(model.predict(row)[0])
    cap = monthly_cap_gwh(row.index[0])
    # Physical rule from notebook 06b: the plant cannot exceed 400 MW for the whole month
    return min(raw, cap), raw, row, cap
