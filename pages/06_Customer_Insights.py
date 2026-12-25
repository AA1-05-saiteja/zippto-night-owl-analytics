"""Page 06: Customer Insights & Daytime Spillover."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard_utils import NAVY, TEAL, inject_custom_css, load_customer_summary

st.set_page_config(page_title="Customer Insights | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("Customer Insights & Daytime Behaviour")
cust = load_customer_summary()

st.subheader("Night Users vs Non-Night Users (Observational)")
seg_df = pd.DataFrame(cust["segment_summary"])
st.dataframe(seg_df, use_container_width=True, hide_index=True)

st.warning(f"**Selection Bias & Causality Note:** {cust['selection_bias_note']}")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Pre-Activity Stratified Daytime Orders")
    tier_df = pd.DataFrame(cust["pre_activity_tier_summary"])
    fig_t = px.bar(
        tier_df,
        x="pre_activity_tier",
        y="post_day_orders",
        color="segment",
        barmode="group",
        color_discrete_sequence=[TEAL, NAVY],
        labels={"pre_activity_tier": "Pre-Launch Activity Tier", "post_day_orders": "Post-Launch Day Orders / User"},
    )
    st.plotly_chart(fig_t, use_container_width=True)

with col2:
    st.subheader("Night Repeat Rate by City")
    rep_df = pd.DataFrame(cust["repeat_by_city"])
    fig_r = px.bar(
        rep_df,
        x="city",
        y="repeat_rate_pct",
        text=rep_df["repeat_rate_pct"].apply(lambda x: f"{x:.2f}%"),
        color_discrete_sequence=[TEAL],
        labels={"city": "City", "repeat_rate_pct": "Repeat Rate (%)"},
    )
    fig_r.update_traces(textposition="outside")
    fig_r.update_layout(yaxis_range=[0, 100])
    st.plotly_chart(fig_r, use_container_width=True)

st.subheader("Randomized Experiment Daytime Comparison")
st.dataframe(pd.DataFrame(cust["experiment_daytime"]), use_container_width=True, hide_index=True)
