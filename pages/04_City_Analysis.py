"""Page 04: City & Store Drill-Down Analysis."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard_utils import (
    NAVY,
    NEG_RED,
    POS_GREEN,
    TEAL,
    format_inr,
    inject_custom_css,
    load_orders_ue,
    render_global_filters,
)
from src.unit_economics import compute_unit_economics

st.set_page_config(page_title="City Analysis | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("City, Store & Hour Drill-Down")
orders = load_orders_ue()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

ue = compute_unit_economics()
st.subheader("Official Post-Launch City Night Profitability Ranking")
city_official = pd.DataFrame(ue["city_night"])
st.dataframe(
    city_official[
        ["profitability_rank", "city", "night_orders", "net_gmv", "total_contribution", "contribution_margin_per_order", "on_time_pct", "refund_rate_pct"]
    ],
    use_container_width=True,
    hide_index=True,
)

st.divider()
st.subheader("Interactive Drill-Down: City → Store → Hour (Filtered)")
cities = sorted(filtered["city"].unique().tolist())
sel_city = st.selectbox("Select City to Drill Down", cities)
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
        title=f"{sel_city}: Orders & Variable Contribution by Store",
    )
    st.plotly_chart(fig_s, use_container_width=True)

with col2:
    stores = sorted(city_df["store_id"].unique().tolist())
    sel_store = st.selectbox("Select Store for Hourly Breakdown", stores)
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
        title=f"{sel_store}: Hourly Demand Profile",
        color_discrete_sequence=[TEAL],
    )
    st.plotly_chart(fig_h, use_container_width=True)
