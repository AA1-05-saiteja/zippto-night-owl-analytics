"""Page 04: City Intelligence — City Profitability Matrix & Store-Hour Drill-Down."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard_utils import (
    ELECTRIC_VIOLET,
    NEG_RED,
    POS_GREEN,
    TEAL,
    WARNING_AMBER,
    format_inr,
    get_plotly_template,
    inject_custom_css,
    load_orders_ue,
    render_global_filters,
    render_page_header,
    safe_page_config,
)
from src.unit_economics import compute_unit_economics

safe_page_config("City Intelligence | Zippto Night Owl")
inject_custom_css()

render_page_header(
    "Business Intelligence / City Intelligence",
    "City Profitability Matrix & Drill-Down",
    "Four-quadrant City Profitability Matrix, city-level unit economics ranking, and interactive City → Store → Hour drill-down.",
)

orders = load_orders_ue()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

ue = compute_unit_economics()
city_official = pd.DataFrame(ue["city_night"])

# --- UNIQUE FEATURE: CITY PROFITABILITY MATRIX ---
st.divider()
st.subheader("🎯 City Profitability Matrix (Post-Launch Night Official)")

median_vol = float(city_official["night_orders"].median())

def _quadrant(row) -> str:
    hi_vol = row["night_orders"] >= median_vol
    pos_m = row["contribution_margin_per_order"] >= 0
    if hi_vol and pos_m:
        return "High Demand, Positive Margin"
    if hi_vol and not pos_m:
        return "High Demand, Negative Margin"
    if not hi_vol and pos_m:
        return "Low Demand, Positive Margin"
    return "Low Demand, Negative Margin"

city_official["Quadrant"] = city_official.apply(_quadrant, axis=1)

fig_quad = px.scatter(
    city_official,
    x="night_orders",
    y="contribution_margin_per_order",
    size="gross_gmv",
    color="city",
    text="city",
    hover_data={
        "night_orders": ":,",
        "contribution_margin_per_order": ":.2f",
        "gross_gmv": ":,.0f",
        "total_contribution": ":,.2f",
        "Quadrant": True,
    },
    size_max=55,
    template=get_plotly_template(),
    color_discrete_sequence=[TEAL, ELECTRIC_VIOLET, WARNING_AMBER, NEG_RED],
    labels={
        "night_orders": "Night Order Volume (Post-Launch)",
        "contribution_margin_per_order": "Contribution Margin / Night Order (₹)",
    },
)
fig_quad.update_traces(textposition="top center")
fig_quad.add_hline(y=0, line_dash="dash", line_color=POS_GREEN, annotation_text="Breakeven (₹0/order)")
fig_quad.add_vline(x=median_vol, line_dash="dot", line_color="#94A3B8", annotation_text="Median Demand")
fig_quad.update_layout(height=420, margin=dict(l=16, r=16, t=24, b=16))
st.plotly_chart(fig_quad, use_container_width=True)

st.markdown(
    """
    **City-Level Strategic Recommendations:**
    - **Bengaluru (High Demand, Near-Breakeven — ₹-1.77/order):** Keep Night Owl active; restore ₹25 delivery fee or reduce store fixed cost by 4% to turn profitable.
    - **Mumbai (High Demand, Negative Margin — ₹-9.41/order):** Keep active conditionally; raise basket/fee yield or trim fixed cost by 20%.
    - **Gurugram (Low Demand, Negative Margin — ₹-50.65/order) & Hyderabad (Low Demand, Negative Margin — ₹-52.14/order):** Together drive **83.8% of night losses**; pause or exit night shifts.
    """
)

st.dataframe(
    city_official[
        ["profitability_rank", "city", "Quadrant", "night_orders", "net_gmv", "total_contribution", "contribution_margin_per_order", "on_time_pct", "refund_rate_pct"]
    ],
    use_container_width=True,
    hide_index=True,
)

# --- CITY -> STORE -> HOUR DRILL-DOWN ---
st.divider()
st.subheader("🔍 Interactive Drill-Down: City → Store → Hour (Filtered)")
cities = sorted(filtered["city"].unique().tolist())
sel_city = st.selectbox("Select City to Drill Down", cities, key="drill_city_sel")
city_df = filtered.loc[filtered["city"] == sel_city]

col1, col2 = st.columns(2)
with col1:
    store_agg = (
        city_df.groupby("store_id", as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_gmv=("net_gmv", "sum"),
            var_contrib=("variable_contribution", "sum"),
            on_time_pct=("is_on_time", lambda s: float(s.mean() * 100.0)),
        )
        .sort_values("orders", ascending=False)
    )
    fig_s = px.bar(
        store_agg,
        x="store_id",
        y="orders",
        color="var_contrib",
        color_continuous_scale="Teal",
        template=get_plotly_template(),
        title=f"{sel_city}: Orders & Variable Contribution by Store",
    )
    fig_s.update_layout(height=360, margin=dict(l=16, r=16, t=36, b=16))
    st.plotly_chart(fig_s, use_container_width=True)

with col2:
    stores = sorted(city_df["store_id"].unique().tolist())
    sel_store = st.selectbox("Select Store for Hourly Breakdown", stores, key="drill_store_sel")
    st_df = city_df.loc[city_df["store_id"] == sel_store]
    hr_agg = (
        st_df.groupby("order_hour", as_index=False)
        .agg(orders=("order_id", "count"), var_contrib_per_order=("variable_contribution", "mean"))
        .sort_values("order_hour")
    )
    fig_h = px.line(
        hr_agg,
        x="order_hour",
        y="orders",
        markers=True,
        template=get_plotly_template(),
        title=f"{sel_store}: Hourly Demand Profile (IST)",
        color_discrete_sequence=[ELECTRIC_VIOLET],
    )
    fig_h.update_layout(height=360, margin=dict(l=16, r=16, t=36, b=16))
    st.plotly_chart(fig_h, use_container_width=True)
