"""Page 08: Four-Week Night Demand Forecast."""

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
    load_forecast_summary,
    render_page_header,
    render_theme_toggle,
    safe_page_config,
)

safe_page_config("Demand Forecast | Zippto Night Owl")
inject_custom_css()
render_theme_toggle()

render_page_header(
    "Growth Intelligence / Demand Forecast",
    "Four-Week Night Demand Forecast",
    "Time-based 14-day holdout validation comparing Seasonal Naive (7-day), Day-of-Week Mean, and Ridge Regression.",
)

fc = load_forecast_summary()

scope = st.selectbox("Forecast Scope", ["Overall (All 4 Cities)"] + sorted(fc["cities"].keys()))
data = fc["overall"] if scope.startswith("Overall") else fc["cities"][scope]

st.success(f"**Best Validated Model (14-Day Time-Based Holdout):** `{data['best_model']}`")
scores_df = pd.DataFrame(data["model_scores"]).T.reset_index().rename(columns={"index": "Model"})
st.dataframe(scores_df, use_container_width=True, hide_index=True)

act_df = pd.DataFrame(data["actuals"])
fut_df = pd.DataFrame(data["forecast"])

fig = go.Figure()
fig.add_trace(go.Scatter(x=act_df["order_date"], y=act_df["night_orders"], mode="lines+markers", name="Observed Night Orders", line=dict(color=TEAL)))
fig.add_trace(go.Scatter(x=fut_df["order_date"], y=fut_df["forecast"], mode="lines+markers", name="4-Week Forecast (Simulated)", line=dict(color=ELECTRIC_VIOLET, dash="dash")))
fig.add_trace(
    go.Scatter(
        x=pd.concat([fut_df["order_date"], fut_df["order_date"][::-1]]),
        y=pd.concat([fut_df["ci_upper"], fut_df["ci_lower"][::-1]]),
        fill="toself",
        fillcolor="rgba(139, 92, 246, 0.16)",
        line=dict(color="rgba(255,255,255,0)"),
        name="95% Prediction Interval",
    )
)
fig.update_layout(
    template=get_plotly_template(),
    title=f"{scope} — Observed vs 28-Day Forecast",
    xaxis_title="Date (IST)",
    yaxis_title="Daily Night Orders",
    height=410,
)
st.plotly_chart(fig, use_container_width=True)

col1, col2 = st.columns(2)
with col1:
    st.subheader("Day-of-Week Seasonality (Overall)")
    dow_df = pd.DataFrame(fc["dow_seasonality"])
    fig_dow = px.bar(
        dow_df,
        x="day_name",
        y="night_orders",
        template=get_plotly_template(),
        color_discrete_sequence=[TEAL],
        labels={"day_name": "Day of Week", "night_orders": "Avg Night Orders"},
    )
    st.plotly_chart(fig_dow, use_container_width=True)

with col2:
    st.subheader("28-Day Forecast Table")
    st.dataframe(fut_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Forecast (CSV)",
        data=fut_df.to_csv(index=False).encode("utf-8"),
        file_name=f"zippto_forecast_{scope.lower().replace(' ', '_')}.csv",
        mime="text/csv",
    )

st.info(f"**Limitation:** {fc['limitations']}")
