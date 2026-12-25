"""Page 01: Executive Overview."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard_utils import (
    NAVY,
    NEG_RED,
    POS_GREEN,
    TEAL,
    format_inr,
    inject_custom_css,
    load_orders_ue,
    load_store_ledger,
    render_global_filters,
)

st.set_page_config(page_title="Executive Overview | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("Executive Overview")
st.markdown('<span class="badge-official">Filter-Responsive View (Default: Post-Launch Weeks 9–16)</span>', unsafe_allow_html=True)

orders = load_orders_ue()
ledger = load_store_ledger()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters. Please widen your filter criteria.")
    st.stop()

# Compute filtered store-night cost for matching post-launch night orders
night_filtered = filtered.loc[filtered["is_post_launch"] & filtered["is_night"]]
if not night_filtered.empty:
    sel_dates = set(night_filtered["order_date"].unique())
    sel_stores = set(night_filtered["store_id"].unique())
    matched_ledger = ledger.loc[ledger["night_date"].isin(sel_dates) & ledger["store_id"].isin(sel_stores)]
    store_cost = float(matched_ledger["store_night_cost"].sum())
else:
    store_cost = 0.0

n_orders = len(filtered)
gross_gmv = float(filtered["gmv"].sum())
net_gmv = float(filtered["net_gmv"].sum())
aov = gross_gmv / n_orders
var_contrib = float(filtered["variable_contribution"].sum())
total_contrib = var_contrib - store_cost
margin_per_order = total_contrib / n_orders
on_time_pct = float(filtered["is_on_time"].mean() * 100.0)

cust_counts = filtered.groupby("customer_id").size()
repeat_rate = float((cust_counts >= 2).mean() * 100.0) if len(cust_counts) > 0 else 0.0

c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
c1.metric("Delivered Orders", f"{n_orders:,}")
c2.metric("Gross GMV", format_inr(gross_gmv))
c3.metric("Net GMV", format_inr(net_gmv))
c4.metric("AOV", f"₹{aov:,.2f}")
c5.metric("Margin / Order", f"₹{margin_per_order:,.2f}")
c6.metric("Customer Repeat %", f"{repeat_rate:.2f}%")
c7.metric("On-Time %", f"{on_time_pct:.2f}%")

st.divider()

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Weekly Order & Net GMV Trend")
    weekly = (
        filtered.groupby(["week_num", "time_band"], as_index=False)
        .agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
        .sort_values("week_num")
    )
    fig_wk = px.bar(
        weekly,
        x="week_num",
        y="orders",
        color="time_band",
        barmode="stack",
        color_discrete_map={"Night (00:00-04:00)": TEAL, "Day (04:00-24:00)": NAVY},
        labels={"week_num": "Week Number", "orders": "Delivered Orders", "time_band": "Time Band"},
    )
    fig_wk.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig_wk, use_container_width=True)

with col_right:
    st.subheader("Night vs Day Unit Economics Comparison")
    nd = (
        filtered.groupby("time_band", as_index=False)
        .agg(
            orders=("order_id", "count"),
            aov=("gmv", "mean"),
            var_contrib=("variable_contribution", "sum"),
            on_time_pct=("is_on_time", lambda s: float(s.mean() * 100.0)),
        )
    )
    nd["store_cost"] = nd["time_band"].apply(lambda b: store_cost if b.startswith("Night") else 0.0)
    nd["total_contrib"] = nd["var_contrib"] - nd["store_cost"]
    nd["margin_per_order"] = (nd["total_contrib"] / nd["orders"]).round(2)
    nd["color"] = nd["margin_per_order"].apply(lambda x: POS_GREEN if x >= 0 else NEG_RED)

    fig_nd = go.Figure(
        go.Bar(
            x=nd["time_band"],
            y=nd["margin_per_order"],
            marker_color=nd["color"],
            text=nd["margin_per_order"].apply(lambda x: f"₹{x:,.2f}"),
            textposition="outside",
        )
    )
    fig_nd.update_layout(
        yaxis_title="Contribution Margin / Order (₹)",
        height=380,
        margin=dict(l=10, r=10, t=20, b=10),
    )
    st.plotly_chart(fig_nd, use_container_width=True)
