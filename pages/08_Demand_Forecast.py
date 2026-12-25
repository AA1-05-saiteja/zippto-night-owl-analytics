"""Page 08: Four-Week Night Demand Forecast."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard_utils import NAVY, TEAL, inject_custom_css, load_forecast_summary

st.set_page_config(page_title="Demand Forecast | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("Four-Week Night Demand Forecast")
fc = load_forecast_summary()

scope = st.selectbox("Forecast Scope", ["Overall (All 4 Cities)"] + sorted(fc["cities"].keys()))
data = fc["overall"] if scope.startswith("Overall") else fc["cities"][scope]

st.markdown(f"**Best Validated Model (14-day Time-Based Holdout):** `{data['best_model']}`")
scores_df = pd.DataFrame(data["model_scores"]).T.reset_index().rename(columns={"index": "Model"})
st.dataframe(scores_df, use_container_width=True, hide_index=True)

act_df = pd.DataFrame(data["actuals"])
fut_df = pd.DataFrame(data["forecast"])

fig = go.Figure()
fig.add_trace(go.Scatter(x=act_df["order_date"], y=act_df["night_orders"], mode="lines+markers", name="Actual Night Orders", line=dict(color=NAVY)))
fig.add_trace(go.Scatter(x=fut_df["order_date"], y=fut_df["forecast"], mode="lines+markers", name="4-Week Forecast", line=dict(color=TEAL, dash="dash")))
fig.add_trace(
    go.Scatter(
        x=pd.concat([fut_df["order_date"], fut_df["order_date"][::-1]]),
        y=pd.concat([fut_df["ci_upper"], fut_df["ci_lower"][::-1]]),
        fill="toself",
        fillcolor="rgba(15, 118, 110, 0.15)",
        line=dict(color="rgba(255,255,255,0)"),
        name="95% Prediction Interval",
    )
)
fig.update_layout(title=f"{scope} — Actual vs 28-Day Forecast", xaxis_title="Date (IST)", yaxis_title="Daily Night Orders")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Day-of-Week Seasonality (Overall)")
dow_df = pd.DataFrame(fc["dow_seasonality"])
fig_dow = px.bar(dow_df, x="day_name", y="night_orders", color_discrete_sequence=[TEAL], labels={"day_name": "Day of Week", "night_orders": "Avg Night Orders"})
st.plotly_chart(fig_dow, use_container_width=True)

st.info(f"**Limitation:** {fc['limitations']}")
