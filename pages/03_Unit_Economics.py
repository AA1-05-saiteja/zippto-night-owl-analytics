"""Page 03: Unit Economics, Midnight Profitability Clock & Revenue Leakage Explorer."""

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
from src.unit_economics import compute_unit_economics

safe_page_config("Unit Economics | Zippto Night Owl")
inject_custom_css()

render_page_header(
    "Business Intelligence / Unit Economics",
    "Unit Economics, Midnight Clock & Revenue Leakage",
    "Official cost-sheet unit economics, 24-hour Midnight Profitability Clock, Revenue Leakage Explorer, and store-night fixed-cost ledger.",
)

ue_official = compute_unit_economics()
ledger_sum = ue_official["ledger_summary"]
st.info(
    f"**Official Post-Launch Store-Night Ledger:** {int(ledger_sum['total_store_nights']):,} store-nights "
    f"(16 night-enabled stores × 56 nights) | Zero-order store-nights: **{int(ledger_sum['zero_order_store_nights'])}** | "
    f"Complete Fixed Cost: **{format_inr(ledger_sum['complete_store_cost'])}** "
    f"(Allocated: {format_inr(ledger_sum['allocated_store_cost'])} + Unallocated: {format_inr(ledger_sum['unallocated_store_cost'])})"
)

orders = load_orders_ue()
ledger = load_store_ledger()
filtered = render_global_filters(orders, default_post_launch=True)

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

# --- UNIQUE FEATURE: MIDNIGHT PROFITABILITY CLOCK ---
st.divider()
st.subheader("🕐 Midnight Profitability Clock (24-Hour Radial View)")

