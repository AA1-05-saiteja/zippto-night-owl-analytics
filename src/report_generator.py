"""Generate One-Page CFO Memo (CFO_Memo.pdf) and Full Analytical Report (Zippto_Night_Owl_Report.pdf)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.download_data import get_processed_dir, get_reports_dir
from src.unit_economics import compute_unit_economics

NAVY = colors.HexColor("#0F172A")
TEAL = colors.HexColor("#0F766E")
LIGHT_BG = colors.HexColor("#F1F5F9")
RED = colors.HexColor("#DC2626")
GREEN = colors.HexColor("#16A34A")


def _draw_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(doc.leftMargin, 0.35 * inch, "Zippto Night Owl Analytics | India AI Open Round 2 | Kota Sai Teja")
    canvas.drawRightString(A4[0] - doc.rightMargin, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _table_style(header_bg=NAVY, right_align_from: int | None = None) -> TableStyle:
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if right_align_from is not None:
        cmds.append(("ALIGN", (right_align_from, 1), (-1, -1), "RIGHT"))
    return TableStyle(cmds)


def generate_cfo_memo(reports_dir: Path | None = None) -> Path:
    """Create strictly one-page executive CFO Memo PDF."""
    rep = reports_dir or get_reports_dir()
    rep.mkdir(parents=True, exist_ok=True)
    out_path = rep / "CFO_Memo.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )
    styles = getSampleStyleSheet()
    h_title = ParagraphStyle("MemoTitle", parent=styles["Heading1"], fontSize=15, textColor=NAVY, spaceAfter=4)
    h_sec = ParagraphStyle("MemoSec", parent=styles["Heading2"], fontSize=10.5, textColor=TEAL, spaceBefore=6, spaceAfter=3)
    body = ParagraphStyle("MemoBody", parent=styles["Normal"], fontSize=8.7, leading=11.5, textColor=NAVY)
    small = ParagraphStyle("MemoSmall", parent=styles["Normal"], fontSize=8.0, leading=10.5, textColor=NAVY)

    story = [
        Paragraph("ZIPPTO EXECUTIVE MEMORANDUM — NIGHT OWL PROFITABILITY", h_title),
        Paragraph(
            "<b>To:</b> Chief Financial Officer, Zippto &nbsp;|&nbsp; "
            "<b>From:</b> Kota Sai Teja (Data Analytics) &nbsp;|&nbsp; "
            "<b>Date:</b> December 2026<br/>"
            "<b>Subject:</b> Night Owl (00:00–04:00 IST) Profitability &amp; Free-Delivery Experiment Decision",
            body,
        ),
        Spacer(1, 5),
        Paragraph("1. Executive Decision", h_sec),
        Paragraph(
            "<b>MODIFY &amp; RESTRICT NIGHT OWL IMMEDIATELY:</b> (1) <b>Discontinue the free-delivery experiment</b>; "
            "(2) <b>Pause/exit Night Owl in Gurugram &amp; Hyderabad</b>; and (3) <b>Continue Bengaluru &amp; Mumbai conditionally</b> "
            "with a Rs. 25 delivery fee (or Rs. 500+ minimum basket for free delivery) and a 20% store-night cost reduction target.",
            body,
        ),
        Paragraph("2. Three Quantified Pieces of Evidence (Post-Launch: 28 Sep – 22 Nov 2026)", h_sec),
        Paragraph(
            "• <b>Night Delivery Loses Rs. 6.32 Lakh (Rs. -21.52/order):</b> Across 29,343 night orders, variable contribution "
            "is +Rs. 48.71/order (+Rs. 14.29L), but Rs. 2,300/store-night fixed costs across 896 store-nights (Rs. 20.61L) create a "
            "net loss of <b>Rs. -6,31,513</b> (vs Day profit of <b>+Rs. 97.17/order</b>, +Rs. 1.40 Cr total). Refund-adjusted night loss is Rs. -24.36/order.<br/>"
            "• <b>Losses Are Heavily Concentrated in Two Cities:</b> Gurugram (Rs. -50.65/order, -Rs. 2.65L) and Hyderabad "
            "(Rs. -52.14/order, -Rs. 2.64L) generate <b>83.8% of total night losses</b> due to low density (~23 vs 47-49 breakeven orders/store-night). "
            "Bengaluru (44.96 vs 47 breakeven, Rs. -1.77/order) and Mumbai (40.06 vs 48, Rs. -9.41/order) are near breakeven.<br/>"
            "• <b>Free Delivery Destroys Margin &amp; Decays to Zero Lift:</b> In the 42,000-user ITT experiment, free delivery did not "
            "increase conversion (+1.67%, p=0.377) or daytime habit (+0.95%, p=0.275). While orders/user rose +14.85% (p&lt;0.001), "
            "variable contribution/user fell <b>-30.96%</b> (Rs. 27.82 vs Rs. 40.30, p&lt;0.001), and weekly order lift decayed from "
            "<b>+36.5% (Wk 1) to -0.1% (Wk 8)</b>.",
            body,
        ),
        Paragraph("3. Strategic Options Evaluated", h_sec),
    ]

    opts = [
        ["Option", "Financial Impact & Verdict"],
        ["Continue unchanged", "REJECT: Burns Rs. 6.32L / 8 wks; day profits subsidize structural night losses."],
        ["Restrict to Bengaluru & Mumbai", "ADOPT: Eliminates 83.8% of losses immediately; focuses on near-breakeven hubs."],
        ["Restore fee / min basket >= Rs. 500", "ADOPT: Recovers ~Rs. 15-25/order variable margin; pushes Bengaluru/Mumbai profitable."],
        ["Optimize store-night fixed cost (-20%)", "ADOPT: Cutting Rs. 2,300 to Rs. 1,840/night lowers breakeven from 48 to 38 orders/night."],
        ["Discontinue free-delivery promo", "ADOPT: Stops Rs. 12.48/user margin erosion; novelty effect already vanished by Wk 8."],
    ]
    t_opts = Table(opts, colWidths=[2.2 * inch, 4.9 * inch])
    t_opts.setStyle(_table_style(TEAL))
    story.append(t_opts)

    story.extend([
        Paragraph("4. Major Risks, Next Steps &amp; Monitoring", h_sec),
        Paragraph(
            "• <b>Risks:</b> Churn among high-frequency night users in Gurugram/Hyderabad (~3,143 users); temporary volume dip in Bengaluru/Mumbai "
            "upon restoring delivery fees; rider supply retention if night shifts are reduced.<br/>"
            "• <b>Next Steps (30 Days):</b> (1) End free-delivery test immediately; (2) Sunset night shifts in Gurugram &amp; Hyderabad; "
            "(3) Pilot Rs. 25 fee / Rs. 499+ free-delivery threshold and lean dark-store staffing in Bengaluru &amp; Mumbai.<br/>"
            "• <b>Weekly KPIs to Monitor:</b> Contribution margin/night order (target &gt;= Rs. 0), orders/store-night (target &gt;= 48), "
            "night refund rate (currently 2.72% vs 1.81% day), and 14-day retention of affected night customers.",
            small,
        ),
    ])

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return out_path


def generate_full_report(
    processed_dir: Path | None = None,
    reports_dir: Path | None = None,
) -> Path:
    """Generate the comprehensive Zippto_Night_Owl_Report.pdf from verified outputs."""
    proc = processed_dir or get_processed_dir()
    rep = reports_dir or get_reports_dir()
    rep.mkdir(parents=True, exist_ok=True)
    out_path = rep / "Zippto_Night_Owl_Report.pdf"

    with open(proc / "cleaning_summary.json", "r", encoding="utf-8") as f:
        clean_sum = json.load(f)
    with open(proc / "experiment_summary.json", "r", encoding="utf-8") as f:
        exp_sum = json.load(f)
    with open(proc / "customer_analysis_summary.json", "r", encoding="utf-8") as f:
        cust_sum = json.load(f)
    with open(proc / "demand_forecast.json", "r", encoding="utf-8") as f:
        fc_sum = json.load(f)

    audit_df = pd.read_csv(proc / "data_quality_audit.csv")
    qa_df = pd.read_csv(proc / "business_answers.csv")
    ue = compute_unit_economics()

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("RTitle", parent=styles["Title"], fontSize=20, textColor=NAVY, spaceAfter=10)
    h1 = ParagraphStyle("RH1", parent=styles["Heading1"], fontSize=13, textColor=TEAL, spaceBefore=10, spaceAfter=5)
    h2 = ParagraphStyle("RH2", parent=styles["Heading2"], fontSize=10.5, textColor=NAVY, spaceBefore=6, spaceAfter=3)
    body = ParagraphStyle("RBody", parent=styles["Normal"], fontSize=9.2, leading=13, textColor=NAVY)
    cell_s = ParagraphStyle("RCell", parent=styles["Normal"], fontSize=7.5, leading=9.5, textColor=NAVY)

    def _p(txt: str) -> Paragraph:
        return Paragraph(str(txt).replace("₹", "Rs. ").replace("&", "&amp;"), cell_s)

    story = [
        Spacer(1, 1.2 * inch),
        Paragraph("ZIPPTO NIGHT OWL ANALYTICS", title_s),
        Paragraph("<b>Are Late-Night Orders (00:00–04:00 IST) Making or Losing Money?</b>", styles["Heading2"]),
        Spacer(1, 0.25 * inch),
        Paragraph(
            "India AI Open Round 2 — Data Analyst (Build)<br/>"
            "<b>Participant:</b> Kota Sai Teja<br/>"
            "<b>Analysis Period:</b> 16 Weeks (3 August – 22 November 2026 IST; Night Launch: 28 September 2026)<br/>"
            "<b>Stack:</b> Python, DuckDB, SQL, Pandas, SciPy, Statsmodels, Scikit-learn, Streamlit, Plotly, ReportLab",
            body,
        ),
        PageBreak(),
    ]

    # Executive Summary & Business Problem
    story.extend([
        Paragraph("1. Executive Summary &amp; Business Problem", h1),
        Paragraph(
            "Zippto launched Night Owl (00:00–04:00 IST) across 16 night-enabled dark stores in Bengaluru, Mumbai, Gurugram, "
            "and Hyderabad on 28 September 2026, alongside a 42,000-customer randomized free-delivery experiment. "
            "Across the 8 post-launch weeks, Night Owl generated 29,343 delivered orders (16.89% of post-launch volume) and "
            "Rs. 13.56M in net GMV, but recorded a <b>net contribution loss of Rs. -631,513.43 (Rs. -21.52/order)</b> after "
            "accounting for Rs. 2,060,800 in store-night fixed operating costs. Meanwhile, daytime orders remained highly "
            "profitable at <b>Rs. +97.17/order</b> (Rs. 14.03M total). We recommend discontinuing free delivery, exiting night "
            "operations in Gurugram and Hyderabad, and optimizing Bengaluru and Mumbai.",
            body,
        ),
        Paragraph("2. Dataset &amp; Data Quality Cleaning Audit", h1),
        Paragraph(
            f"Raw dataset: {clean_sum['raw_rows']:,} order rows, 42,000 customers, 28 stores (16 night-enabled), 240 riders. "
            f"Normalized {clean_sum['utc_raw_rows']:,} legacy_pos UTC timestamps to IST, standardized {clean_sum['city_normalized_rows']:,} "
            f"city aliases, removed {clean_sum['duplicates_removed']:,} duplicate rows (preserving all {clean_sum['refund_rows']:,} "
            f"non-test -R refund transactions), and excluded {clean_sum['test_orders_removed']:,} test orders, yielding "
            f"<b>{clean_sum['delivered_orders']:,} cleaned delivered orders</b>.",
            body,
        ),
        Spacer(1, 4),
    ])

    audit_tbl_data = [["Issue", "Rows Affected", "Before", "After", "Status"]] + [
        [_p(r["Issue"]), f"{int(r['Rows affected']):,}", f"{int(r['Before count']):,}", f"{int(r['After count']):,}", str(r["Validation status"])]
        for _, r in audit_df.iterrows()
    ]
    t_audit = Table(audit_tbl_data, colWidths=[2.6 * inch, 1.0 * inch, 0.9 * inch, 0.9 * inch, 1.0 * inch])
    t_audit.setStyle(_table_style())
    story.append(t_audit)

    # Unit Economics
    story.extend([
        Paragraph("3. Unit Economics: Night vs Day &amp; City Profitability", h1),
        Paragraph(
            "Using cost_sheet.json (22% gross margin on GMV-discount, +delivery fee, -Rs. 7 packaging, -rider cost by hour, "
            "-Rs. 2,300 per night-enabled store-night across all 896 store-nights), night variable contribution is Rs. +48.71/order "
            "but fixed store costs (-Rs. 70.23/order) push net margin to <b>Rs. -21.52/order</b>. Breakeven requires <b>48 orders/store-night</b> "
            "(actual: 32.75).",
            body,
        ),
        Spacer(1, 4),
    ])

    city_tbl_data = [["Rank", "City", "Night Orders", "Var. CM/Ord", "Store Cost", "Total Contrib", "CM/Order", "Breakeven"]] + [
        [
            str(r["profitability_rank"]),
            r["city"],
            f"{int(r['night_orders']):,}",
            f"Rs. {r['variable_contribution_per_order']:.2f}",
            f"Rs. {r['store_operating_cost']:,.0f}",
            f"Rs. {r['total_contribution']:,.2f}",
            f"Rs. {r['contribution_margin_per_order']:.2f}",
            f"{int(r['breakeven_orders_per_store_night'])}/night",
        ]
        for r in ue["city_night"]
    ]
    t_city = Table(city_tbl_data, colWidths=[0.4 * inch, 0.9 * inch, 0.8 * inch, 0.85 * inch, 0.9 * inch, 1.0 * inch, 0.85 * inch, 0.7 * inch])
    t_city.setStyle(_table_style())
    story.append(t_city)

    # 12 Business Questions + Executed SQL Queries
    story.append(PageBreak())
    story.append(Paragraph("4. All 12 Official Business Questions &amp; Executed SQL Queries", h1))
    qa_tbl_data = [["ID", "Question", "Calculated Answer", "Status"]] + [
        [r["Question ID"], _p(r["Business question"]), _p(r["Calculated answer"]), _p(r["Validation status"])]
        for _, r in qa_df.iterrows()
    ]
    t_qa = Table(qa_tbl_data, colWidths=[0.4 * inch, 2.7 * inch, 2.4 * inch, 1.0 * inch])
    t_qa.setStyle(_table_style())
    story.append(t_qa)
    story.append(Spacer(1, 6))
    story.append(Paragraph("Executed DuckDB SQL Queries (Q1–Q12)", h2))
    sql_style = ParagraphStyle("SQLCode", parent=styles["Normal"], fontName="Courier", fontSize=7.0, leading=8.8, textColor=NAVY, backColor=LIGHT_BG)
    for _, r in qa_df.iterrows():
        q_sql = str(r["SQL query"]).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        story.append(Paragraph(f"<b>{r['Question ID']}:</b> {r['Business question']}", cell_s))
        story.append(Paragraph(q_sql, sql_style))
        story.append(Spacer(1, 3))

    # Hourly Unit Economics Summary
    story.append(Paragraph("4b. Hourly Night vs Peak Day Unit Economics", h2))
    hr_df = pd.DataFrame(ue["hourly"])
    hr_sub = hr_df.loc[hr_df["order_hour"].isin([0, 1, 2, 3, 12, 19, 20, 22])]
    hr_tbl = [["Hour (IST)", "Band", "Orders", "AOV", "Var. CM/Order"]] + [
        [
            f"{int(r['order_hour']):02d}:00",
            "Night" if r["is_night"] else "Day",
            f"{int(r['delivered_orders']):,}",
            f"Rs. {r['aov']:.2f}",
            f"Rs. {r['variable_contribution_per_order']:.2f}",
        ]
        for _, r in hr_sub.iterrows()
    ]
    t_hr = Table(hr_tbl, colWidths=[0.9 * inch, 0.8 * inch, 1.1 * inch, 1.2 * inch, 1.5 * inch])
    t_hr.setStyle(_table_style())
    story.append(t_hr)

    # Experiment Analysis
    story.extend([
        Paragraph("5. Free-Delivery Experiment, Randomization &amp; Novelty Effect", h1),
        Paragraph(
            f"Randomization passed SRM check (21,098 free_delivery vs 20,902 control, chi2={exp_sum['randomization']['srm_chi2']}, "
            f"p={exp_sum['randomization']['srm_p_value']}). City (p={exp_sum['randomization']['city_chi2_p_value']}), "
            f"pre-launch orders (SMD={exp_sum['randomization']['pre_launch_orders_smd']}, p={exp_sum['randomization']['pre_launch_orders_p_value']}), "
            f"and pre-launch GMV (SMD={exp_sum['randomization']['pre_launch_gmv_smd']}, p={exp_sum['randomization']['pre_launch_gmv_p_value']}) "
            f"are balanced. Under Intent-to-Treat, night orders/user increased +14.85% (0.7467 vs 0.6501, p&lt;0.001), but conversion rate "
            f"was statistically unchanged (21.53% vs 21.18%, p=0.377) and variable contribution/user fell -30.96% (Rs. 27.82 vs Rs. 40.30, p&lt;0.001). "
            f"Weekly order lift decayed from +36.52% in Week 1 to -0.12% in Week 8.",
            body,
        ),
        Spacer(1, 4),
    ])

    exp_tbl_data = [["Metric", "Free Delivery", "Control", "Rel. Lift", "95% CI", "p-value"]] + [
        [
            _p(r["metric"]),
            str(r["free_delivery"]),
            str(r["control"]),
            f"{r['rel_lift_pct']:+.2f}%",
            f"[{r['ci_95_low']}, {r['ci_95_high']}]",
            f"{r['p_value']:.4g}",
        ]
        for r in exp_sum["statistical_tests"]
    ]
    t_exp = Table(exp_tbl_data, colWidths=[2.1 * inch, 0.85 * inch, 0.8 * inch, 0.75 * inch, 1.2 * inch, 0.8 * inch])
    t_exp.setStyle(_table_style())
    story.append(t_exp)
    story.append(Spacer(1, 4))

    wk_tbl = [["Post-Launch Wk", "FD Orders/User", "Ctrl Orders/User", "Order Lift %", "FD Var CM/User", "Ctrl Var CM/User"]] + [
        [
            f"Week {int(r['post_launch_week'])}",
            f"{r['free_delivery_orders_per_user']:.4f}",
            f"{r['control_orders_per_user']:.4f}",
            f"{r['lift_orders_pct']:+.2f}%",
            f"Rs. {r['free_delivery_var_contrib_per_user']:.2f}",
            f"Rs. {r['control_var_contrib_per_user']:.2f}",
        ]
        for r in exp_sum["weekly_novelty"]
    ]
    t_wk = Table(wk_tbl, colWidths=[1.0 * inch, 1.15 * inch, 1.15 * inch, 0.95 * inch, 1.1 * inch, 1.15 * inch], repeatRows=1)
    t_wk.setStyle(_table_style())
    story.append(t_wk)

    # Customer Insights, Forecasting, CFO Memo, AI Judgment, Limitations & Conclusion
    story.extend([
        Paragraph("6. Customer Behaviour &amp; 4-Week Demand Forecast", h1),
        Paragraph(
            f"<b>Daytime Habit Hypothesis:</b> Night users averaged 3.45 pre-launch and 3.44 post-launch day orders/user "
            f"(vs 3.40 and 3.44 for non-night users), and the randomized experiment showed no significant daytime spillover (p=0.275).<br/>"
            f"<b>4-Week Demand Forecast:</b> Best validated model on 14-day time-based holdout is <b>{fc_sum['overall']['best_model']}</b> "
            f"(MAE={fc_sum['overall']['model_scores'][fc_sum['overall']['best_model']]['MAE']}, "
            f"RMSE={fc_sum['overall']['model_scores'][fc_sum['overall']['best_model']]['RMSE']}, "
            f"WAPE={fc_sum['overall']['model_scores'][fc_sum['overall']['best_model']]['WAPE_pct']}%).",
            body,
        ),
        Paragraph("7. One-Page CFO Memo Summary", h1),
        Paragraph(
            "<b>Decision:</b> Modify &amp; Restrict Night Owl — (1) Discontinue the free-delivery experiment immediately; "
            "(2) Pause/exit Night Owl in Gurugram (Rs. -50.65/order) &amp; Hyderabad (Rs. -52.14/order), which drive 83.8% of night losses; "
            "(3) Continue Bengaluru (Rs. -1.77/order) &amp; Mumbai (Rs. -9.41/order) conditionally with a Rs. 25 delivery fee "
            "(or Rs. 500+ free-delivery threshold) and a 20% store-night cost reduction target. See standalone <b>reports/CFO_Memo.pdf</b>.",
            body,
        ),
        Paragraph("8. AI Judgment, Verification &amp; Limitations", h1),
        Paragraph(
            "<b>AI Judgment &amp; Verification:</b> Logged 6 key verification points in <b>reports/AI_Judgment.md</b>, including catching "
            "the -R refund suffix on 10,005 refunds, normalizing 102,224 UTC timestamps before deduplicating 3,702 cross-system rows, "
            "fixing PII regex filtering on CTEs in src/ai_analyst.py, and correcting an initial Q5 SLA assumption using executed SQL.<br/>"
            "<b>Limitations:</b> (1) Only 8 post-launch weeks (56 days) exist for demand forecasting; (2) 163 delivered orders have discount &gt; GMV "
            "retained under the official cost-sheet formula; (3) Store-night fixed costs are shared across experiment arms at the store level.",
            body,
        ),
        Paragraph("9. Conclusion &amp; Repository Links", h1),
        Paragraph(
            "Night Owl is structurally unprofitable under the current 4-city, free-delivery model (Rs. -631,513.43 loss; Rs. -21.52/order). "
            "Discontinuing free delivery, exiting Gurugram and Hyderabad night shifts, and focusing on the 48 orders/store-night breakeven "
            "in Bengaluru and Mumbai protects daytime profitability while preserving viable late-night demand.<br/>"
            "<b>Repository:</b> https://github.com/AA1-05-saiteja/zippto-night-owl-analytics",
            body,
        ),
    ])

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return out_path


def generate_all_reports() -> dict[str, str]:
    memo = generate_cfo_memo()
    full = generate_full_report()
    return {"cfo_memo": str(memo), "full_report": str(full)}


if __name__ == "__main__":
    out = generate_all_reports()
    print(json.dumps(out, indent=2))
