"""Page 09: Conversational AI Data Analyst (Ask the Data)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.ai_analyst import answer_question_deterministic, execute_safe_sql
from src.dashboard_utils import (
    TEAL,
    get_plotly_template,
    inject_custom_css,
    render_page_header,
    render_theme_toggle,
    safe_page_config,
)

safe_page_config("AI Data Analyst | Zippto Night Owl")
inject_custom_css()
render_theme_toggle()

render_page_header(
    "Decision Intelligence / AI Data Analyst",
    "Ask the Data — Conversational Analytics",
    "Read-only DuckDB SQL assistant with deterministic offline routing, PII protection, SQL transparency, and auto-charting.",
)

if "ai_chat_history" not in st.session_state:
    st.session_state["ai_chat_history"] = []

quick_questions = [
    "Why is night delivery losing money?",
    "Which city should the CFO prioritize?",
    "Did free delivery improve profitability?",
    "What is the night delivery break-even volume?",
    "How does customer retention differ by city?",
]

st.markdown("**Suggested Analytical Questions:**")
q_cols = st.columns(len(quick_questions))
triggered_q = None
for idx, qq in enumerate(quick_questions):
    if q_cols[idx].button(qq, use_container_width=True, key=f"qq_{idx}"):
        triggered_q = qq

col_clr, _ = st.columns([1, 4])
if col_clr.button("Clear Conversation", type="secondary"):
    st.session_state["ai_chat_history"] = []
    st.rerun()

user_prompt = st.chat_input("Ask a question about Zippto Night Owl (no paid API key required)...")
active_q = triggered_q or user_prompt

if active_q:
    res = answer_question_deterministic(active_q)
    st.session_state["ai_chat_history"].append(res)

for i, item in enumerate(st.session_state["ai_chat_history"]):
    with st.chat_message("user"):
        st.write(item["question"])
    with st.chat_message("assistant"):
        st.markdown(item["answer"])
        with st.expander("Executed Read-Only SQL", expanded=(i == len(st.session_state["ai_chat_history"]) - 1)):
            st.code(item["sql"], language="sql")
        df_res: pd.DataFrame = item["result"]
        st.dataframe(df_res, use_container_width=True, hide_index=True)

        # Auto-chart when result has a categorical/time column + numeric column
        num_cols = df_res.select_dtypes(include="number").columns.tolist()
        cat_cols = [c for c in df_res.columns if c not in num_cols]
        if len(df_res) > 1 and num_cols and cat_cols:
            fig_auto = px.bar(
                df_res,
                x=cat_cols[0],
                y=num_cols[-1],
                template=get_plotly_template(),
                color_discrete_sequence=[TEAL],
            )
            fig_auto.update_layout(height=300, margin=dict(l=16, r=16, t=16, b=16))
            st.plotly_chart(fig_auto, use_container_width=True)

        st.download_button(
            "Download Result (CSV)",
            data=df_res.to_csv(index=False).encode("utf-8"),
            file_name=f"ai_analyst_result_{i + 1}.csv",
            mime="text/csv",
            key=f"dl_ai_{i}",
        )

st.divider()
st.subheader("Advanced: Run Custom Read-Only SELECT Query")
custom_sql = st.text_area(
    "Enter a SELECT query on approved tables (cleaned_orders, order_unit_economics, store_night_ledger, stores, experiment_assignment):",
    height=100,
)
if st.button("Run Safe Query"):
    try:
        df_custom = execute_safe_sql(custom_sql)
        st.dataframe(df_custom, use_container_width=True, hide_index=True)
        st.download_button(
            "Download Custom Query (CSV)",
            data=df_custom.to_csv(index=False).encode("utf-8"),
            file_name="custom_sql_result.csv",
            mime="text/csv",
        )
    except Exception as exc:
        st.error(str(exc))
