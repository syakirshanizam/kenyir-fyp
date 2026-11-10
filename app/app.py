"""Kenyir hydropower dashboard: rainfall, synthetic generation, model results and a monthly prediction tool.

Run from the project root:  streamlit run app/app.py
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# Reuse the project code in src/ (data loading, feature building, prediction helpers)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from utils import load_data
from features import build_features
from predict import (MAX_INPUT_RAIN_MM, input_months, monthly_cap_gwh, next_year_rainfall, predict_generation,
                     predict_year, scenario_years, unusual_inputs, validate_rainfall)
# Presentation only (CSS, chart template, KPI cards); kept apart so this file stays about data and logic
from ui_theme import hero, inject_css, kpi_row, notice, side_card, side_label, sidebar_brand

MODEL_DIR = ROOT / "models"
REPORT_DIR = ROOT / "reports"

PROJECT = "Rainfall-Driven Hydropower Generation Prediction (Kenyir)"
SYNTHETIC_NOTE = ("Generation figures are SYNTHETIC. They come from a water-balance simulation driven by NASA POWER "
                  "rainfall and calibrated to Kenyir's published figure of about 1,600 GWh per year. "
                  "They are not measured power station output.")
PUBLISHED_GWH_PER_YEAR = 1600
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
               "October", "November", "December"]

# Display order (simplest reference first) and one fixed colour per model, the same as in the report figures
MODEL_ORDER = ["Seasonal naive", "MLR (rainfall only)", "MLR (all features)", "Random Forest (tuned)",
               "XGBoost (tuned)"]
MODEL_COLORS = {"Random Forest (tuned)": "#2a78d6", "XGBoost (tuned)": "#eb6834", "MLR (all features)": "#1baf7a",
                "MLR (rainfall only)": "#eda100", "Seasonal naive": "#e87ba4"}
PREDICTION_FILES = {"Random Forest (tuned)": "predictions_rf.csv", "XGBoost (tuned)": "predictions_xgb.csv",
                    "MLR (all features)": "predictions_mlr.csv"}
RAIN_COLOR = "#38bdf8"     # water blue, the dashboard's main accent
GEN_COLOR = "#f59e0b"      # warm amber, the dashboard's highlight accent
ACTUAL_COLOR = "#8c8c8c"   # mid grey reads on both light and dark backgrounds
MUTED = "#3f4d63"          # bars that are not the highlighted (best) model; dim so the best one stands out
SCENARIO_ICONS = {"Dry": "☀️", "Typical": "🌦️", "Wet": "🌧️"}

st.set_page_config(page_title="Kenyir Hydropower Dashboard", page_icon="💧", layout="wide")
inject_css()


# ---------- Data loading (cached so pages switch instantly) ----------
@st.cache_data
def load_history():
    return load_data()


@st.cache_data
def load_results():
    return pd.read_csv(REPORT_DIR / "final_results.csv", index_col="Model")


@st.cache_data
def load_predictions():
    return {name: pd.read_csv(REPORT_DIR / f, parse_dates=["Date"], index_col="Date")
            for name, f in PREDICTION_FILES.items()}


@st.cache_data
def load_model_info():
    with open(MODEL_DIR / "best_model_info.json") as fh:
        return json.load(fh)


@st.cache_resource   # the model object is loaded once and shared, not copied on every rerun
def load_model():
    return joblib.load(MODEL_DIR / "best_model.joblib")


@st.cache_data
def load_train_features(train_end):
    # Features of the training months only, to tell users when their inputs go beyond what the model learned from
    return build_features(load_history(), dropna=False).dropna().loc[:train_end]


history = load_history()
results = load_results()
info = load_model_info()
TRAIN = load_train_features(info["train_period"]["end"])
BEST = info["model_name"]
RECORD_MAX_MM = history["Rainfall_mm"].max()
RAIN_MONTH_AVG = history["Rainfall_mm"].groupby(history.index.month).mean()
GEN_MONTH_AVG = history["Generation_GWh"].groupby(history.index.month).mean()
# Every year 1981-2025 has all 12 months, so these yearly sums are comparable
RAIN_YEAR_TOTAL = history["Rainfall_mm"].groupby(history.index.year).sum()


# ---------- Small shared pieces ----------
def style(fig, height=380, title=None):
    # Title pinned to the top edge and a taller top margin, so the legend gets its own row under the title
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=85 if title else 20, b=10),
                      title=dict(text=title, yref="container", y=1, yanchor="top", pad=dict(t=12)),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0), hovermode="x unified")
    return fig


def show(fig):
    # theme=None so the custom "kenyir" Plotly template (ui_theme.py) is used instead of Streamlit's own
    st.plotly_chart(fig, width="stretch", theme=None)


def date_range(df, key):
    """Month range slider; returns the rows inside the chosen range."""
    start, end = st.select_slider("Choose the period to show", options=list(df.index),
                                  value=(df.index[0], df.index[-1]), format_func=lambda d: d.strftime("%b %Y"),
                                  key=key)
    return df.loc[start:end]


def seasonal_profile(series, color, unit, title):
    prof = series.groupby(series.index.month).agg(["mean", "min", "max"]).reindex(range(1, 13))
    fig = go.Figure(go.Bar(
        x=MONTHS, y=prof["mean"], marker_color=color, customdata=prof[["min", "max"]].values,
        hovertemplate=f"%{{x}}: average %{{y:,.0f}} {unit}<br>lowest %{{customdata[0]:,.0f}}, "
                      f"highest %{{customdata[1]:,.0f}}<extra></extra>"))
    fig.update_yaxes(title=f"Average per month ({unit})")
    return style(fig, 340, title).update_layout(hovermode="closest")


def annual_totals(series, color, unit, title, reference=None, reference_label=None):
    by_year = series.groupby(series.index.year).agg(["sum", "count"])
    totals = by_year.loc[by_year["count"] == 12, "sum"]   # only complete years, so totals are comparable
    if totals.empty:
        st.info("Choose a period that contains at least one full calendar year to see annual totals.")
        return
    fig = go.Figure(go.Bar(x=totals.index, y=totals, marker_color=color,
                           hovertemplate=f"%{{x}}: %{{y:,.0f}} {unit}<extra></extra>"))
    fig.add_hline(y=totals.mean(), line_dash="dot", line_color=ACTUAL_COLOR,
                  annotation_text=f"Average {totals.mean():,.0f} {unit}", annotation_position="top left")
    if reference is not None:
        fig.add_hline(y=reference, line_dash="dash", line_color="#c0392b",
                      annotation_text=reference_label, annotation_position="bottom right")
    fig.update_yaxes(title=f"Total per year ({unit})")
    show(style(fig, 340, title).update_layout(hovermode="closest"))
    return totals


def synthetic_banner():
    notice("Synthetic data:", SYNTHETIC_NOTE)


def footer():
    st.divider()
    st.caption(f"**{PROJECT}** · Final Year Project, Universiti Teknologi PETRONAS  \n"
               f"Rainfall: NASA POWER monthly data (5.02°N, 102.91°E). {SYNTHETIC_NOTE}")


# ---------- Pages ----------
def page_overview():
    hero("💧", "Kenyir Hydropower: Rainfall and Generation", PROJECT)
    synthetic_banner()
    with st.container(border=True):
        st.markdown(
            "This dashboard shows how **rainfall** around Kenyir Lake (Terengganu) relates to the monthly **electricity "
            "generation** of the Kenyir hydroelectric station (4 × 100 MW). Three prediction methods were compared on "
            "the same data: Multiple Linear Regression (the simple baseline), Random Forest and XGBoost. "
            f"The best one, **{BEST.replace(' (tuned)', '')}**, is used on the *Predict* page.")

    best = results.loc[BEST]
    kpi_row([
        ("🗓️", "Data period", f"{history.index[0]:%b %Y} – {history.index[-1]:%b %Y}", f"{len(history)} months"),
        ("⚡", "Average generation (synthetic)",
         f"{history['Generation_GWh'].resample('YE').sum().mean():,.0f} GWh/yr"),
        ("🏆", "Best model", BEST.replace(" (tuned)", "")),
        ("🎯", "Typical error on unseen months", f"± {best['MAE']:.0f} GWh", f"R² = {best['R2']:.2f}"),
    ])

    left, right = st.columns(2)
    with left, st.container(border=True, height="stretch"):
        st.subheader("What you can do here")
        st.markdown(
            "- **Rainfall Trends** and **Generation Trends**: explore 45 years of monthly data, the yearly cycle and "
            "annual totals.\n"
            "- **Actual vs Predicted**: see how close each model came on 2017–2025, months the models never saw while "
            "learning.\n"
            "- **Model Performance**: compare the models' accuracy side by side.\n"
            "- **Predict**: get a whole year's generation from a past rainfall pattern (a typical year or a chosen past "
            "year), or enter rainfall for one month and the 6 months before it to estimate that month's generation.")
    with right, st.container(border=True, height="stretch"):
        st.subheader("How the prediction works")
        st.markdown(
            "Rain fills the lake slowly, so generation depends on rainfall over **several months**, not just the "
            "current one. The model uses this month's rainfall, the rainfall in each of the previous 6 months, 3- and "
            "6-month rainfall totals, the calendar month and the year. It learned from 1981–2017 and was tested on "
            "2017–2025.")
    footer()


def page_rainfall():
    hero("🌧️", "Rainfall Trends",
         "Monthly rainfall at Kenyir from NASA POWER (satellite and weather-model estimate, mm per month).")
    with st.container(border=True):
        d = date_range(history, "rain_range")
        smooth_on = st.checkbox("Show 12-month average (smooths out the seasons)", value=True, key="rain_smooth")
    rain = d["Rainfall_mm"]
    wettest = rain.idxmax()
    kpi_row([
        ("💧", "Average per month", f"{rain.mean():,.0f} mm"),
        ("🌊", "Wettest month", f"{rain.max():,.0f} mm", f"{wettest:%b %Y}"),
        ("☀️", "Driest month", f"{rain.min():,.0f} mm", f"{rain.idxmin():%b %Y}"),
    ])

    fig = go.Figure(go.Scatter(x=rain.index, y=rain, mode="lines", name="Monthly rainfall",
                               line=dict(color=RAIN_COLOR, width=1.5),
                               hovertemplate="%{y:,.0f} mm<extra>Monthly</extra>"))
    if smooth_on:
        smooth = history["Rainfall_mm"].rolling(12).mean().loc[d.index]
        fig.add_scatter(x=smooth.index, y=smooth, mode="lines", name="12-month average",
                        line=dict(color=ACTUAL_COLOR, width=2.5), hovertemplate="%{y:,.0f} mm<extra>12-month</extra>")
    fig.update_yaxes(title="Rainfall (mm per month)")
    with st.container(border=True):
        show(style(fig, 400, "Monthly rainfall"))

    left, right = st.columns(2)
    with left, st.container(border=True, height="stretch"):
        show(seasonal_profile(rain, RAIN_COLOR, "mm", "Seasonal profile: average rainfall by month"))
        st.caption("Most rain falls in **November–December** (north-east monsoon). February to September is much "
                   "drier. Hover over a bar to see the lowest and highest value for that month.")
    with right, st.container(border=True, height="stretch"):
        annual_totals(rain, RAIN_COLOR, "mm", "Annual rainfall totals")
    footer()


def page_generation():
    hero("⚡", "Generation Trends",
         "Monthly electricity generation of the Kenyir station (synthetic, GWh per month) against the plant maximum.")
    synthetic_banner()
    with st.container(border=True):
        d = date_range(history, "gen_range")
    gen = d["Generation_GWh"]
    cap = pd.Series([monthly_cap_gwh(m) for m in d.index], index=d.index)
    full = gen >= cap - 0.01
    kpi_row([
        ("⚡", "Average per month", f"{gen.mean():,.0f} GWh"),
        ("📈", "Highest month", f"{gen.max():,.0f} GWh", f"{gen.idxmax():%b %Y}"),
        ("🔋", "Months at full power (400 MW)", f"{full.sum()} of {len(gen)}", f"{full.mean():.0%}"),
    ])

    fig = go.Figure(go.Scatter(x=gen.index, y=gen, mode="lines", name="Monthly generation (synthetic)",
                               line=dict(color=GEN_COLOR, width=1.5), hovertemplate="%{y:,.0f} GWh<extra></extra>"))
    fig.add_scatter(x=cap.index, y=cap, mode="lines", name="Plant maximum (400 MW all month)",
                    line=dict(color=ACTUAL_COLOR, width=1, dash="dot"), hovertemplate="max %{y:,.0f} GWh<extra></extra>")
    fig.update_yaxes(title="Generation (GWh per month)")
    with st.container(border=True):
        show(style(fig, 400, "Monthly generation (synthetic)"))

    left, right = st.columns(2)
    with left, st.container(border=True, height="stretch"):
        show(seasonal_profile(gen, GEN_COLOR, "GWh", "Seasonal profile: average generation by month"))
        st.caption("Generation peaks in **December–January**, about a month after the rainfall peak, because the "
                   "lake has to fill first.")
    with right, st.container(border=True, height="stretch"):
        totals = annual_totals(gen, GEN_COLOR, "GWh", "Annual generation vs published figure",
                               reference=PUBLISHED_GWH_PER_YEAR, reference_label="Published ~1,600 GWh/yr")
        if totals is not None:
            st.caption(f"Simulated yearly totals average **{totals.mean():,.0f} GWh** in this period "
                       f"(range {totals.min():,.0f}–{totals.max():,.0f}). The simulation was calibrated so that the "
                       f"1981–2025 average matches the published ~{PUBLISHED_GWH_PER_YEAR:,} GWh per year; wet years "
                       "produce more, dry years less.")
    footer()


def page_actual_vs_predicted():
    hero("🎯", "Actual vs Predicted",
         "How close each model came on the test months it never saw while learning.")
    synthetic_banner()
    preds = load_predictions()
    options = [BEST] + [m for m in PREDICTION_FILES if m != BEST]
    with st.container(border=True):
        choice = st.radio("Model", options, horizontal=True, key="avp_model",
                          format_func=lambda m: f"{m} ★ best" if m == BEST else m)
        others = st.checkbox("Also show the other models", key="avp_all")
        p = preds[choice]
        st.caption(f"Test period {p.index[0]:%b %Y} – {p.index[-1]:%b %Y} ({len(p)} months). The models never saw "
                   "these months while learning, so this is a fair test.")

    r = results.loc[choice]
    kpi_row([
        ("📏", "Typical error (MAE)", f"{r['MAE']:.1f} GWh"),
        ("📐", "Error with big misses weighted more (RMSE)", f"{r['RMSE']:.1f} GWh"),
        ("📊", "Share of ups and downs explained (R²)", f"{r['R2']:.2f}"),
    ])

    fig = go.Figure()
    fig.add_scatter(x=p.index, y=p["Actual_GWh"], mode="lines", name="Actual (synthetic)",
                    line=dict(color=ACTUAL_COLOR, width=3), hovertemplate="%{y:,.0f} GWh")
    for m in ([*PREDICTION_FILES] if others else [choice]):
        fig.add_scatter(x=preds[m].index, y=preds[m]["Predicted_GWh"], mode="lines", name=m,
                        line=dict(color=MODEL_COLORS[m], width=2.5 if m == choice else 1.2),
                        opacity=1 if m == choice else 0.7, hovertemplate="%{y:,.0f} GWh")
    fig.update_yaxes(title="Generation (GWh per month)")
    with st.container(border=True):
        show(style(fig, 420, "Test period: actual vs predicted generation"))

    left, right = st.columns([1, 1])
    with left, st.container(border=True, height="stretch"):
        lim = [0, max(p["Actual_GWh"].max(), p["Predicted_GWh"].max()) * 1.05]
        sc = go.Figure()
        sc.add_scatter(x=lim, y=lim, mode="lines", name="Perfect prediction",
                       line=dict(color=ACTUAL_COLOR, dash="dash", width=1), hoverinfo="skip")
        sc.add_scatter(x=p["Actual_GWh"], y=p["Predicted_GWh"], mode="markers", name=choice,
                       marker=dict(color=MODEL_COLORS[choice], size=9, line=dict(color="#0b1220", width=1)),
                       customdata=p.index.strftime("%b %Y"),
                       hovertemplate="%{customdata}<br>actual %{x:,.0f} GWh<br>predicted %{y:,.0f} GWh<extra></extra>")
        sc.update_xaxes(title="Actual (GWh)", range=lim)
        sc.update_yaxes(title="Predicted (GWh)", range=lim)
        show(style(sc, 400, "Each dot is one month").update_layout(hovermode="closest"))
        st.caption("Dots on the dashed line are perfect. Dots below it: the model predicted too little.")
    with right, st.container(border=True, height="stretch"):
        st.markdown("**Largest misses**")
        worst = p.assign(Miss=p["Actual_GWh"] - p["Predicted_GWh"]).reindex(
            (p["Actual_GWh"] - p["Predicted_GWh"]).abs().sort_values(ascending=False).index[:6])
        table = pd.DataFrame({"Month": worst.index.strftime("%b %Y"), "Actual (GWh)": worst["Actual_GWh"].round(0),
                              "Predicted (GWh)": worst["Predicted_GWh"].round(0),
                              "Actual − predicted": worst["Miss"].round(0)})
        st.dataframe(table, hide_index=True, width="stretch")
        st.caption("The biggest misses are months when the simulated lake stayed full after the monsoon and the "
                   "station kept running at full power with little rain (predicted too low), and December 2025, "
                   "when two of the four units were out of service in the simulation. Rainfall alone cannot "
                   "reveal either.")
    footer()


def page_performance():
    hero("📊", "Model Performance",
         "RMSE, MAE and R² for every model on the same unseen test months.")
    synthetic_banner()
    with st.container(border=True):
        st.markdown(
            "All models were tested on the same **107 months (Feb 2017 – Dec 2025)** that none of them saw while "
            "learning.\n"
            "- **RMSE** and **MAE** are the size of a typical error in GWh: **lower is better**. RMSE counts big "
            "misses more heavily.\n"
            "- **R²** is the share of the month-to-month ups and downs the model explains: **higher is better** "
            "(1 = perfect).")

        rows = results.loc[[m for m in MODEL_ORDER if m in results.index]]
        table = pd.DataFrame({
            "Model": [f"★ {m}" if m == BEST else m for m in rows.index],
            "RMSE (GWh)": rows["RMSE"].round(2),
            "MAE (GWh)": rows["MAE"].round(2),
            "R²": rows["R2"].round(3),
            "RMSE likely range (95%)": [f"{lo:.1f} – {hi:.1f}" for lo, hi in zip(rows["RMSE_CI95_low"],
                                                                                rows["RMSE_CI95_high"])],
        })
        highlight = lambda r: ["font-weight: bold; background-color: rgba(56, 189, 248, 0.15)"] * len(r) \
            if r["Model"].startswith("★") else [""] * len(r)
        st.dataframe(table.style.apply(highlight, axis=1).format({"RMSE (GWh)": "{:.2f}", "MAE (GWh)": "{:.2f}",
                                                                   "R²": "{:.3f}"}),
                     hide_index=True, width="stretch")

    fig = make_subplots(rows=1, cols=3, subplot_titles=["RMSE (lower is better)", "MAE (lower is better)",
                                                        "R² (higher is better)"], horizontal_spacing=0.08)
    colors = [MODEL_COLORS[m] if m == BEST else MUTED for m in rows.index]
    labels = [m.replace(" (", "<br>(") for m in rows.index]
    for col, metric in enumerate(["RMSE", "MAE", "R2"], start=1):
        error = None
        if metric == "RMSE":   # whiskers show the 95% bootstrap range of RMSE
            error = dict(type="data", symmetric=False, array=rows["RMSE_CI95_high"] - rows["RMSE"],
                         arrayminus=rows["RMSE"] - rows["RMSE_CI95_low"], color=ACTUAL_COLOR, thickness=1.2)
        fmt = ".3f" if metric == "R2" else ".1f"
        fig.add_bar(x=labels, y=rows[metric], marker_color=colors, error_y=error, showlegend=False,
                    text=[f"{v:{fmt}}" for v in rows[metric]], textposition="inside",
                    hovertemplate=f"%{{x}}<br>{metric} %{{y:{fmt}}}<extra></extra>", row=1, col=col)
    fig.update_yaxes(title_text="GWh", row=1, col=1)
    fig.update_yaxes(title_text="GWh", row=1, col=2)
    fig.update_xaxes(tickfont=dict(size=10))
    with st.container(border=True):
        show(style(fig, 430).update_layout(hovermode="closest"))
        st.caption(f"Coloured bar = selected model ({BEST}). Whiskers on RMSE show the likely range if the test "
                   "period had been slightly different (block bootstrap).")

    with st.container(border=True):
        st.subheader("How sure are we?")
        st.markdown(
            "- Random Forest and XGBoost both clearly beat the simple baselines, with a much smaller typical error "
            "(MAE) than linear regression.\n"
            "- Random Forest and XGBoost are **very close**. The difference between them is not statistically "
            "significant, and the ranking stayed the same across different random seeds and a 70/30 split "
            "(robustness checks, notebook 07).\n"
            f"- **{BEST}** was chosen because it was best on all three measures and never predicts more than the "
            "plant can physically produce.")
    footer()


def annual_prediction():
    """Next year's generation: a dry / typical / wet planning range, plus editable monthly rainfall for a forecast."""
    year = history.index.year.max() + 1
    st.subheader(f"1. Prediction for next year ({year})")
    st.markdown(
        "The model turns rainfall into generation; it does **not** forecast rainfall. This section shows what "
        f"{year} could produce in a **dry, typical or wet** year, using rainfall that really happened in past years. "
        "If you have a rainfall forecast, type it into the monthly table to get a forecast of generation.")

    # Training years only (the last full one is the year before training ends in Jan 2017), so each pattern is known
    years = scenario_years(history, int(info["train_period"]["end"][:4]) - 1)
    scenario_rain = {name: history.loc[str(y), "Rainfall_mm"].to_numpy() for name, y in years.items()}
    model = load_model()
    usual_total = GEN_MONTH_AVG.sum()

    with st.container(border=True):
        st.markdown(f"**Planning range for {year}**")
        cards = []
        for name, y in years.items():
            total = predict_year(model, next_year_rainfall(history, scenario_rain[name]))[0]["Predicted_GWh"].sum()
            cards.append((SCENARIO_ICONS.get(name, "💧"), f"{name} year (rain like {y}: {RAIN_YEAR_TOTAL[y]:,.0f} mm)",
                          f"{total:,.0f} GWh", f"{total - usual_total:+,.0f} GWh vs usual"))
        kpi_row(cards)
        st.caption("Dry, typical and wet use the 1981–2016 year whose total rainfall is closest to the driest 10%, "
                   "the middle and the wettest 10% of all 1981–2025 years. Only years the model learned from are "
                   f"used, so each pattern is one it knows. 'Usual' is the 1981–2025 average of {usual_total:,.0f} "
                   "GWh per year.")

    # Inputs and result share one card; box.columns keeps the logic below unchanged
    box = st.container(border=True)
    box.markdown("**Month by month: pick a scenario, or type in your own rainfall (e.g. a forecast)**")
    left, right = box.columns([1, 2])
    with left:
        choice = st.radio("Start from", list(years), index=1, horizontal=True, key="year_scenario",
                          format_func=lambda n: f"{n} ({years[n]})")
        st.session_state.setdefault("year_reset", 0)
        start = scenario_rain[choice]
        # The key includes the scenario, so picking another scenario refills the table with its rainfall
        edited = st.data_editor(
            pd.DataFrame({"Month": [f"{m} {year}" for m in MONTHS], "Rainfall (mm)": start}),
            key=f"year_rain_{choice}_{st.session_state['year_reset']}", hide_index=True, disabled=["Month"],
            width="stretch", column_config={"Rainfall (mm)": st.column_config.NumberColumn(
                min_value=0.0, max_value=MAX_INPUT_RAIN_MM, step=10.0, format="%.0f")})
        if st.button("Reset table to scenario", key="year_reset_btn"):
            st.session_state["year_reset"] += 1
            st.rerun()

    # A cleared cell comes back as NaN; turn it into None so validate_rainfall reports it as missing
    values = [None if pd.isna(v) else float(v) for v in edited["Rainfall (mm)"]]
    errors = validate_rainfall(values, edited["Month"])
    if errors:
        right.error("Please fix these inputs:\n\n" + "\n".join(f"- {e}" for e in errors))
        return
    is_edited = not np.allclose(values, start)
    table, feats = predict_year(model, next_year_rainfall(history, values))
    total, cap_total, rain_total = table["Predicted_GWh"].sum(), table["Cap_GWh"].sum(), table["Rainfall_mm"].sum()

    with right:
        source = "your rainfall" if is_edited else f"{choice.lower()} year, rain like {years[choice]}"
        kpi_row([
            ("⚡", f"Predicted generation ({source})", f"{total:,.0f} GWh", f"{total - usual_total:+,.0f} GWh vs usual"),
            ("🌧️", f"Rainfall in {year}", f"{rain_total:,.0f} mm",
             f"{rain_total - RAIN_MONTH_AVG.sum():+,.0f} mm vs usual"),
            ("🔋", "Share of the plant's maximum", f"{total / cap_total:.0%}", f"maximum {cap_total:,.0f} GWh"),
        ])

        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.35, 0.65], vertical_spacing=0.1,
                            subplot_titles=["Rainfall (mm)", "Generation (GWh)"])
        fig.add_bar(x=MONTHS, y=table["Rainfall_mm"], marker_color=RAIN_COLOR, name="Rainfall",
                    hovertemplate="%{y:,.0f} mm", row=1, col=1)
        fig.add_bar(x=MONTHS, y=table["Predicted_GWh"], marker_color=MODEL_COLORS[BEST], name="Predicted",
                    hovertemplate="%{y:,.0f} GWh", row=2, col=1)
        fig.add_scatter(x=MONTHS, y=GEN_MONTH_AVG.values, mode="lines+markers", name="Usual (1981–2025 average)",
                        line=dict(color=ACTUAL_COLOR, width=2), hovertemplate="%{y:,.0f} GWh", row=2, col=1)
        fig.add_scatter(x=MONTHS, y=table["Cap_GWh"], mode="lines", name="Plant maximum",
                        line=dict(color=ACTUAL_COLOR, dash="dot", width=1), hovertemplate="max %{y:,.0f} GWh",
                        row=2, col=1)
        show(style(fig, 440))

    # Same check as the monthly prediction, applied to each of the 12 months; naming the months makes it actionable
    flagged = [f"{m:%b}" for i, m in enumerate(feats.index) if unusual_inputs(feats.iloc[[i]], TRAIN)]
    if flagged:
        st.warning(f"**Treat these months with caution: {', '.join(flagged)}.** Their rainfall inputs (which include "
                   f"the recorded Jul–Dec {year - 1} rainfall for January to June) are outside what the model saw for "
                   "those months while learning (1981–2017). The model can only repeat patterns it has seen, so these "
                   "months are less reliable.", icon="⚠️")

    lead = history["Rainfall_mm"].iloc[-6:]
    usual_lead = sum(RAIN_MONTH_AVG[m.month] for m in lead.index)
    st.caption(f"January to June also depend on the rainfall already recorded in Jul–Dec {year - 1} ("
               + ", ".join(f"{m:%b} {v:,.0f}" for m, v in lead.items())
               + f" mm; {lead.sum():,.0f} mm in total against a usual {usual_lead:,.0f} mm). This part is real data, "
               "not a scenario.")

    # Annual accuracy from the saved test predictions (real rainfall), only for test years with all 12 months
    p = load_predictions()[BEST]
    by_year = p.groupby(p.index.year).agg(Actual=("Actual_GWh", "sum"), Predicted=("Predicted_GWh", "sum"),
                                          Months=("Actual_GWh", "size"))
    full = by_year[by_year["Months"] == 12]
    miss = full["Predicted"] - full["Actual"]
    worst = miss.abs().idxmax()
    st.info(f"On the full test years {full.index[0]}–{full.index[-1]}, this model's annual totals were off by about "
            f"±{miss.abs().mean():,.0f} GWh ({(miss.abs() / full['Actual']).mean():.0%}) on average, using the real "
            f"rainfall of those years. The largest miss was {worst}: {abs(miss[worst]):,.0f} GWh too "
            f"{'low' if miss[worst] < 0 else 'high'}. A rainfall forecast adds its own error on top. The prediction is "
            "for the **synthetic** generation series.", icon="ℹ️")

    with st.expander("Month-by-month numbers"):
        st.dataframe(pd.DataFrame({
            "Month": MONTHS,
            "Rainfall (mm)": table["Rainfall_mm"].round(0),
            "Predicted (GWh)": table["Predicted_GWh"].round(0),
            "Usual (GWh)": GEN_MONTH_AVG.values.round(0),
            "Plant maximum (GWh)": table["Cap_GWh"].round(0),
        }), hide_index=True, width="stretch")


