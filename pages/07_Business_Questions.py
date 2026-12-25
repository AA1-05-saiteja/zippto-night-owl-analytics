"""Page 07: Official 12 Business Questions."""

from __future__ import annotations

import streamlit as st

from src.dashboard_utils import (
    inject_custom_css,
    load_business_answers,
    render_page_header,
    render_theme_toggle,
    safe_page_config,
)

safe_page_config("12 Business Questions | Zippto Night Owl")
inject_custom_css()
render_theme_toggle()

render_page_header(
    "Decision Intelligence / 12 Business Questions",
    "12 Official Business Questions",
    "Every answer is computed via executed DuckDB SQL and independently cross-checked in Pandas.",
)

df = load_business_answers()

st.dataframe(
    df[["Question ID", "Business question", "Calculated answer", "Unit", "Interpretation", "Validation status"]],
    use_container_width=True,
    hide_index=True,
)

st.download_button(
    "Download Business_Answers.csv",
    data=df.to_csv(index=False).encode("utf-8"),
    file_name="Business_Answers.csv",
    mime="text/csv",
)

st.divider()
st.subheader("Inspect Executed DuckDB SQL Queries")
for _, row in df.iterrows():
    with st.expander(f"{row['Question ID']}: {row['Business question']} — **{row['Calculated answer']}**"):
        st.code(row["SQL query"], language="sql")
        st.caption(f"Interpretation: {row['Interpretation']} | Status: {row['Validation status']}")
