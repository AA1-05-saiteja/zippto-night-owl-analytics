"""Page 02: Data Quality & Cleaning Audit."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.dashboard_utils import (
    ELECTRIC_VIOLET,
    TEAL,
    WARNING_AMBER,
    get_plotly_template,
    inject_custom_css,
    load_audit,
    load_cleaning_summary,
    render_page_header,
    render_theme_toggle,
    safe_page_config,
)

safe_page_config("Data Quality | Zippto Night Owl")
inject_custom_css()
render_theme_toggle()

render_page_header(
    "Overview / Data Quality",
    "Data Quality & Cleaning Reconciliation",
    "Full 16-week data audit: UTC-to-IST normalization, city standardization, duplicate removal, test exclusion, and -R refund preservation.",
)

summary = load_cleaning_summary()
audit_df = load_audit()

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Raw Rows", f"{summary['raw_rows']:,}")
c2.metric("UTC Rows (Raw)", f"{summary['utc_raw_rows']:,}")
c3.metric("City Normalized", f"{summary['city_normalized_rows']:,}")
c4.metric("Dups Removed", f"{summary['duplicates_removed']:,}")
c5.metric("Test Removed", f"{summary['test_orders_removed']:,}")
c6.metric("Cleaned Delivered", f"{summary['delivered_orders']:,}")

st.divider()

st.subheader("Sequential Cleaning Waterfall")
wf_steps = [
    "Raw Orders",
    "Duplicates Removed",
    "Test Orders Removed",
    "Cancelled Separated",
    "Refunds Separated (-R)",
    "Cleaned Delivered Orders",
]
wf_vals = [
    summary["raw_rows"],
    -summary["duplicates_removed"],
    -summary["test_orders_removed"],
    -summary["cancelled_orders"],
    -summary["refund_rows"],
    summary["delivered_orders"],
]
fig_wf = go.Figure(
    go.Waterfall(
        x=wf_steps,
        y=wf_vals,
        measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        text=[f"{v:+,}" if i in (1, 2, 3, 4) else f"{v:,}" for i, v in enumerate(wf_vals)],
        textposition="outside",
        increasing={"marker": {"color": TEAL}},
        decreasing={"marker": {"color": WARNING_AMBER}},
        totals={"marker": {"color": ELECTRIC_VIOLET}},
    )
)
fig_wf.update_layout(
    template=get_plotly_template(),
    height=400,
    margin=dict(l=16, r=16, t=24, b=16),
    yaxis_title="Row Count",
)
st.plotly_chart(fig_wf, use_container_width=True)

st.subheader("Complete Data Quality Audit Table")
st.dataframe(audit_df, use_container_width=True, hide_index=True)

st.download_button(
    "Download Data Quality Report (CSV)",
    data=audit_df.to_csv(index=False).encode("utf-8"),
    file_name="Data_Quality_Report.csv",
    mime="text/csv",
)