def page_predict():
    hero("🔮", "Predict Generation",
         "Expected generation for next year from a rainfall scenario, or for one month from your own rainfall.")
    synthetic_banner()
    annual_prediction()

    st.divider()
    st.subheader("2. Prediction for one month (your own rainfall)")
    with st.container(border=True):
        st.markdown(
            "Choose a month, then enter the rainfall for that month and the **6 months before it**. The boxes start "
            "with the **average rainfall since 1981** for each calendar month; change them to try your own scenario.")

        c1, c2, _ = st.columns([1, 1, 2])
        month = c1.selectbox("Month to predict", range(1, 13), index=0, format_func=lambda m: MONTH_NAMES[m - 1],
                             key="pred_month")
        year = c2.number_input("Year", min_value=1982, max_value=2100, value=2026, step=1, key="pred_year",
                               help="The model learned from 1981–2017. For later years it behaves like the most "
                                    "recent years it learned from.")
    months = input_months(int(year), int(month))
    labels = [f"{m:%b %Y}" for m in months]
    st.session_state.setdefault("pred_reset", 0)

    # Show the target month first, then step back in time; keys include the month so a new month refills defaults
    order = list(range(len(months)))[::-1]
    with st.form("predict_form"):
        st.markdown("**Rainfall (mm)**")
        values = [None] * len(months)
        cols = st.columns(4)
        for slot, i in enumerate(order):
            ago = len(months) - 1 - i
            when = "this month" if ago == 0 else f"{ago} month{'s' if ago > 1 else ''} before"
            values[i] = cols[slot % 4].number_input(
                f"{labels[i]} ({when})", value=float(round(RAIN_MONTH_AVG[months[i].month])), step=10.0,
                format="%.0f", key=f"rain_{year}_{month}_{i}_{st.session_state['pred_reset']}",
                help=f"Average for {MONTHS[months[i].month - 1]}: {RAIN_MONTH_AVG[months[i].month]:,.0f} mm")
        submitted = st.form_submit_button("Predict generation", type="primary")
    if st.button("Reset rainfall to averages", key="pred_reset_btn"):
        st.session_state["pred_reset"] += 1
        st.session_state.pop("prediction", None)
        st.rerun()

    if submitted:
        errors = validate_rainfall(values, labels)
        if errors:
            st.session_state.pop("prediction", None)
            st.error("Please fix these inputs before predicting:\n\n" + "\n".join(f"- {e}" for e in errors))
        else:
            pred, raw, row, cap = predict_generation(load_model(), int(year), int(month), values)
            st.session_state["prediction"] = dict(year=int(year), month=int(month), values=values, pred=pred,
                                                  raw=raw, cap=cap, row=row)

    result = st.session_state.get("prediction")
    if result and (result["year"], result["month"]) == (int(year), int(month)):
        with st.container(border=True):
            show_prediction(result, months)
    footer()


