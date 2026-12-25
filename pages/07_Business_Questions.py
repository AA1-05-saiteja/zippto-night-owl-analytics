"""Page 07: Official 12 Business Questions."""

from __future__ import annotations

import streamlit as st

from src.dashboard_utils import inject_custom_css, load_business_answers

st.set_page_config(page_title="12 Business Questions | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("12 Official Business Questions")
st.markdown('<span class="badge-official">Executed DuckDB SQL & Independently Cross-Checked with Pandas</span>', unsafe_allow_html=True)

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
st.subheader("Inspect Executed SQL Queries")
for _, row in df.iterrows():
    with st.expander(f"{row['Question ID']}: {row['Business question']} — **{row['Calculated answer']}**"):
        st.code(row["SQL query"], language="sql")
        st.caption(f"Interpretation: {row['Interpretation']} | Status: {row['Validation status']}")
