"""Page 06: Customer Intelligence — Cohort Heatmap, Repeat Funnel & Daytime Spillover."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard_utils import (
    ELECTRIC_VIOLET,
    TEAL,
    get_plotly_template,
    inject_custom_css,
    load_customer_summary,
    load_orders_ue,
    render_global_filters,
    render_page_header,
    safe_page_config,
)

safe_page_config("Customer Intelligence | Zippto Night Owl")
inject_custom_css()

render_page_header(
    "Business Intelligence / Customer Insights",
    "Customer Intelligence & Retention",
    "Aggregated repeat-purchase funnel, pre-activity cohort heatmap, order-frequency distribution, and Day vs Night behaviour.",
)

cust = load_customer_summary()
orders = load_orders_ue()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

col1, col2 = st.columns(2)

with col1:
    st.subheader("Night Repeat-Purchase Funnel (Filtered)")
    night_f = filtered.loc[filtered["is_night"]]
    if night_f.empty:
        st.info("No night orders in current filter selection.")
    else:
        c_ord = night_f.groupby("customer_id").size()
        funnel_df = pd.DataFrame(
            {
                "Stage": ["1+ Night Orders", "2+ Night Orders (Repeat)", "3+ Night Orders (Habitual)", "5+ Night Orders (Power)"],
                "Customers": [
                    int((c_ord >= 1).sum()),
                    int((c_ord >= 2).sum()),
                    int((c_ord >= 3).sum()),
                    int((c_ord >= 5).sum()),
                ],
            }
        )
        fig_f = go.Figure(
            go.Funnel(
                y=funnel_df["Stage"],
                x=funnel_df["Customers"],
                marker={"color": [TEAL, ELECTRIC_VIOLET, "#6366F1", "#3B82F6"]},
            )
        )
        fig_f.update_layout(template=get_plotly_template(), height=370, margin=dict(l=16, r=16, t=24, b=16))
        st.plotly_chart(fig_f, use_container_width=True)

with col2:
    st.subheader("Pre-Activity Cohort Heatmap (Official)")
    tier_df = pd.DataFrame(cust["pre_activity_tier_summary"])
    piv = tier_df.pivot(index="pre_activity_tier", columns="segment", values="post_day_orders")
    fig_hm = px.imshow(
        piv,
        text_auto=".2f",
        color_continuous_scale="Teal",
        template=get_plotly_template(),
        labels=dict(x="Segment", y="Pre-Launch Activity Tier", color="Post Day Orders"),
    )
    fig_hm.update_layout(height=370, margin=dict(l=16, r=16, t=24, b=16))
    st.plotly_chart(fig_hm, use_container_width=True)

col3, col4 = st.columns(2)
with col3:
    st.subheader("Night Repeat Rate by City (Official)")
    rep_df = pd.DataFrame(cust["repeat_by_city"])
    fig_r = px.bar(
        rep_df,
        x="city",
        y="repeat_rate_pct",
        text=rep_df["repeat_rate_pct"].apply(lambda x: f"{x:.2f}%"),
        template=get_plotly_template(),
        color_discrete_sequence=[TEAL],
        labels={"city": "City", "repeat_rate_pct": "Repeat Rate (%)"},
    )
    fig_r.update_traces(textposition="outside")
    fig_r.update_layout(yaxis_range=[0, 100], height=350)
    st.plotly_chart(fig_r, use_container_width=True)

with col4:
    st.subheader("Weekly Customer Retention (Filtered)")
    wk_cust = (
        filtered.groupby(["week_num", "time_band"], as_index=False)
        .agg(active_customers=("customer_id", "nunique"))
        .sort_values("week_num")
    )
    fig_wc = px.line(
        wk_cust,
        x="week_num",
        y="active_customers",
        color="time_band",
        markers=True,
        template=get_plotly_template(),
        color_discrete_map={"Night (00:00-04:00)": ELECTRIC_VIOLET, "Day (04:00-24:00)": TEAL},
    )
    fig_wc.update_layout(height=350, legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig_wc, use_container_width=True)

st.warning(f"**Selection Bias & Causality Note:** {cust['selection_bias_note']}")
seg_df = pd.DataFrame(cust["segment_summary"])
st.dataframe(seg_df, use_container_width=True, hide_index=True)

st.download_button(
    "Download Aggregated Customer Segment Summary (CSV)",
    data=seg_df.to_csv(index=False).encode("utf-8"),
    file_name="customer_segment_summary.csv",
    mime="text/csv",
)