hourly = (
    filtered.groupby(["order_hour", "is_night"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        aov=("gmv", "mean"),
        on_time_pct=("is_on_time", lambda s: float(s.mean() * 100.0)),
        var_cm_per_order=("variable_contribution", "mean"),
        net_cm_per_order=("contribution_after_allocated_store_cost", "mean"),
    )
    .sort_values("order_hour")
)
hourly["hour_label"] = hourly["order_hour"].apply(lambda h: f"{int(h):02d}:00")
hourly["band"] = hourly["is_night"].map({True: "Night (00–04 IST)", False: "Day (04–24 IST)"})

clock_metric = st.radio(
    "Clock Metric",
    ["Contribution Margin / Order (₹)", "Order Volume", "AOV (₹)", "On-Time Delivery (%)"],
    horizontal=True,
    key="clock_metric_sel",
)
clock_col_map = {
    "Contribution Margin / Order (₹)": "net_cm_per_order",
    "Order Volume": "orders",
    "AOV (₹)": "aov",
    "On-Time Delivery (%)": "on_time_pct",
}
c_col = clock_col_map[clock_metric]

col_clock, col_bar = st.columns([1.05, 1.0])

with col_clock:
    # Radial barpolar clock (00:00 at top, clockwise)
    colors_clock = [
        POS_GREEN if (c_col == "net_cm_per_order" and v >= 0) else (NEG_RED if c_col == "net_cm_per_order" else (ELECTRIC_VIOLET if n else TEAL))
        for v, n in zip(hourly[c_col], hourly["is_night"])
    ]
    r_vals = hourly[c_col].abs() if c_col == "net_cm_per_order" else hourly[c_col]
    fig_polar = go.Figure(
        go.Barpolar(
            r=r_vals,
            theta=hourly["order_hour"] * 15,
            width=[13] * len(hourly),
            marker_color=colors_clock,
            text=[f"{lbl} ({bnd}): {val:,.2f}" for lbl, bnd, val in zip(hourly["hour_label"], hourly["band"], hourly[c_col])],
            hoverinfo="text",
        )
    )
    fig_polar.update_layout(
        template=get_plotly_template(),
        polar=dict(
            angularaxis=dict(
                tickmode="array",
                tickvals=[h * 15 for h in range(24)],
                ticktext=[f"{h:02d}" for h in range(24)],
                direction="clockwise",
                rotation=90,
            ),
        ),
        height=420,
        margin=dict(l=24, r=24, t=30, b=24),
        title="24-Hour Clock (00–03 = Night Owl Window)",
    )
    st.plotly_chart(fig_polar, use_container_width=True)

with col_bar:
    # Accessible conventional bar chart alternative
    fig_alt = px.bar(
        hourly,
        x="hour_label",
        y=c_col,
        color="band",
        template=get_plotly_template(),
        color_discrete_map={"Night (00–04 IST)": ELECTRIC_VIOLET, "Day (04–24 IST)": TEAL},
        labels={"hour_label": "Hour (IST)", c_col: clock_metric},
        title="Accessible Conventional Hourly View",
    )
    fig_alt.update_layout(height=420, margin=dict(l=16, r=16, t=36, b=16), legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig_alt, use_container_width=True)

sel_hour = st.selectbox("Inspect Specific Hour Details (IST)", hourly["order_hour"].tolist(), format_func=lambda h: f"{int(h):02d}:00 IST")
hr_row = hourly.loc[hourly["order_hour"] == sel_hour].iloc[0]
hc1, hc2, hc3, hc4 = st.columns(4)
hc1.metric("Hour Orders", f"{int(hr_row['orders']):,}")
hc2.metric("Hour AOV", f"₹{hr_row['aov']:,.2f}")
hc3.metric("Hour On-Time %", f"{hr_row['on_time_pct']:.2f}%")
hc4.metric("Hour Net Margin / Order", f"₹{hr_row['net_cm_per_order']:,.2f}")

# --- UNIQUE FEATURE: REVENUE LEAKAGE EXPLORER ---
st.divider()
st.subheader("💧 Revenue Leakage Explorer (Official Cost-Sheet Waterfall)")

leak_scope = st.selectbox(
    "Compare Leakage Slice",
    ["Filtered Selection (All)", "Post-Launch Night Only", "Post-Launch Day Only"] + [f"Night — {c}" for c in sorted(orders["city"].unique())],
)

if leak_scope == "Post-Launch Night Only":
    ldf = orders.loc[orders["is_post_launch"] & orders["is_night"]]
elif leak_scope == "Post-Launch Day Only":
    ldf = orders.loc[orders["is_post_launch"] & (~orders["is_night"])]
elif leak_scope.startswith("Night — "):
    c_name = leak_scope.replace("Night — ", "")
    ldf = orders.loc[orders["is_post_launch"] & orders["is_night"] & (orders["city"] == c_name)]
else:
    ldf = filtered

n_ldf = ldf.loc[ldf["is_post_launch"] & ldf["is_night"]]
if not n_ldf.empty:
    l_dates = set(n_ldf["order_date"].unique())
    l_stores = set(n_ldf["store_id"].unique())
    l_store_cost = float(ledger.loc[ledger["night_date"].isin(l_dates) & ledger["store_id"].isin(l_stores), "store_night_cost"].sum())
else:
    l_store_cost = 0.0

g_gmv = float(ldf["gmv"].sum())
disc = float(ldf["discount"].sum())
merch_margin = 0.22 * (g_gmv - disc)
deliv_fee = float(ldf["delivery_fee"].sum())
rider_c = float(ldf["rider_cost"].sum())
pack_c = float(ldf["packaging_cost"].sum())
final_contrib = merch_margin + deliv_fee - rider_c - pack_c - l_store_cost
refunds_sep = float(ldf["refund_amount"].sum())
refund_adj_contrib = final_contrib - 0.22 * refunds_sep

wf_x = ["Merchandise Margin\n22%*(GMV-Disc)", "Delivery Fee\nRevenue", "Rider Cost", "Packaging Cost", "Night Store\nOperating Cost", "Final\nContribution"]
wf_y = [merch_margin, deliv_fee, -rider_c, -pack_c, -l_store_cost, final_contrib]
fig_leak = go.Figure(
    go.Waterfall(
        x=wf_x,
        y=wf_y,
        measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        text=[format_inr(v) for v in wf_y],
        textposition="outside",
        increasing={"marker": {"color": POS_GREEN}},
        decreasing={"marker": {"color": NEG_RED}},
        totals={"marker": {"color": POS_GREEN if final_contrib >= 0 else NEG_RED}},
    )
)
fig_leak.update_layout(
    template=get_plotly_template(),
    height=410,
    margin=dict(l=16, r=16, t=24, b=16),
    yaxis_title="INR (₹)",
)
st.plotly_chart(fig_leak, use_container_width=True)

st.caption(
    f"**Gross GMV:** {format_inr(g_gmv)} | **Discounts:** {format_inr(disc)} | "
    f"**Separate Refunds:** {format_inr(refunds_sep)} | "
    f"**Refund-Adjusted Sensitivity Contribution:** {format_inr(refund_adj_contrib)} "
    f"(₹{(refund_adj_contrib / len(ldf)):,.2f}/order)"
)

st.subheader("Official City Break-Even & Refund-Adjusted Sensitivity")
city_df = pd.DataFrame(ue_official["city_night"])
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
