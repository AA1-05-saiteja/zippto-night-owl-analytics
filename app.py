"""Zippto Night Owl — Midnight Intelligence Multi-Page Entrypoint."""

from __future__ import annotations

import streamlit as st

from src.dashboard_utils import ensure_pipeline_ready, inject_custom_css

st.set_page_config(
    page_title="Zippto Night Owl — Midnight Intelligence",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_pipeline_ready()
inject_custom_css()

# Grouped professional navigation via st.navigation
pg = st.navigation(
    {
        "Overview": [
            st.Page("pages/01_Executive_Overview.py", title="Executive Dashboard", icon=":material/dashboard:", default=True),
            st.Page("pages/02_Data_Quality.py", title="Data Quality", icon=":material/fact_check:"),
        ],
        "Business Intelligence": [
            st.Page("pages/03_Unit_Economics.py", title="Unit Economics", icon=":material/account_balance:"),
            st.Page("pages/04_City_Analysis.py", title="City Intelligence", icon=":material/location_city:"),
            st.Page("pages/06_Customer_Insights.py", title="Customer Insights", icon=":material/groups:"),
        ],
        "Growth Intelligence": [
            st.Page("pages/05_Experiment_Analysis.py", title="Experiment Analysis", icon=":material/science:"),
            st.Page("pages/08_Demand_Forecast.py", title="Demand Forecast", icon=":material/trending_up:"),
        ],
        "Decision Intelligence": [
            st.Page("pages/07_Business_Questions.py", title="12 Business Questions", icon=":material/quiz:"),
            st.Page("pages/09_AI_Data_Analyst.py", title="AI Data Analyst", icon=":material/smart_toy:"),
            st.Page("pages/10_CFO_Decision.py", title="CFO Decision Centre", icon=":material/gavel:"),
        ],
    }
)

with st.sidebar:
    st.markdown("### Resources")
    st.page_link("pages/10_CFO_Decision.py", label="Download PDF Reports", icon=":material/picture_as_pdf:")
    st.link_button(
        "GitHub Repository",
        "https://github.com/AA1-05-saiteja/zippto-night-owl-analytics",
        use_container_width=True,
    )
    st.page_link("pages/02_Data_Quality.py", label="Methodology & Audit", icon=":material/menu_book:")

pg.run()
