"""Shared helpers used by the notebooks, training scripts and dashboard."""
from pathlib import Path
import pandas as pd

# Resolve from this file's location so imports work from notebooks/, app/ or the project root
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_FILE = DATA_DIR / "kenyir_synthetic_generation.csv"


def load_data(path=DATA_FILE):
    """Load the modelling dataset (Rainfall_mm, Generation_GWh) indexed by month.

    Generation_GWh is a SYNTHETIC target from the water-balance simulation.
    """
    df = pd.read_csv(path, parse_dates=["Date"])
    # Sorting guarantees chronological order before any lag features or time-based split
    df = df.sort_values("Date").set_index("Date")
    return df


if __name__ == "__main__":
    df = load_data()
    print("Shape:", df.shape)
    print("Date range:", df.index.min().date(), "to", df.index.max().date())
    print(df.head())
