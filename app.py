"""Zippto Night Owl Analytics — Streamlit Multi-Page Entrypoint."""

from __future__ import annotations

import streamlit as st

from src.dashboard_utils import ensure_pipeline_ready, inject_custom_css, load_business_answers, load_cleaning_summary

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()
ensure_pipeline_ready()

st.markdown(
    """
    <div class="kpi-banner">
        <h1 style="color:#FFFFFF; margin:0;">Zippto Night Owl — Late-Night Delivery Analytics</h1>
        <p style="color:#E2E8F0; margin:4px 0 0 0;">
            India AI Open Round 2 (Data Analyst — Build) | Participant: Kota Sai Teja | 16-Week Analysis (3 Aug – 22 Nov 2026 IST)
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

summary = load_cleaning_summary()
answers = load_business_answers()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Delivered Orders (16 wks)", f"{summary['delivered_orders']:,}")
col2.metric("Post-Launch Night Margin/Order", "₹-21.52", delta="-₹6.32L total night loss", delta_color="inverse")
col3.metric("Post-Launch Day Margin/Order", "₹+97.17", delta="+₹1.40 Cr total day profit")
col4.metric("Free Delivery Order Lift", "+14.85%", delta="-30.96% var. contrib/user", delta_color="inverse")

st.markdown("### Navigation Guide")
st.markdown(
    """
    Use the **sidebar pages** to explore the complete analytical workflow:
    1. **Executive Overview** — High-level KPIs, weekly trends, and Night vs Day comparison.
    2. **Data Quality** — Raw-to-clean reconciliation, UTC→IST normalization, city mapping, duplicates, and refunds.
    3. **Unit Economics** — Revenue-to-contribution waterfall, store-night fixed-cost ledger, hourly margins, and break-even analysis.
    4. **City Analysis** — City profitability ranking and City → Store → Hour drill-down.
    5. **Experiment Analysis** — Randomization/SRM checks, ITT statistical tests, CIs, and weekly novelty decay.
    6. **Customer Insights** — Repeat behaviour, daytime spillover (with selection-bias controls), and city repeat rates.
    7. **Business Questions** — All 12 official answers with executed DuckDB SQL and CSV export.
    8. **Demand Forecast** — 4-week daily night demand forecast with time-based validation and 95% intervals.
    9. **AI Data Analyst** — Safe read-only natural-language-to-SQL interface.
    10. **CFO Decision** — Final executive recommendation, options evaluation, risks, and PDF downloads.
    """
)
