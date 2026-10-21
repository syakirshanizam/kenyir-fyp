"""Chronological train/test split (no shuffling, so the model is always tested on the future)."""
from features import FEATURE_COLS, TARGET


def chronological_split(df, train_frac=0.8):
    """Earliest train_frac of rows -> train, the rest -> test. Returns X_train, X_test, y_train, y_test."""
    # Sort first so "earliest" really means earliest in time
    df = df.sort_index()
    n_train = int(len(df) * train_frac)
    train, test = df.iloc[:n_train], df.iloc[n_train:]

    # Guard: every training month must come before every test month
    assert train.index.max() < test.index.min(), "Train and test periods overlap"

    print(f"Train: {train.index.min():%Y-%m} to {train.index.max():%Y-%m} ({len(train)} rows)")
    print(f"Test:  {test.index.min():%Y-%m} to {test.index.max():%Y-%m} ({len(test)} rows)")

    return train[FEATURE_COLS], test[FEATURE_COLS], train[TARGET], test[TARGET]
