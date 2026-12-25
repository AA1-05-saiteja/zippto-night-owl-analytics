"""Page 10: CFO Decision & Report Downloads."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.dashboard_utils import inject_custom_css
from src.download_data import get_reports_dir

st.set_page_config(page_title="CFO Decision | Zippto Night Owl", layout="wide")
inject_custom_css()

st.title("CFO Decision & Executive Recommendation")

st.error(
    "**EXECUTIVE RECOMMENDATION:** **Modify & Restrict Night Owl** — "
    "(1) **Discontinue the Free-Delivery Experiment immediately**; "
    "(2) **Pause or exit Night Owl in Gurugram & Hyderabad** (unless store operating costs can be cut by >50%); "
    "(3) **Continue Bengaluru & Mumbai conditionally** with a ₹25 delivery fee (or ₹499+ free-delivery threshold) and store-cost optimization."
)

col1, col2, col3 = st.columns(3)
col1.metric("Post-Launch Night Net Loss", "₹-6,31,513", delta="₹-21.52 per order", delta_color="inverse")
col2.metric("Gurugram + Hyderabad Loss", "₹-5,29,276", delta="83.8% of total night loss", delta_color="inverse")
col3.metric("Free-Delivery Value Destruction", "₹-12.48 / user", delta="-30.96% var. contrib", delta_color="inverse")

st.subheader("Options Evaluated")
st.markdown(
    """
    | Option | Financial & Operational Verdict |
    |---|---|
    | **1. Continue night delivery unchanged** | **Reject.** Loses ₹6.32L over 8 weeks (₹-21.52/order); day profit subsidizes night losses. |
    | **2. Restrict night delivery to profitable/near-breakeven cities** | **Adopt.** Bengaluru (44.96 vs 47 orders/store-night, ₹-1.77/order) & Mumbai (40.06 vs 48, ₹-9.41/order) are near break-even; Gurugram (₹-50.65/order) & Hyderabad (₹-52.14/order) drive 83.8% of losses. |
    | **3. Change delivery fees or minimum basket values** | **Adopt.** Restore ₹25 delivery fee or set minimum basket ≥ ₹500 for free delivery to lift variable contribution above ₹55/order. |
    | **4. Optimize staffing & store operating costs** | **Adopt.** Reducing ₹2,300/store-night fixed cost by 20% (to ₹1,840) immediately turns Bengaluru (+₹8.46/order) and Mumbai (+₹2.07/order) profitable. |
    | **5. Modify or discontinue free-delivery experiment** | **Discontinue.** Order lift decayed from +36.5% (Wk 1) to -0.1% (Wk 8), conversion was flat (p=0.377), and variable contribution fell -30.96%. |
    """
)

st.divider()
st.subheader("Download Official Reports")
rep_dir = get_reports_dir()
for label, fname, mime in [
    ("Download One-Page CFO Memo (PDF)", "CFO_Memo.pdf", "application/pdf"),
    ("Download Full Analytical Report (PDF)", "Zippto_Night_Owl_Report.pdf", "application/pdf"),
    ("Download AI Judgment Log (Markdown)", "AI_Judgment.md", "text/markdown"),
]:
    fpath = rep_dir / fname
    if fpath.exists():
        st.download_button(label, data=fpath.read_bytes(), file_name=fname, mime=mime)
    else:
        st.caption(f"{fname} will be available after running `python -m src.report_generator`.")
