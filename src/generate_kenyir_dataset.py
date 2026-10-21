"""
Synthetic monthly hydropower generation for Kenyir (Sultan Mahmud Power Station)
driven by NASA POWER rainfall, using a simple reservoir water-balance model.

Pipeline per month t:
  1. Catchment runoff  : rainfall -> quickflow + groundwater store -> baseflow (lagged)
  2. Reservoir balance : S_t = S_{t-1} + inflow + direct lake rain - evaporation - release - spill
  3. Release rule      : storage-based hedging plus partial pass-through of current inflow;
                         full capacity when the lake is near full supply level
  4. Generation        : P = rho * g * Q * H * eta, capped by available units (outages)

Published plant figures used (cite these in the report):
  - Installed capacity 4 x 100 MW, net head ~120 m, avg output ~1,600 GWh/yr,
    storage 13,600 MCM, catchment 2,600 km2, lake area 370 km2 at 145 m,
    spill above 145 m (Wikipedia / power-technology.com / Malay Mail 2021).
Everything else is an assumption and is labelled as such below.
"""
import io
from pathlib import Path
import numpy as np
import pandas as pd

# Paths built from this file's location, so the script works from any working directory
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAIN_FILE = DATA_DIR / "POWER_Point_Monthly_19810101_20251231_005d02N_102d91E_LST.csv"
MODEL_FILE = DATA_DIR / "kenyir_synthetic_generation.csv"
DETAIL_FILE = DATA_DIR / "kenyir_simulation_details.csv"
SEED = 42

# ---------------- Published plant parameters ----------------
CAPACITY_MW = 400.0          # 4 x 100 MW
UNIT_MW = 100.0
NET_HEAD_FULL = 120.0        # m, net head at full supply level
FSL = 145.0                  # m, full supply level (spill above this)
LAKE_AREA_KM2 = 370.0        # at FSL
CATCHMENT_KM2 = 2600.0
TARGET_ANNUAL_GWH = 1600.0   # published average annual output (used for calibration)

# ---------------- Assumptions (state these in the report) ----------------
MOL = 125.0                  # m, assumed minimum operating level
ETA = 0.88                   # overall turbine-generator efficiency
EVAP_MM_MONTH = 110.0        # open-water evaporation, ~1,300 mm/yr
QUICK_FRAC = 0.35            # share of runoff reaching reservoir in the same month
BASEFLOW_K = 0.45            # fraction of groundwater store released per month
FIRM_MW = 165.0              # published continuous output, used as release-rule anchor
INFLOW_TRACK = 0.3           # share of current inflow passed through the turbines
INFLOW_NOISE_SD = 0.12       # lognormal noise: satellite vs true catchment rainfall
P_ONE_UNIT_OUT = 0.05        # monthly probability one unit is under maintenance
P_TWO_UNITS_OUT = 0.01
START_LEVEL = 138.0          # m, initial lake level Jan 1981
RHO_G = 1000 * 9.81


def load_rainfall(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    start = lines.index("-END HEADER-") + 1
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])))
    df = df[df.PARAMETER == "PRECTOTCORR_SUM"]
    months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
              "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    long = df.melt(id_vars="YEAR", value_vars=months, var_name="M", value_name="Rainfall_mm")
    long["Month"] = long.M.map({m: i + 1 for i, m in enumerate(months)})
    long["Date"] = pd.to_datetime(dict(year=long.YEAR, month=long.Month, day=1))
    long = long.sort_values("Date").reset_index(drop=True)
    long.loc[long.Rainfall_mm < 0, "Rainfall_mm"] = np.nan   # -999 = missing
    long["Rainfall_mm"] = long.Rainfall_mm.interpolate()
    return long[["Date", "Rainfall_mm"]]


def level_from_storage(s_live_mcm):
    # Simple prism: live storage above MOL spread over lake area (approximation)
    return MOL + s_live_mcm / LAKE_AREA_KM2      # MCM / km2 = m


