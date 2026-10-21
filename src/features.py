"""Feature engineering: turns monthly rainfall into model inputs (rainfall only, no simulation columns)."""
import numpy as np
import pandas as pd

TARGET = "Generation_GWh"
MAX_LAG = 6

FEATURE_COLS = (
    ["Rainfall_mm"]
    + [f"Rain_lag{k}" for k in range(1, MAX_LAG + 1)]
    + ["Rain_roll3_sum", "Rain_roll6_sum", "Rain_roll3_mean", "Rain_roll6_mean"]
    + ["Month", "Month_sin", "Month_cos", "Year"]
)


def build_features(df, dropna=True):
    """Build the feature table from a Date-indexed frame with Rainfall_mm (and optionally Generation_GWh).

    Every feature uses only the current month and earlier months, so nothing leaks from the future.
    """
    # Lags and rolling windows assume one row per month in time order
    df = df.sort_index()
    rain = df["Rainfall_mm"]
    feats = pd.DataFrame(index=df.index)

    feats["Rainfall_mm"] = rain
    # shift(k) gives the value from k rows earlier, i.e. rainfall k months before this month
    for k in range(1, MAX_LAG + 1):
        feats[f"Rain_lag{k}"] = rain.shift(k)

    # rolling(w) covers the current month and the w-1 months before it (window ends at "now", never ahead)
    for w in [3, 6]:
        feats[f"Rain_roll{w}_sum"] = rain.rolling(w).sum()
    for w in [3, 6]:
        feats[f"Rain_roll{w}_mean"] = rain.rolling(w).mean()

    # sin/cos place the months on a circle, so December (12) and January (1) end up next to each other
    feats["Month"] = df.index.month
    feats["Month_sin"] = np.sin(2 * np.pi * feats["Month"] / 12)
    feats["Month_cos"] = np.cos(2 * np.pi * feats["Month"] / 12)
    feats["Year"] = df.index.year

    if TARGET in df.columns:
        feats[TARGET] = df[TARGET]

    if dropna:
        # The first MAX_LAG months have no full rainfall history, so their lag/rolling values are NaN
        n_before = len(feats)
        feats = feats.dropna()
        print(f"Dropped {n_before - len(feats)} rows with NaN from lags/rolling windows "
              f"({n_before} -> {len(feats)} rows)")
    return feats


def check_no_leakage(df):
    """Prove the features never use future rainfall. Raises AssertionError if they do."""
    base = build_features(df, dropna=False)

    # Test 1: each lag must equal the rainfall exactly k months earlier
    for k in range(1, MAX_LAG + 1):
        expected = df["Rainfall_mm"].shift(k)
        assert base[f"Rain_lag{k}"].equals(expected), f"Rain_lag{k} is not rainfall from {k} months before"

    # Test 2: change all rainfall AFTER a cut-off date. If any feature up to the cut-off changes,
    # that feature must have looked into the future.
    cut = len(df) // 2
    changed = df.copy()
    changed.iloc[cut + 1:, changed.columns.get_loc("Rainfall_mm")] += 1000.0
    after = build_features(changed, dropna=False)
    cols = FEATURE_COLS
    assert base[cols].iloc[: cut + 1].equals(after[cols].iloc[: cut + 1]), \
        "A feature changed when only future rainfall was changed: future leakage!"

    # Sanity check that Test 2 can detect leakage: a centred window (uses the next month) must fail it
    leaky_base = df["Rainfall_mm"].rolling(3, center=True).sum()
    leaky_after = changed["Rainfall_mm"].rolling(3, center=True).sum()
    assert not leaky_base.iloc[: cut + 1].equals(leaky_after.iloc[: cut + 1]), \
        "Leakage test is too weak: it did not catch a deliberately leaky feature"

    print("Leakage check passed: lags match past rainfall, and changing future rainfall "
          "does not change any earlier feature.")
