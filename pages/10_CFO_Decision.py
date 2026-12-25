"""Page 10: Boardroom CFO Decision Centre & Night Owl Decision Simulator."""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from src.dashboard_utils import (
    format_inr,
    inject_custom_css,
    render_page_header,
    render_theme_toggle,
    safe_page_config,
)
from src.download_data import get_reports_dir

safe_page_config("CFO Decision Centre | Zippto Night Owl")
inject_custom_css()
render_theme_toggle()

render_page_header(
    "Decision Intelligence / CFO Decision Centre",
    "CFO Decision Centre & Scenario Simulator",
    "Boardroom recommendation, quantified evidence, risk assessment, and interactive Night Owl Decision Simulator.",
)

st.error(
    "**EXECUTIVE RECOMMENDATION:** **Modify & Restrict Night Owl** — "
    "(1) **Discontinue the Free-Delivery Experiment immediately**; "
    "(2) **Pause or exit Night Owl in Gurugram & Hyderabad** (83.8% of total night losses); "
    "(3) **Continue Bengaluru & Mumbai conditionally** with a ₹25 delivery fee (or ₹500+ free-delivery threshold) and store-cost optimization."
)

e1, e2, e3 = st.columns(3)
e1.metric("1. Post-Launch Night Loss", "₹-6,31,513", delta="₹-21.52/order (vs ₹+97.17 day)", delta_color="inverse")
e2.metric("2. Gurugram + Hyderabad Loss", "₹-5,29,276", delta="83.8% of all night losses", delta_color="inverse")
e3.metric("3. Free-Delivery ROI", "₹-12.48 / user", delta="-30.96% var. contrib; Wk 8 lift -0.12%", delta_color="inverse")

st.divider()

# --- UNIQUE FEATURE: NIGHT OWL DECISION SIMULATOR ---
st.subheader("🎛️ Night Owl Decision Simulator (Interactive What-If Model)")
st.warning("**SIMULATION DISCLAIMER:** Outputs below are deterministic unit-economics simulations for scenario planning — not historical actuals or causal forecasts.")

# Actual post-launch night baseline constants (29,343 orders, 896 store-nights)
BASE_STORE_COST = 2300.0
BASE_RIDER_COST = 58.0
BASE_PACKAGING = 7.0
BASE_DELIV_FEE = round(339725.0 / 29343.0, 2)  # ₹11.58 avg observed
BASE_AOV = 475.08
BASE_DISC_PCT = round((318078.94 / 13940154.26) * 100.0, 2)  # 2.28%
BASE_ORDERS = 29343
BASE_STORE_NIGHTS = 896
BASE_TOTAL_CONTRIB = -631513.43

if st.button("Reset Simulator to Actual Baseline"):
    for k, v in [
        ("sim_store_cost", BASE_STORE_COST),
        ("sim_rider_cost", BASE_RIDER_COST),
        ("sim_pack_cost", BASE_PACKAGING),
        ("sim_deliv_fee", 25.0),
        ("sim_aov", BASE_AOV),
        ("sim_disc_pct", BASE_DISC_PCT),
        ("sim_orders", BASE_ORDERS),
    ]:
        st.session_state[k] = v
    st.rerun()

sc1, sc2, sc3, sc4 = st.columns(4)
sim_store_cost = sc1.slider("Night Store Cost / Night (₹)", 1000.0, 3000.0, BASE_STORE_COST, 50.0, key="sim_store_cost")
sim_rider_cost = sc2.slider("Night Rider Cost / Order (₹)", 34.0, 80.0, BASE_RIDER_COST, 1.0, key="sim_rider_cost")
sim_pack_cost = sc3.slider("Packaging Cost / Order (₹)", 3.0, 15.0, BASE_PACKAGING, 0.5, key="sim_pack_cost")
sim_deliv_fee = sc4.slider("Delivery Fee / Order (₹)", 0.0, 40.0, BASE_DELIV_FEE, 1.0, key="sim_deliv_fee")

sc5, sc6, sc7 = st.columns(3)
sim_aov = sc5.slider("Average Basket Value / AOV (₹)", 350.0, 800.0, BASE_AOV, 10.0, key="sim_aov")
sim_disc_pct = sc6.slider("Discount (% of GMV)", 0.0, 10.0, BASE_DISC_PCT, 0.25, key="sim_disc_pct")
sim_orders = sc7.slider("Expected 8-Week Night Orders", 10000, 60000, BASE_ORDERS, 500, key="sim_orders")

