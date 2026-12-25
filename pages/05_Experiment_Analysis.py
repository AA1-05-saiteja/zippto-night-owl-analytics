"""Page 05: Randomized Free-Delivery Experiment Analysis."""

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
    inject_custom_css,
    load_experiment_summary,
)

st.set_page_config(page_title="Experiment Analysis | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("Free-Delivery Experiment Analysis (Intent-to-Treat)")
st.markdown('<span class="badge-official">Official ITT Universe: 42,000 Assigned Users (8 Post-Launch Weeks)</span>', unsafe_allow_html=True)

exp = load_experiment_summary()
rand = exp["randomization"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Free Delivery Users", f"{rand['free_delivery_users']:,}")
c2.metric("Control Users", f"{rand['control_users']:,}")
c3.metric("SRM p-value (50:50)", f"{rand['srm_p_value']:.4f}", delta="PASSED" if rand["srm_passed"] else "SRM ALERT")
c4.metric("Pre-Launch Orders SMD", f"{rand['pre_launch_orders_smd']:.4f}", delta=f"p={rand['pre_launch_orders_p_value']:.3f}")

st.divider()
st.subheader("Statistical Hypothesis Tests & 95% Confidence Intervals")
tests_df = pd.DataFrame(exp["statistical_tests"])
st.dataframe(tests_df, use_container_width=True, hide_index=True)

st.subheader("Group Comparison (All 42,000 Assigned Users)")
grp_df = pd.DataFrame(exp["group_metrics"])
st.dataframe(grp_df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Weekly Novelty Effect (Post-Launch Weeks 1–8)")
wk_df = pd.DataFrame(exp["weekly_novelty"])

col1, col2 = st.columns(2)
with col1:
    fig_lift = px.line(
        wk_df,
        x="post_launch_week",
        y="lift_orders_pct",
        markers=True,
        title="Weekly Treatment Lift in Night Orders / Assigned User (%)",
        labels={"post_launch_week": "Post-Launch Week", "lift_orders_pct": "Relative Lift (%)"},
        color_discrete_sequence=[NEG_RED],
    )
    fig_lift.add_hline(y=0, line_dash="dash", line_color=NAVY)
    st.plotly_chart(fig_lift, use_container_width=True)

with col2:
    fig_vc = go.Figure()
    fig_vc.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["free_delivery_var_contrib_per_user"], mode="lines+markers", name="Free Delivery", line=dict(color=NEG_RED)))
    fig_vc.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["control_var_contrib_per_user"], mode="lines+markers", name="Control", line=dict(color=POS_GREEN)))
    fig_vc.update_layout(title="Weekly Variable Contribution / Assigned User (₹)", xaxis_title="Post-Launch Week", yaxis_title="INR (₹)")
    st.plotly_chart(fig_vc, use_container_width=True)

evl = exp["early_vs_late"]
st.info(
    f"**Novelty Decay Finding:** Average order lift fell from **+{evl['early_weeks_1_4_avg_lift_pct']:.2f}%** in Weeks 1–4 "
    f"to **+{evl['late_weeks_5_8_avg_lift_pct']:.2f}%** in Weeks 5–8 (reaching **-0.12%** in Week 8), while variable contribution "
    f"per assigned user was **30.96% lower** in Free Delivery (₹27.82 vs ₹40.30, p < 0.001)."
)
