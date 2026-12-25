"""Page 01: Executive Dashboard — Zippto Night Owl Midnight Intelligence."""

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
    load_store_ledger,
    render_global_filters,
    render_page_header,
    safe_page_config,
)

safe_page_config("Executive Dashboard | Zippto Night Owl")
inject_custom_css()

render_page_header(
    "Overview / Executive Dashboard",
    "Executive Dashboard",
    "Real-time financial, operational, and customer KPIs across Zippto's 16-week dataset and Night Owl launch.",
)

orders = load_orders_ue()
ledger = load_store_ledger()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters. Click 'Reset All' in the filter toolbar or widen your criteria.")
    st.stop()

# Compute filtered store-night cost safely (no zero-order loss)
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
refunds = float(filtered["refund_amount"].sum())
net_gmv = float(filtered["net_gmv"].sum())
aov = gross_gmv / n_orders
var_contrib = float(filtered["variable_contribution"].sum())
total_contrib = var_contrib - store_cost
margin_per_order = total_contrib / n_orders
on_time_pct = float(filtered["is_on_time"].mean() * 100.0)
refund_rate_pct = (refunds / gross_gmv * 100.0) if gross_gmv > 0 else 0.0

if not night_filtered.empty:
    ncust = night_filtered.groupby("customer_id").size()
    night_repeat_pct = float((ncust >= 2).mean() * 100.0)
else:
    night_repeat_pct = 0.0

# 8 Executive KPI Cards (2 balanced rows of 4)
r1c1, r1c2, r1c3, r1c4 = st.columns(4)
r1c1.metric(
    "📦 Delivered Orders",
    f"{n_orders:,}",
    delta=f"{len(night_filtered):,} night orders",
    help="Cleaned, non-test, deduplicated DELIVERED orders matching current filters.",
)
r1c2.metric(
    "💰 Gross GMV",
    format_inr(gross_gmv),
    delta=f"Refunds: {format_inr(-refunds)}",
    delta_color="off",
    help="Sum of original delivered-order GMV before subtracting refunds.",
)
r1c3.metric(
    "💎 Net GMV",
    format_inr(net_gmv),
    delta=f"Net/Gross: {(net_gmv / gross_gmv * 100.0):.1f}%" if gross_gmv else "0%",
    help="Gross GMV minus positive refund amounts.",
)
r1c4.metric(
    "🛒 Average Order Value",
    f"₹{aov:,.2f}",
    delta="AOV = Gross GMV / Orders",
    delta_color="off",
    help="Gross GMV divided by delivered order count.",
)

r2c1, r2c2, r2c3, r2c4 = st.columns(4)
r2c1.metric(
    "📊 Contribution Margin / Order",
    f"₹{margin_per_order:,.2f}",
    delta=f"Total: {format_inr(total_contrib)}",
    delta_color="normal" if margin_per_order >= 0 else "inverse",
    help="Total Contribution (Net Revenue - Rider - Packaging - Night Store Cost) / Delivered Orders.",
)
r2c2.metric(
    "🔁 Night Repeat Rate",
    f"{night_repeat_pct:.2f}%",
    delta="Customers with >= 2 night orders",
    delta_color="off",
    help="Share of post-launch night customers in the selection who placed 2+ night orders.",
)
r2c3.metric(
    "⏱️ On-Time Delivery %",
    f"{on_time_pct:.2f}%",
    delta="Delivered <= Promised mins",
    delta_color="off",
    help="Percentage of delivered orders arriving within promised_minutes.",
)
r2c4.metric(
    "↩️ Refund Rate",
    f"{refund_rate_pct:.2f}%",
    delta=f"{format_inr(refunds)} refunded",
    delta_color="inverse" if refund_rate_pct > 2.5 else "off",
    help="Total refunded GMV divided by Gross GMV × 100.",
)

st.divider()

# Interactive Metric Switcher + Weekly Trend + Night vs Day Comparison
metric_choice = st.radio(
    "Switch Trend Metric",
    ["Delivered Orders", "Net GMV (₹)", "AOV (₹)", "Variable Contribution / Order (₹)"],
    horizontal=True,
)

weekly = (
    filtered.groupby(["week_num", "time_band"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        net_gmv=("net_gmv", "sum"),
        aov=("gmv", "mean"),
        var_cm=("variable_contribution", "mean"),
    )
    .sort_values("week_num")
)
metric_col_map = {
    "Delivered Orders": "orders",
    "Net GMV (₹)": "net_gmv",
    "AOV (₹)": "aov",
    "Variable Contribution / Order (₹)": "var_cm",
}
y_col = metric_col_map[metric_choice]

col_left, col_right = st.columns([1.2, 1.0])

with col_left:
    st.subheader(f"Weekly Trend: {metric_choice}")
    fig_wk = px.bar(
        weekly,
        x="week_num",
        y=y_col,
        color="time_band",
        barmode="group" if y_col in ("aov", "var_cm") else "stack",
        template=get_plotly_template(),
        color_discrete_map={"Night (00:00-04:00)": ELECTRIC_VIOLET, "Day (04:00-24:00)": TEAL},
        labels={"week_num": "Week (1–16)", y_col: metric_choice, "time_band": "Time Band"},
    )
    fig_wk.update_layout(height=380, margin=dict(l=16, r=16, t=24, b=16), legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig_wk, use_container_width=True)

with col_right:
    st.subheader("Night vs Day Unit Margin Comparison")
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
        template=get_plotly_template(),
        yaxis_title="Contribution Margin / Order (₹)",
        height=380,
        margin=dict(l=16, r=16, t=24, b=16),
    )
    st.plotly_chart(fig_nd, use_container_width=True)

# Dynamic Business Insight Panel (never hardcoded)
st.subheader("Dynamic Business Insight Panel")
nd_lines = []
for _, r in nd.iterrows():
    nd_lines.append(
        f"**{r['time_band']}**: {int(r['orders']):,} orders | AOV ₹{r['aov']:,.2f} | "
        f"On-Time {r['on_time_pct']:.2f}% | Contribution Margin **₹{r['margin_per_order']:,.2f}/order** "
        f"(Total: {format_inr(r['total_contrib'])})"
    )
st.info("\n\n".join(nd_lines))

with st.expander("View & Download Filtered Weekly Summary Table"):
    st.dataframe(weekly.round(2), use_container_width=True, hide_index=True)
    st.download_button(
        "Download Weekly Summary (CSV)",
        data=weekly.to_csv(index=False).encode("utf-8"),
        file_name="zippto_weekly_summary.csv",
        mime="text/csv",
    )