# Dynamic simulator math
sim_net_rev_per_order = 0.22 * (sim_aov * (1.0 - sim_disc_pct / 100.0)) + sim_deliv_fee
sim_var_cm_per_order = sim_net_rev_per_order - sim_rider_cost - sim_pack_cost
sim_total_fixed = sim_store_cost * BASE_STORE_NIGHTS
sim_total_contrib = (sim_var_cm_per_order * sim_orders) - sim_total_fixed
sim_cm_per_order = sim_total_contrib / sim_orders
sim_breakeven_total = math.ceil(sim_total_fixed / sim_var_cm_per_order) if sim_var_cm_per_order > 0 else float("inf")
sim_addl_orders = max(0, sim_breakeven_total - sim_orders) if math.isfinite(sim_breakeven_total) else float("inf")
sim_delta_vs_base = sim_total_contrib - BASE_TOTAL_CONTRIB

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Projected Margin / Order", f"₹{sim_cm_per_order:,.2f}", delta=f"Var CM: ₹{sim_var_cm_per_order:,.2f}")
m2.metric("Projected Total Contrib.", format_inr(sim_total_contrib), delta=f"vs Base: {format_inr(sim_delta_vs_base)}")
m3.metric("Break-Even Orders (8 wks)", f"{sim_breakeven_total:,}" if math.isfinite(sim_breakeven_total) else "Unachievable")
m4.metric("Add'l Orders Needed", f"{sim_addl_orders:,}" if math.isfinite(sim_addl_orders) else "N/A")
m5.metric("Fixed Cost Savings", format_inr((BASE_STORE_COST - sim_store_cost) * BASE_STORE_NIGHTS))

st.divider()
st.subheader("Boardroom Scenario Comparison")
scenarios = pd.DataFrame(
    [
        {"Scenario": "1. Continue Current Operations", "Assumptions": "4 cities, mixed free delivery, ₹2,300/store-night", "8-Wk Night Contrib": "₹-6,31,513", "Verdict": "REJECT"},
        {"Scenario": "2. Optimize Store Operating Costs (-20%)", "Assumptions": "₹1,840/store-night across 16 stores", "8-Wk Night Contrib": "₹-2,19,353", "Verdict": "PARTIAL"},
        {"Scenario": "3. Restore ₹25 Delivery Fee (All Cities)", "Assumptions": "End free-delivery promo; keep 4 cities", "8-Wk Night Contrib": "₹-2,37,687", "Verdict": "PARTIAL"},
        {"Scenario": "4. Restrict to BLR + MUM + ₹25 Fee + -20% Cost", "Assumptions": "Exit GUR/HYD; 448 store-nights; ₹25 fee", "8-Wk Night Contrib": "₹+2,11,000+ (Sim.)", "Verdict": "ADOPT"},
    ]
)
st.dataframe(scenarios, use_container_width=True, hide_index=True)

col_r1, col_r2 = st.columns(2)
with col_r1:
    st.markdown(
        """
        **Financial & Operational Risks:**
        - Churn risk among ~3,143 Gurugram/Hyderabad night customers upon exit.
        - Temporary order-volume dip in Bengaluru/Mumbai if ₹25 delivery fee is restored without a ₹500+ free-delivery basket threshold.
        - Rider shift utilization if 00:00–04:00 slots are scaled back.
        """
    )
with col_r2:
    st.markdown(
        """
        **Experiment Limitations & Next Actions:**
        - **Limitations:** 8-week post-launch window; store fixed costs shared across RCT arms.
        - **Next 30 Days:** (1) Terminate free-delivery promo; (2) Sunset Gurugram & Hyderabad night shifts; (3) Pilot lean dark-store staffing + ₹499 free-delivery threshold in Bengaluru & Mumbai.
        """
    )

st.divider()
st.subheader("Download Official Executive Reports")
rep_dir = get_reports_dir()
d1, d2, d3 = st.columns(3)
for col, label, fname, mime in [
    (d1, "📄 Download One-Page CFO Memo (PDF)", "CFO_Memo.pdf", "application/pdf"),
    (d2, "📘 Download Full 6-Page Report (PDF)", "Zippto_Night_Owl_Report.pdf", "application/pdf"),
    (d3, "🧠 Download AI Judgment Log (MD)", "AI_Judgment.md", "text/markdown"),
]:
    fpath = rep_dir / fname
    if fpath.exists():
        col.download_button(label, data=fpath.read_bytes(), file_name=fname, mime=mime, use_container_width=True)
