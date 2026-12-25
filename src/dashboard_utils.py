"""Shared data loading, caching, theme styling, and global sidebar filters for Streamlit."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src.business_questions import run_business_questions
from src.customer_analysis import run_customer_analysis
from src.data_cleaning import run_cleaning_pipeline
from src.database import build_duckdb, get_db_path, query_df
from src.download_data import ensure_raw_data, get_processed_dir
from src.experiment_analysis import run_experiment_analysis
from src.forecasting import run_demand_forecast

NAVY = "#0F172A"
TEAL = "#0F766E"
TEAL_LIGHT = "#14B8A6"
POS_GREEN = "#16A34A"
NEG_RED = "#DC2626"
NEUTRAL_BG = "#F8FAFC"


def format_inr(val: float, decimals: int = 2) -> str:
    """Format a number in Indian Rupee notation."""
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:,.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:,.2f} L"
    return f"{sign}₹{v:,.{decimals}f}"


def inject_custom_css() -> None:
    st.markdown(
        f"""
        <style>
        .stApp {{ background-color: {NEUTRAL_BG}; color: {NAVY}; }}
        h1, h2, h3 {{ color: {NAVY}; font-weight: 700; }}
        div[data-testid="stMetric"] {{
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid {TEAL};
            border-radius: 8px;
            padding: 12px 16px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }}
        .kpi-banner {{
            background: linear-gradient(90deg, {NAVY} 0%, {TEAL} 100%);
            color: #FFFFFF;
            padding: 14px 20px;
            border-radius: 10px;
            margin-bottom: 16px;
        }}
        .badge-official {{
            background-color: #E0F2FE;
            color: #0369A1;
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 0.8rem;
            font-weight: 600;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource(show_spinner="Initializing Zippto Night Owl analytical database...")
def ensure_pipeline_ready() -> Path:
    """Ensure raw data, cleaned parquet files, DuckDB, and analytical summaries exist."""
    proc = get_processed_dir()
    db_path = get_db_path(proc)
    if not db_path.exists() or not (proc / "cleaned_orders.parquet").exists():
        ensure_raw_data()
        run_cleaning_pipeline()
        build_duckdb()
    if not (proc / "business_answers.csv").exists():
        run_business_questions()
    if not (proc / "experiment_summary.json").exists():
        run_experiment_analysis()
    if not (proc / "customer_analysis_summary.json").exists():
        run_customer_analysis()
    if not (proc / "demand_forecast.json").exists():
        run_demand_forecast()
    return db_path


@st.cache_data(ttl=3600)
def load_orders_ue() -> pd.DataFrame:
    ensure_pipeline_ready()
    df = query_df("SELECT * FROM order_unit_economics")
    df["order_date"] = pd.to_datetime(df["order_date"]).dt.date
    return df


@st.cache_data(ttl=3600)
def load_store_ledger() -> pd.DataFrame:
    ensure_pipeline_ready()
    df = query_df("SELECT * FROM store_night_ledger")
    df["night_date"] = pd.to_datetime(df["night_date"]).dt.date
    return df


@st.cache_data(ttl=3600)
def load_stores() -> pd.DataFrame:
    ensure_pipeline_ready()
    return query_df("SELECT * FROM stores")


@st.cache_data(ttl=3600)
def load_audit() -> pd.DataFrame:
    ensure_pipeline_ready()
    return pd.read_csv(get_processed_dir() / "data_quality_audit.csv")


@st.cache_data(ttl=3600)
def load_cleaning_summary() -> dict:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "cleaning_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_business_answers() -> pd.DataFrame:
    ensure_pipeline_ready()
    return pd.read_csv(get_processed_dir() / "business_answers.csv")


@st.cache_data(ttl=3600)
def load_experiment_summary() -> dict:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "experiment_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_customer_summary() -> dict:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "customer_analysis_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_forecast_summary() -> dict:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "demand_forecast.json", "r", encoding="utf-8") as f:
        return json.load(f)


def render_global_filters(orders: pd.DataFrame, default_post_launch: bool = True) -> pd.DataFrame:
    """Render global sidebar filters and return the filtered order DataFrame."""
    st.sidebar.header("Global Filters")
    st.sidebar.caption("Filters apply dynamically to exploratory charts & KPIs. Official full-period answers are labeled separately.")

    cities = sorted(orders["city"].unique().tolist())
    sel_cities = st.sidebar.multiselect("City", cities, default=cities)

    night_day_mode = st.sidebar.radio("Night / Day", ["All", "Night Only (00:00-04:00)", "Day Only (04:00-24:00)"], index=0)

    hour_bands = sorted(orders["time_band"].unique().tolist())
    sel_bands = st.sidebar.multiselect("Hour Band", hour_bands, default=hour_bands)

    hours = sorted(orders["order_hour"].unique().tolist())
    sel_hours = st.sidebar.multiselect("Individual Hour (IST)", hours, default=hours)

    weeks = sorted(orders["week_num"].unique().tolist())
    default_weeks = [w for w in weeks if w >= 9] if default_post_launch else weeks
    sel_weeks = st.sidebar.multiselect("Week (1-16)", weeks, default=default_weeks)

    min_d = orders["order_date"].min()
    max_d = orders["order_date"].max()
    default_start = pd.Timestamp("2026-09-28").date() if default_post_launch else min_d
    date_range = st.sidebar.date_input("Date Range (IST)", value=(default_start, max_d), min_value=min_d, max_value=max_d)

    exp_groups = sorted(orders["experiment_group"].unique().tolist())
    sel_groups = st.sidebar.multiselect("Experiment Group", exp_groups, default=exp_groups)

    stores = sorted(orders["store_id"].unique().tolist())
    sel_stores = st.sidebar.multiselect("Store", stores, default=stores)

    if isinstance(date_range, tuple) and len(date_range) == 2:
        d_start, d_end = date_range
    else:
        d_start, d_end = min_d, max_d

    mask = (
        orders["city"].isin(sel_cities)
        & orders["time_band"].isin(sel_bands)
        & orders["order_hour"].isin(sel_hours)
        & orders["week_num"].isin(sel_weeks)
        & (orders["order_date"] >= d_start)
        & (orders["order_date"] <= d_end)
        & orders["experiment_group"].isin(sel_groups)
        & orders["store_id"].isin(sel_stores)
    )
    if night_day_mode.startswith("Night"):
        mask &= orders["is_night"]
    elif night_day_mode.startswith("Day"):
        mask &= ~orders["is_night"]

    return orders.loc[mask].copy()
