"""Page 03: Unit Economics & Break-Even Analysis."""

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
from src.unit_economics import compute_unit_economics

st.set_page_config(page_title="Unit Economics | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("Unit Economics & Fixed-Cost Ledger")

ue_official = compute_unit_economics()
ledger_sum = ue_official["ledger_summary"]
st.markdown(
    f'<span class="badge-official">Official Post-Launch Night Ledger: {int(ledger_sum["total_store_nights"]):,} store-nights | '
    f'Zero-order store-nights: {int(ledger_sum["zero_order_store_nights"])} | '
    f'Complete Store Cost: {format_inr(ledger_sum["complete_store_cost"])}</span>',
    unsafe_allow_html=True,
)

orders = load_orders_ue()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

col_wf, col_city = st.columns(2)

with col_wf:
    st.subheader("Official Night Revenue-to-Contribution Waterfall (Post-Launch)")
    wf = ue_official["waterfall_night"]
    fig_wf = go.Figure(
        go.Waterfall(
            x=[w["step"] for w in wf],
            y=[w["amount"] for w in wf],
            measure=["absolute", "relative", "relative", "relative", "relative", "total"],
            text=[format_inr(w["amount"]) for w in wf],
            textposition="outside",
            increasing={"marker": {"color": POS_GREEN}},
            decreasing={"marker": {"color": NEG_RED}},
            totals={"marker": {"color": NEG_RED}},
        )
    )
    fig_wf.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10), yaxis_title="INR (₹)")
    st.plotly_chart(fig_wf, use_container_width=True)

with col_city:
    st.subheader("Official City Night Margin / Order & Break-Even")
    city_df = pd.DataFrame(ue_official["city_night"])
    city_df["color"] = city_df["contribution_margin_per_order"].apply(lambda v: POS_GREEN if v >= 0 else NEG_RED)
    fig_c = go.Figure(
        go.Bar(
            x=city_df["city"],
            y=city_df["contribution_margin_per_order"],
            marker_color=city_df["color"],
            text=city_df["contribution_margin_per_order"].apply(lambda v: f"₹{v:,.2f}"),
            textposition="outside",
        )
    )
    fig_c.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10), yaxis_title="Contribution Margin / Order (₹)")
    st.plotly_chart(fig_c, use_container_width=True)

st.subheader("Hourly Variable Contribution per Order (Filtered Selection)")
hourly = (
    filtered.groupby(["order_hour", "is_night"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        var_contrib_per_order=("variable_contribution", "mean"),
        var_contrib_total=("variable_contribution", "sum"),
    )
    .sort_values("order_hour")
)
hourly["Band"] = hourly["is_night"].map({True: "Night (00-04)", False: "Day (04-24)"})
fig_h = px.bar(
    hourly,
    x="order_hour",
    y="var_contrib_per_order",
    color="Band",
    color_discrete_map={"Night (00-04)": TEAL, "Day (04-24)": NAVY},
    labels={"order_hour": "Hour of Day (IST)", "var_contrib_per_order": "Variable Contribution / Order (₹)"},
)
fig_h.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
st.plotly_chart(fig_h, use_container_width=True)

st.subheader("City Break-Even & Refund-Adjusted Sensitivity (Official Post-Launch Night)")
st.dataframe(
    city_df[
        [
            "profitability_rank", "city", "night_orders", "variable_contribution_per_order",
            "store_operating_cost", "total_contribution", "contribution_margin_per_order",
            "refund_adj_margin_per_order", "actual_orders_per_store_night", "breakeven_orders_per_store_night",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)
