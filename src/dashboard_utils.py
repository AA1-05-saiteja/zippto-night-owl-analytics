"""Shared data loading, caching, Midnight Intelligence theme, and persistent global filters."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.business_questions import run_business_questions
from src.customer_analysis import run_customer_analysis
from src.data_cleaning import run_cleaning_pipeline
from src.database import build_duckdb, get_db_path, query_df
from src.download_data import ensure_raw_data, get_processed_dir
from src.experiment_analysis import run_experiment_analysis
from src.forecasting import run_demand_forecast

# Midnight Intelligence Palette
MIDNIGHT_NAVY = "#0B1220"
DARK_SURFACE = "#131E30"
ELECTRIC_VIOLET = "#8B5CF6"
TEAL = "#14B8A6"
POS_GREEN = "#22C55E"
NEG_RED = "#EF4444"
WARNING_AMBER = "#F59E0B"
LIGHT_TEXT = "#F8FAFC"
MUTED_TEXT = "#94A3B8"

# Backward-compatible aliases
NAVY = MIDNIGHT_NAVY
NEUTRAL_BG = MIDNIGHT_NAVY


def format_inr(val: float, decimals: int = 2) -> str:
    """Format a number in Indian Rupee notation."""
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:,.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:,.2f} L"
    return f"{sign}₹{v:,.{decimals}f}"


def get_theme_mode() -> str:
    """Return 'dark' or 'light' from session state."""
    if "ui_theme" not in st.session_state:
        st.session_state["ui_theme"] = "dark"
    return st.session_state["ui_theme"]


def get_plotly_template() -> str:
    return "plotly_dark" if get_theme_mode() == "dark" else "plotly_white"


def inject_custom_css() -> None:
    """Inject Midnight Intelligence CSS supporting both dark and light themes."""
    mode = get_theme_mode()
    if mode == "dark":
        bg = MIDNIGHT_NAVY
        surface = DARK_SURFACE
        border = "#1E293B"
        txt = LIGHT_TEXT
        muted = MUTED_TEXT
    else:
        bg = "#F8FAFC"
        surface = "#FFFFFF"
        border = "#E2E8F0"
        txt = "#0F172A"
        muted = "#475569"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        .stApp {{
            background-color: {bg};
            color: {txt};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {surface};
            border-right: 1px solid {border};
        }}
        h1 {{
            font-size: 2rem !important;
            font-weight: 700 !important;
            color: {txt} !important;
            margin-bottom: 8px !important;
        }}
        h2, h3 {{
            font-size: 1.35rem !important;
            font-weight: 600 !important;
            color: {txt} !important;
            margin-top: 16px !important;
            margin-bottom: 8px !important;
        }}
        div[data-testid="stMetric"] {{
            background-color: {surface};
            border: 1px solid {border};
            border-left: 4px solid {TEAL};
            border-radius: 10px;
            padding: 16px;
            min-height: 112px;
        }}
        div[data-testid="stMetricValue"] {{
            font-size: 1.85rem !important;
            font-weight: 700 !important;
        }}
        .mi-breadcrumb {{
            font-size: 0.85rem;
            color: {muted};
            margin-bottom: 4px;
            letter-spacing: 0.02em;
        }}
        .mi-subtitle {{
            font-size: 0.95rem;
            color: {muted};
            margin-bottom: 16px;
        }}
        .mi-card {{
            background-color: {surface};
            border: 1px solid {border};
            border-radius: 10px;
            padding: 16px 20px;
            margin-bottom: 16px;
        }}
        .mi-chip {{
            display: inline-block;
            background-color: rgba(20, 184, 166, 0.14);
            color: {TEAL};
            border: 1px solid rgba(20, 184, 166, 0.35);
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-right: 8px;
            margin-bottom: 8px;
        }}
        .mi-chip-violet {{
            display: inline-block;
            background-color: rgba(139, 92, 246, 0.15);
            color: {ELECTRIC_VIOLET};
            border: 1px solid rgba(139, 92, 246, 0.35);
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-right: 8px;
            margin-bottom: 8px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def safe_page_config(title: str) -> None:
    """Call set_page_config safely whether invoked standalone or via st.navigation."""
    try:
        st.set_page_config(page_title=title, page_icon="🦉", layout="wide", initial_sidebar_state="expanded")
    except Exception:
        pass


def render_page_header(breadcrumb: str, title: str, description: str) -> None:
    """Render consistent breadcrumb, 32px title, and muted description."""
    st.markdown(f'<div class="mi-breadcrumb">{breadcrumb}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="mi-subtitle">{description}</div>', unsafe_allow_html=True)


def render_theme_toggle() -> None:
    """Render light/dark theme switcher in sidebar."""
    with st.sidebar:
        is_dark = st.toggle("Midnight Dark Theme", value=(get_theme_mode() == "dark"), key="theme_toggle_ui")
        new_mode = "dark" if is_dark else "light"
        if new_mode != st.session_state.get("ui_theme"):
            st.session_state["ui_theme"] = new_mode
            st.rerun()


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
def load_cleaning_summary() -> dict[str, Any]:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "cleaning_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_business_answers() -> pd.DataFrame:
    ensure_pipeline_ready()
    return pd.read_csv(get_processed_dir() / "business_answers.csv")


@st.cache_data(ttl=3600)
def load_experiment_summary() -> dict[str, Any]:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "experiment_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_customer_summary() -> dict[str, Any]:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "customer_analysis_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def load_forecast_summary() -> dict[str, Any]:
    ensure_pipeline_ready()
    with open(get_processed_dir() / "demand_forecast.json", "r", encoding="utf-8") as f:
        return json.load(f)


def _init_filter_state(orders: pd.DataFrame, default_post_launch: bool = True) -> None:
    """Initialize persistent non-widget session-state filters once."""
    cities = sorted(orders["city"].unique().tolist())
    hours = sorted(orders["order_hour"].unique().tolist())
    weeks = sorted(orders["week_num"].unique().tolist())
    exp_groups = sorted(orders["experiment_group"].unique().tolist())
    stores = sorted(orders["store_id"].unique().tolist())
    min_d = orders["order_date"].min()
    max_d = orders["order_date"].max()
    launch_d = pd.Timestamp("2026-09-28").date()

    defaults = {
        "persist_cities": cities,
        "persist_night_day": "All",
        "persist_hours": hours,
        "persist_weeks": [w for w in weeks if w >= 9] if default_post_launch else weeks,
        "persist_dates": (launch_d if default_post_launch else min_d, max_d),
        "persist_groups": exp_groups,
        "persist_stores": stores,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def render_global_filters(orders: pd.DataFrame, default_post_launch: bool = True) -> pd.DataFrame:
    """Render persistent global filter toolbar + quick presets and return filtered DataFrame."""
    render_theme_toggle()
    _init_filter_state(orders, default_post_launch=default_post_launch)

    all_cities = sorted(orders["city"].unique().tolist())
    all_hours = sorted(orders["order_hour"].unique().tolist())
    all_weeks = sorted(orders["week_num"].unique().tolist())
    all_groups = sorted(orders["experiment_group"].unique().tolist())
    all_stores = sorted(orders["store_id"].unique().tolist())
    min_d = orders["order_date"].min()
    max_d = orders["order_date"].max()
    launch_d = pd.Timestamp("2026-09-28").date()
    nd_options = ["All", "Night Only (00:00-04:00)", "Day Only (04:00-24:00)"]

    with st.expander("Global Filter Toolbar & Quick Presets", expanded=False):
        p1, p2, p3, p4, p5, p6, p7 = st.columns(7)
        if p1.button("Since Launch", use_container_width=True):
            st.session_state["persist_weeks"] = [w for w in all_weeks if w >= 9]
            st.session_state["persist_dates"] = (launch_d, max_d)
            st.session_state["persist_night_day"] = "All"
            st.session_state["persist_hours"] = all_hours
            st.rerun()
        if p2.button("Night Only", use_container_width=True):
            st.session_state["persist_night_day"] = "Night Only (00:00-04:00)"
            st.session_state["persist_hours"] = [0, 1, 2, 3]
            st.rerun()
        if p3.button("Day Only", use_container_width=True):
            st.session_state["persist_night_day"] = "Day Only (04:00-24:00)"
            st.session_state["persist_hours"] = [h for h in all_hours if h >= 4]
            st.rerun()
        if p4.button("All 16 Weeks", use_container_width=True):
            st.session_state["persist_weeks"] = all_weeks
            st.session_state["persist_dates"] = (min_d, max_d)
            st.rerun()
        if p5.button("Free Delivery", use_container_width=True):
            st.session_state["persist_groups"] = ["free_delivery"] if "free_delivery" in all_groups else all_groups
            st.rerun()
        if p6.button("Control Group", use_container_width=True):
            st.session_state["persist_groups"] = ["control"] if "control" in all_groups else all_groups
            st.rerun()
        if p7.button("Reset All", type="primary", use_container_width=True):
            st.session_state["persist_cities"] = all_cities
            st.session_state["persist_night_day"] = "All"
            st.session_state["persist_hours"] = all_hours
            st.session_state["persist_weeks"] = [w for w in all_weeks if w >= 9] if default_post_launch else all_weeks
            st.session_state["persist_dates"] = (launch_d if default_post_launch else min_d, max_d)
            st.session_state["persist_groups"] = all_groups
            st.session_state["persist_stores"] = all_stores
            st.rerun()

        c1, c2, c3, c4 = st.columns(4)
        sel_cities = c1.multiselect("City", all_cities, default=st.session_state["persist_cities"])
        nd_idx = nd_options.index(st.session_state["persist_night_day"]) if st.session_state["persist_night_day"] in nd_options else 0
        night_day_mode = c2.selectbox("Night / Day", nd_options, index=nd_idx)
        sel_groups = c3.multiselect("Experiment Group", all_groups, default=st.session_state["persist_groups"])
        date_range = c4.date_input("Date Range (IST)", value=st.session_state["persist_dates"], min_value=min_d, max_value=max_d)

        c5, c6, c7 = st.columns(3)
        sel_weeks = c5.multiselect("Week (1–16)", all_weeks, default=st.session_state["persist_weeks"])
        sel_hours = c6.multiselect("Hour (0–23 IST)", all_hours, default=st.session_state["persist_hours"])
        sel_stores = c7.multiselect("Store", all_stores, default=st.session_state["persist_stores"])

        # Persist user changes across page navigation
        st.session_state["persist_cities"] = sel_cities
        st.session_state["persist_night_day"] = night_day_mode
        st.session_state["persist_groups"] = sel_groups
        st.session_state["persist_dates"] = date_range
        st.session_state["persist_weeks"] = sel_weeks
        st.session_state["persist_hours"] = sel_hours
        st.session_state["persist_stores"] = sel_stores

    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        d_start, d_end = date_range
    else:
        d_start, d_end = min_d, max_d

    mask = (
        orders["city"].isin(sel_cities)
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

    filtered = orders.loc[mask].copy()

    # Active filter indicators
    st.markdown(
        f'<span class="mi-chip">Matching Orders: {len(filtered):,} / {len(orders):,}</span>'
        f'<span class="mi-chip-violet">Cities: {len(sel_cities)}/4 | Weeks: {len(sel_weeks)}/16 | Mode: {night_day_mode}</span>',
        unsafe_allow_html=True,
    )
    return filtered


def style_numeric_df(df: pd.DataFrame, currency_cols: list[str] | None = None, pct_cols: list[str] | None = None):
    """Return a Pandas Styler with right-aligned numbers and left-aligned text."""
    currency_cols = currency_cols or []
    pct_cols = pct_cols or []
    fmt: dict[str, str] = {}
    for col in df.columns:
        if col in currency_cols:
            fmt[col] = "₹{:,.2f}"
        elif col in pct_cols:
            fmt[col] = "{:.2f}%"
    return df.style.format(fmt, na_rep="—")