def show_prediction(r, months):
    month, pred, cap = r["month"], r["pred"], r["cap"]
    usual = GEN_MONTH_AVG[month]
    name = f"{MONTH_NAMES[month - 1]} {r['year']}"

    if max(r["values"]) > RECORD_MAX_MM:
        st.warning(f"Some values are higher than any month since 1981 (record: {RECORD_MAX_MM:,.0f} mm). The model "
                   "has never seen that much rain, so it treats it like the wettest months it knows. The prediction "
                   "will not keep rising.")
    unusual = unusual_inputs(r["row"], TRAIN)
    if unusual:
        lines = "\n".join(f"- {name}: {v:,.0f} mm (training range for {MONTH_NAMES[month - 1]}: {lo:,.0f}–{hi:,.0f} mm)"
                          for name, v, lo, hi in unusual)
        st.warning(f"**Treat this prediction with caution.** This rainfall pattern is outside what the model saw for "
                   f"{MONTH_NAMES[month - 1]} while learning (1981–2017):\n\n{lines}\n\nThe model can only repeat "
                   "patterns it has seen, so outside this range more rain may not raise the prediction, and it can "
                   "even lower it.", icon="⚠️")

    st.subheader(f"Predicted generation for {name}")
    kpi_row([
        ("⚡", "Predicted generation", f"{pred:,.0f} GWh", f"{pred - usual:+,.0f} GWh vs usual"),
        ("📅", f"Usual for {MONTH_NAMES[month - 1]} (1981–2025 average)", f"{usual:,.0f} GWh"),
        ("🔋", "Share of the plant's maximum", f"{pred / cap:.0%}", f"maximum {cap:,.0f} GWh"),
    ])

    # Plain-language explanation built from the inputs (no hidden model details)
    recent3 = sum(r["values"][-3:])
    usual3 = sum(RAIN_MONTH_AVG[m.month] for m in months[-3:])
    ratio = recent3 / usual3
    if ratio >= 1.2:
        rain_text = f"about **{ratio - 1:.0%} more** than usual for these months ({usual3:,.0f} mm)"
    elif ratio <= 0.8:
        rain_text = f"about **{1 - ratio:.0%} less** than usual for these months ({usual3:,.0f} mm)"
    else:
        rain_text = f"close to the usual amount for these months ({usual3:,.0f} mm)"
    if pred >= 0.97 * cap:
        gen_text = ("This is **at or near full power**: in the simulation this happens when the lake is almost full, "
                    "so all four units run all month.")
    elif pred > usual * 1.1:
        gen_text = "That is **higher than usual** for this time of year: more rain means more water in the lake."
    elif pred < usual * 0.9:
        gen_text = "That is **lower than usual** for this time of year: less water is flowing into the lake."
    else:
        gen_text = "That is **close to usual** for this time of year."
    st.markdown(
        f"Rainfall over the last 3 months ({months[-3]:%b}–{months[-1]:%b}) adds up to **{recent3:,.0f} mm**, "
        f"{rain_text}. The model expects about **{pred:,.0f} GWh** for {name}. {gen_text}\n\n"
        "The model relies most on rainfall over the last 3 months, because that water is still filling the lake. "
        "Rain from 4–6 months ago matters less. More rain usually means more generation, but not in a straight "
        "line: the plant cannot go above its maximum, and the model has learned steps rather than a smooth slope.")
    if r["raw"] > cap:
        st.caption(f"The model's raw estimate ({r['raw']:,.0f} GWh) was above what the plant can physically "
                   f"produce, so it was limited to {cap:,.0f} GWh.")
    st.info(f"On the 2017–2025 test months, this model was typically off by about ±{results.loc[BEST, 'MAE']:.0f} GWh. "
            "Errors are larger in the wet season and in months after it (November–March). The prediction is for "
            "the **synthetic** generation series.", icon="ℹ️")

    fig = go.Figure(go.Bar(
        x=[f"Usual for {MONTHS[month - 1]}", "Predicted", "Plant maximum"], y=[usual, pred, cap],
        marker_color=[MUTED, MODEL_COLORS[BEST], ACTUAL_COLOR], text=[f"{v:,.0f}" for v in [usual, pred, cap]],
        textposition="outside", hovertemplate="%{x}: %{y:,.0f} GWh<extra></extra>"))
    fig.update_yaxes(title="GWh", range=[0, cap * 1.15])
    show(style(fig, 320).update_layout(hovermode="closest"))

    with st.expander("What the model received (the 15 inputs built from your rainfall)"):
        st.dataframe(r["row"].T.rename(columns=lambda c: f"{c:%b %Y}").round(2), width="stretch")


# ---------- Navigation ----------
PAGES = {"Overview": page_overview, "Rainfall Trends": page_rainfall, "Generation Trends": page_generation,
         "Actual vs Predicted": page_actual_vs_predicted, "Model Performance": page_performance,
         "Predict": page_predict}

with st.sidebar:
    sidebar_brand("💧", "Kenyir Hydropower", "Rainfall → generation · UTP FYP")
    side_label("Navigate")
    page = st.radio("Go to", list(PAGES), key="nav", label_visibility="collapsed")
    side_label("About the model")
    side_card(f"Model in use: <b>{BEST}</b>",
              "⚠️ Generation data is <b>synthetic</b> (simulation calibrated to ~1,600 GWh/yr).")

PAGES[page]()
