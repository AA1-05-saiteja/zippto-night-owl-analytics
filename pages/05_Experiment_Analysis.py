"""Page 05: Experiment Intelligence — ITT Analysis, Confidence Intervals & Novelty Decay."""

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
    get_plotly_template,
    inject_custom_css,
    load_experiment_summary,
    render_page_header,
    render_theme_toggle,
    safe_page_config,
)

safe_page_config("Experiment Intelligence | Zippto Night Owl")
inject_custom_css()
render_theme_toggle()

render_page_header(
    "Growth Intelligence / Experiment Analysis",
    "Experiment Intelligence (Free-Delivery RCT)",
    "Intent-to-Treat analysis across all 42,000 randomized users, customer-level bootstrap CIs, conversion funnel, and 8-week novelty decay.",
)

exp = load_experiment_summary()
rand = exp["randomization"]
grp_df = pd.DataFrame(exp["group_metrics"])
fd_row = grp_df.loc[grp_df["experiment_group"] == "free_delivery"].iloc[0]
ct_row = grp_df.loc[grp_df["experiment_group"] == "control"].iloc[0]

# Comparison Cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Free Delivery Users", f"{rand['free_delivery_users']:,}", delta=f"Orders/User: {fd_row['night_orders_per_assigned_user']:.4f}")
c2.metric("Control Users", f"{rand['control_users']:,}", delta=f"Orders/User: {ct_row['night_orders_per_assigned_user']:.4f}", delta_color="off")
c3.metric("SRM Check (50:50)", f"p = {rand['srm_p_value']:.4f}", delta="PASSED" if rand["srm_passed"] else "SRM ALERT")
c4.metric(
    "Var. Contrib / User",
    f"₹{fd_row['variable_contribution_per_assigned_user_inr']:.2f} vs ₹{ct_row['variable_contribution_per_assigned_user_inr']:.2f}",
    delta="-30.96% (p < 0.001)",
    delta_color="inverse",
)

st.divider()

col_funnel, col_ci = st.columns(2)
with col_funnel:
    st.subheader("Night Conversion Funnel by Arm")
    fig_fun = go.Figure()
    for name, row, clr in [("Free Delivery", fd_row, ELECTRIC_VIOLET), ("Control", ct_row, TEAL)]:
        fig_fun.add_trace(
            go.Bar(
                name=name,
                x=["Assigned Users", "Converted (>=1 Night)", "Night Orders"],
                y=[row["assigned_users"], row["converted_users"], row["night_orders"]],
                marker_color=clr,
                text=[f"{int(row['assigned_users']):,}", f"{int(row['converted_users']):,}", f"{int(row['night_orders']):,}"],
                textposition="outside",
            )
        )
    fig_fun.update_layout(barmode="group", template=get_plotly_template(), height=380, margin=dict(l=16, r=16, t=24, b=16))
    st.plotly_chart(fig_fun, use_container_width=True)

with col_ci:
    st.subheader("95% Confidence Interval — Relative Lift (%)")
    tests_df = pd.DataFrame(exp["statistical_tests"])
    tests_df["err_plus"] = ((tests_df["ci_95_high"] - tests_df["abs_diff"]) / tests_df["control"].replace(0, 1)) * 100.0
    fig_ci = go.Figure(
        go.Bar(
            x=tests_df["rel_lift_pct"],
            y=tests_df["metric"],
            orientation="h",
            marker_color=[POS_GREEN if (s and v > 0) else (NEG_RED if (s and v < 0) else "#94A3B8") for s, v in zip(tests_df["significant_at_0_05"], tests_df["rel_lift_pct"])],
            text=[f"{v:+.2f}% (p={p:.3g})" for v, p in zip(tests_df["rel_lift_pct"], tests_df["p_value"])],
            textposition="outside",
        )
    )
    fig_ci.add_vline(x=0, line_dash="dash", line_color="#94A3B8")
    fig_ci.update_layout(template=get_plotly_template(), height=380, margin=dict(l=16, r=16, t=24, b=16), xaxis_title="Relative Lift (%)")
    st.plotly_chart(fig_ci, use_container_width=True)

st.warning(
    "**Statistical vs. Business Significance:** Night orders/assigned user rose **+14.85%** (statistically significant, p = 1.66e-10), "
    "but conversion rate was flat (**+1.67%**, p = 0.377) and **variable contribution per assigned user fell -30.96%** (₹27.82 vs ₹40.30, p = 5.50e-48). "
    "Free delivery destroyed unit economics without expanding the night customer base."
)

st.subheader("Weekly Novelty Decay (Post-Launch Weeks 1–8)")
wk_df = pd.DataFrame(exp["weekly_novelty"])
wk_metric = st.radio(
    "Select Weekly Novelty Metric",
    ["Order Lift (%)", "Orders / Assigned User", "Variable Contribution / User (₹)", "Weekly AOV (₹)"],
    horizontal=True,
)
col_w1, col_w2 = st.columns(2)
with col_w1:
    if wk_metric == "Order Lift (%)":
        fig_w = px.line(wk_df, x="post_launch_week", y="lift_orders_pct", markers=True, template=get_plotly_template(), color_discrete_sequence=[NEG_RED], title="Weekly Treatment Lift (%)")
        fig_w.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
    elif wk_metric == "Orders / Assigned User":
        fig_w = go.Figure()
        fig_w.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["free_delivery_orders_per_user"], mode="lines+markers", name="Free Delivery", line=dict(color=ELECTRIC_VIOLET)))
        fig_w.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["control_orders_per_user"], mode="lines+markers", name="Control", line=dict(color=TEAL)))
        fig_w.update_layout(template=get_plotly_template(), title="Weekly Orders / Assigned User")
    elif wk_metric == "Variable Contribution / User (₹)":
        fig_w = go.Figure()
        fig_w.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["free_delivery_var_contrib_per_user"], mode="lines+markers", name="Free Delivery", line=dict(color=NEG_RED)))
        fig_w.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["control_var_contrib_per_user"], mode="lines+markers", name="Control", line=dict(color=POS_GREEN)))
        fig_w.update_layout(template=get_plotly_template(), title="Weekly Variable Contribution / User (₹)")
    else:
        fig_w = go.Figure()
        fig_w.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["free_delivery_aov"], mode="lines+markers", name="Free Delivery", line=dict(color=ELECTRIC_VIOLET)))
        fig_w.add_trace(go.Scatter(x=wk_df["post_launch_week"], y=wk_df["control_aov"], mode="lines+markers", name="Control", line=dict(color=TEAL)))
        fig_w.update_layout(template=get_plotly_template(), title="Weekly AOV (₹)")
    st.plotly_chart(fig_w, use_container_width=True)

with col_w2:
    st.dataframe(wk_df, use_container_width=True, hide_index=True)

with st.expander("View Statistical Methodology, Randomization Balance & Full Group Table"):
    st.dataframe(tests_df, use_container_width=True, hide_index=True)
    st.dataframe(grp_df, use_container_width=True, hide_index=True)
    st.json(rand)