def simulate(rain, runoff_coef, rng_seed=SEED, return_detail=False):
    rng = np.random.default_rng(rng_seed)
    n = len(rain)
    live_max = (FSL - MOL) * LAKE_AREA_KM2       # MCM
    s = (START_LEVEL - MOL) * LAKE_AREA_KM2
    gw = 0.0
    noise = rng.lognormal(0, INFLOW_NOISE_SD, n)
    u = rng.random(n)
    out = []
    for t in range(n):
        date, r = rain.Date.iloc[t], rain.Rainfall_mm.iloc[t]
        hours = date.days_in_month * 24
        secs = hours * 3600

        # 1. catchment runoff (MCM): mm * km2 / 1000 = MCM
        runoff = runoff_coef * r * CATCHMENT_KM2 / 1000 * noise[t]
        quick = QUICK_FRAC * runoff
        gw += (1 - QUICK_FRAC) * runoff
        base = BASEFLOW_K * gw
        gw -= base
        inflow = quick + base
        lake_net = (r - EVAP_MM_MONTH) * LAKE_AREA_KM2 / 1000
        s += inflow + lake_net

        # 2. available units
        units_out = 2 if u[t] < P_TWO_UNITS_OUT else (1 if u[t] < P_ONE_UNIT_OUT + P_TWO_UNITS_OUT else 0)
        cap_mw = CAPACITY_MW - units_out * UNIT_MW

        # 3. hedging release rule
        frac = np.clip(s / live_max, 0, 1.2)
        head = NET_HEAD_FULL - (FSL - level_from_storage(min(s, live_max)))
        inflow_mw = RHO_G * (inflow * 1e6 / secs) * head * ETA / 1e6
        target_mw = FIRM_MW * (0.2 + 0.6 * frac) + INFLOW_TRACK * inflow_mw
        if frac > 0.97:                          # high water: run hard to avoid spilling
            target_mw = cap_mw
        target_mw = min(target_mw, cap_mw)
        q = target_mw * 1e6 / (RHO_G * head * ETA)       # m3/s
        release = q * secs / 1e6                         # MCM
        release = min(release, max(s, 0))                # cannot go below MOL
        s -= release

        # 4. spill above FSL
        spill = max(s - live_max, 0.0)
        s -= spill

        gen_gwh = RHO_G * (release * 1e6 / secs) * head * ETA * hours / 1e9
        out.append(dict(Date=date, Rainfall_mm=r, Inflow_MCM=inflow, Release_MCM=release,
                        Spill_MCM=spill, Lake_Level_m=level_from_storage(s),
                        Units_Available=4 - units_out, Generation_GWh=gen_gwh))
    df = pd.DataFrame(out)
    return df if return_detail else df.Generation_GWh.mean() * 12


def calibrate(rain):
    # Bisection on runoff coefficient so mean annual generation ~= published 1,600 GWh
    lo, hi = 0.3, 1.2
    for _ in range(40):
        mid = (lo + hi) / 2
        if simulate(rain, mid) < TARGET_ANNUAL_GWH:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


if __name__ == "__main__":
    rain = load_rainfall(RAIN_FILE)
    c = calibrate(rain)
    detail = simulate(rain, c, return_detail=True)
    detail["Generation_GWh"] = detail.Generation_GWh.round(2)
    detail["Lake_Level_m"] = detail.Lake_Level_m.round(2)
    for col in ["Inflow_MCM", "Release_MCM", "Spill_MCM"]:
        detail[col] = detail[col].round(1)

    # Modelling file: only what the ML models are allowed to see
    model_df = detail[["Date", "Rainfall_mm", "Generation_GWh"]].copy()
    model_df["Date"] = model_df.Date.dt.strftime("%Y-%m-%d")
    model_df.to_csv(MODEL_FILE, index=False)

    # Diagnostics file: for the report only, NOT model inputs
    detail["Date"] = detail.Date.dt.strftime("%Y-%m-%d")
    detail.to_csv(DETAIL_FILE, index=False)

    print(f"Calibrated runoff coefficient: {c:.3f}")
    print(f"Mean annual generation: {detail.Generation_GWh.mean() * 12:.0f} GWh")
