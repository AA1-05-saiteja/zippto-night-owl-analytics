"""Page 09: Safe AI Data Analyst (Ask the Data)."""

from __future__ import annotations

import streamlit as st

from src.ai_analyst import answer_question_deterministic, execute_safe_sql
from src.dashboard_utils import inject_custom_css

st.set_page_config(page_title="AI Data Analyst | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("Ask the Data — Read-Only Analytical Assistant")
st.caption("Uses a read-only DuckDB connection, blocks destructive SQL and PII columns, and provides deterministic SQL answers without requiring a paid AI API.")

presets = [
    "Which city loses the most money at night?",
    "What is the night repeat rate?",
    "Is free delivery statistically significant?",
    "Which hour has the highest contribution?",
    "How many orders are needed to break even?",
]

sel_preset = st.selectbox("Try a sample question:", ["(Custom question)"] + presets)
q_input = st.text_input("Ask a question about Zippto Night Owl:", value="" if sel_preset.startswith("(") else sel_preset)

if q_input.strip():
    res = answer_question_deterministic(q_input)
    st.success(res["answer"])
    with st.expander("Executed Read-Only SQL", expanded=True):
        st.code(res["sql"], language="sql")
    st.dataframe(res["result"], use_container_width=True, hide_index=True)

st.divider()
st.subheader("Advanced: Run Custom Read-Only SELECT Query")
custom_sql = st.text_area(
    "Enter a SELECT query on approved tables (cleaned_orders, order_unit_economics, store_night_ledger, stores, experiment_assignment):",
    height=110,
)
if st.button("Run Safe Query"):
    try:
        df_res = execute_safe_sql(custom_sql)
        st.dataframe(df_res, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error(str(exc))
