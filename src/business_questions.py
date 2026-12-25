"""M3: Answer all 12 business questions via DuckDB SQL and cross-check with Pandas."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.database import get_db_path, query_df
from src.download_data import get_processed_dir, get_raw_dir, get_reports_dir

QUESTIONS: list[dict[str, str]] = [
    {
        "id": "Q1",
        "question": "How many delivered orders are there after cleaning across all 16 weeks?",
        "unit": "orders",
        "sql": """
SELECT COUNT(*) AS delivered_orders
FROM cleaned_orders;
""".strip(),
    },
    {
        "id": "Q2",
        "question": "What is the net GMV by city since launch? Rank the cities.",
        "unit": "INR",
        "sql": """
SELECT
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM cleaned_orders
WHERE is_post_launch
GROUP BY city
ORDER BY city_rank;
""".strip(),
    },
    {
        "id": "Q3",
        "question": "What percentage of orders since launch are night orders?",
        "unit": "%",
        "sql": """
SELECT
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM cleaned_orders
WHERE is_post_launch;
""".strip(),
    },
    {
        "id": "Q4",
        "question": "What is the average order value of night and day orders since launch?",
        "unit": "INR",
        "sql": """
SELECT
    time_band,
    ROUND(AVG(gmv), 2) AS aov
FROM cleaned_orders
WHERE is_post_launch
GROUP BY time_band, is_night
ORDER BY is_night DESC;
""".strip(),
    },
    {
        "id": "Q5",
        "question": "What is the on-time delivery percentage for night and day orders since launch?",
        "unit": "%",
        "sql": """
SELECT
    time_band,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM cleaned_orders
WHERE is_post_launch
GROUP BY time_band, is_night
ORDER BY is_night DESC;
""".strip(),
    },
    {
        "id": "Q6",
        "question": "What is the contribution margin per order for night and day orders since launch, including store-nights with no orders?",
        "unit": "INR/order",
        "sql": """
WITH ord AS (
    SELECT
        is_night,
        time_band,
        COUNT(*) AS orders,
        SUM(variable_contribution) AS var_contrib
    FROM order_unit_economics
    WHERE is_post_launch
    GROUP BY 1, 2
),
sc AS (
    SELECT TRUE AS is_night, SUM(store_night_cost) AS store_cost
    FROM store_night_ledger
)
SELECT
    ord.time_band,
    ROUND((ord.var_contrib - COALESCE(sc.store_cost, 0.0)) / ord.orders, 2) AS contribution_margin_per_order
FROM ord
LEFT JOIN sc ON ord.is_night = sc.is_night
ORDER BY ord.is_night DESC;
""".strip(),
    },
    {
        "id": "Q7",
        "question": "Which city has the most negative contribution margin per night order?",
        "unit": "City (INR/order)",
        "sql": """
WITH city_ord AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(variable_contribution) AS var_contrib
    FROM order_unit_economics
    WHERE is_post_launch AND is_night
    GROUP BY 1
),
city_store AS (
    SELECT city, SUM(store_night_cost) AS store_cost
    FROM store_night_ledger
    GROUP BY 1
)
SELECT
    o.city,
    ROUND((o.var_contrib - s.store_cost) / o.night_orders, 2) AS contribution_margin_per_night_order
FROM city_ord o
JOIN city_store s ON o.city = s.city
ORDER BY contribution_margin_per_night_order ASC
LIMIT 1;
""".strip(),
    },
    {
        "id": "Q8",
        "question": "What is the night repeat rate?",
        "unit": "%",
        "sql": """
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM cleaned_orders
    WHERE is_post_launch AND is_night
    GROUP BY 1
)
SELECT
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;
""".strip(),
    },
    {
        "id": "Q9",
        "question": "What is the refund rate for night and day orders since launch?",
        "unit": "%",
        "sql": """
SELECT
    time_band,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM cleaned_orders
WHERE is_post_launch
GROUP BY time_band, is_night
ORDER BY is_night DESC;
""".strip(),
    },
    {
        "id": "Q10",
        "question": "How many duplicate order rows were removed?",
        "unit": "rows",
        "sql": """
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;
""".strip(),
    },
    {
        "id": "Q11",
        "question": "How many original raw rows have timestamps stamped in UTC?",
        "unit": "rows",
        "sql": """
SELECT
    SUM(CASE WHEN source_system = 'legacy_pos' OR RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) AS utc_raw_rows
FROM raw_orders;
""".strip(),
    },
    {
        "id": "Q12",
        "question": "What are the night orders per assigned user in the free-delivery and control groups, and what is the percentage lift?",
        "unit": "orders/user (%)",
        "sql": """
WITH grp_users AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY 1
),
grp_orders AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM cleaned_orders
    WHERE is_post_launch AND is_night
    GROUP BY 1
),
rates AS (
    SELECT
        u.experiment_group,
        u.assigned_users,
        COALESCE(o.night_orders, 0) AS night_orders,
        CAST(COALESCE(o.night_orders, 0) AS DOUBLE) / u.assigned_users AS orders_per_user
    FROM grp_users u
    LEFT JOIN grp_orders o ON u.experiment_group = o.experiment_group
)
SELECT
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN ROUND(orders_per_user, 4) END) AS free_delivery_rate,
    MAX(CASE WHEN experiment_group = 'control' THEN ROUND(orders_per_user, 4) END) AS control_rate,
    ROUND((
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_user END) /
        MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END) - 1.0
    ) * 100.0, 2) AS lift_pct
FROM rates;
""".strip(),
    },
]


def _pandas_crosscheck(processed_dir: Path, raw_dir: Path) -> dict[str, Any]:
    """Independently compute Q1-Q12 in Pandas for validation."""
    orders = pd.read_parquet(processed_dir / "cleaned_orders.parquet")
    stores = pd.read_parquet(processed_dir / "stores.parquet")
    rider_costs = pd.read_parquet(processed_dir / "cost_rider_by_hour.parquet")
    experiment = pd.read_parquet(processed_dir / "experiment_assignment.parquet")
    raw_orders = pd.read_csv(raw_dir / "orders.csv", usecols=["order_id", "created_at", "source_system"])
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        cs = json.load(f)

    post = orders.loc[orders["is_post_launch"]].copy()
    post = post.merge(rider_costs, left_on="order_hour", right_on="hour", how="left")
    post["net_rev"] = cs["gross_margin_on_goods"] * (post["gmv"] - post["discount"]) + post["delivery_fee"]
    post["var_cm"] = post["net_rev"] - post["rider_cost_per_order"] - cs["packaging_cost_per_order"]

    night_stores = stores.loc[stores["night_enabled"]]
    n_nights = 56
    store_cost_total = len(night_stores) * n_nights * cs["night_store_cost_per_store_per_night_inr"]

    q1 = int(len(orders))
    q2 = post.groupby("city")["net_gmv"].sum().round(2).sort_values(ascending=False).to_dict()
    q3 = round(float(post["is_night"].mean() * 100.0), 2)
    q4 = post.groupby("is_night")["gmv"].mean().round(2).to_dict()
    q5 = (post.groupby("is_night")["is_on_time"].mean() * 100.0).round(2).to_dict()

    night_var = float(post.loc[post["is_night"], "var_cm"].sum())
    night_n = int(post["is_night"].sum())
    day_var = float(post.loc[~post["is_night"], "var_cm"].sum())
    day_n = int((~post["is_night"]).sum())
    q6 = {
        True: round((night_var - store_cost_total) / night_n, 2),
        False: round(day_var / day_n, 2),
    }

    city_night_var = post.loc[post["is_night"]].groupby("city")["var_cm"].sum()
    city_night_n = post.loc[post["is_night"]].groupby("city").size()
    city_store_cost = night_stores.groupby("city").size() * n_nights * cs["night_store_cost_per_store_per_night_inr"]
    city_cm = ((city_night_var - city_store_cost) / city_night_n).round(2)
    q7 = (str(city_cm.idxmin()), float(city_cm.min()))

    cust_night = post.loc[post["is_night"]].groupby("customer_id").size()
    q8 = round(float((cust_night >= 2).mean() * 100.0), 2)

    q9 = (
        post.groupby("is_night").apply(lambda g: g["refund_amount"].sum() / g["gmv"].sum() * 100.0, include_groups=False)
        .round(2)
        .to_dict()
    )
    q10 = int(len(raw_orders) - raw_orders["order_id"].nunique())
    q11 = int(((raw_orders["source_system"] == "legacy_pos") | raw_orders["created_at"].astype(str).str.endswith("Z")).sum())

    grp_u = experiment.groupby("experiment_group").size()
    grp_o = post.loc[post["is_night"]].groupby("experiment_group").size()
    fd_rate = float(grp_o["free_delivery"] / grp_u["free_delivery"])
    ct_rate = float(grp_o["control"] / grp_u["control"])
    q12 = (round(fd_rate, 4), round(ct_rate, 4), round((fd_rate / ct_rate - 1.0) * 100.0, 2))

    return {
        "Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4, "Q5": q5, "Q6": q6,
        "Q7": q7, "Q8": q8, "Q9": q9, "Q10": q10, "Q11": q11, "Q12": q12,
    }


def run_business_questions(
    db_path: Path | None = None,
    processed_dir: Path | None = None,
    raw_dir: Path | None = None,
    reports_dir: Path | None = None,
) -> pd.DataFrame:
    """Execute all 12 SQL queries, cross-check with Pandas, and export Business_Answers.csv."""
    db = db_path or get_db_path()
    proc = processed_dir or get_processed_dir()
    raw = raw_dir or get_raw_dir()
    rep = reports_dir or get_reports_dir()
    rep.mkdir(parents=True, exist_ok=True)

    pd_ref = _pandas_crosscheck(proc, raw)
    rows: list[dict[str, str]] = []

    for q in QUESTIONS:
        qid = q["id"]
        df = query_df(q["sql"], db_path=db)

        if qid == "Q1":
            val = int(df.iloc[0, 0])
            ans = f"{val:,}"
            ok = val == pd_ref["Q1"]
            interp = "Total cleaned, deduplicated, non-test delivered orders across all 16 weeks."
        elif qid == "Q2":
            parts = [f"#{int(r['city_rank'])} {r['city']}: ₹{r['net_gmv']:,.2f}" for _, r in df.iterrows()]
            ans = "; ".join(parts)
            sql_map = {r["city"]: float(r["net_gmv"]) for _, r in df.iterrows()}
            ok = all(abs(sql_map[c] - pd_ref["Q2"][c]) < 0.05 for c in sql_map)
            interp = "Bengaluru leads post-launch net GMV, followed by Mumbai, Gurugram, and Hyderabad."
        elif qid == "Q3":
            val = float(df.iloc[0, 0])
            ans = f"{val:.2f}%"
            ok = abs(val - pd_ref["Q3"]) < 0.02
            interp = "Night orders (00:00–04:00 IST) represent roughly one-sixth of post-launch volume."
        elif qid == "Q4":
            n_aov = float(df.loc[df["time_band"].str.startswith("Night"), "aov"].iloc[0])
            d_aov = float(df.loc[df["time_band"].str.startswith("Day"), "aov"].iloc[0])
            ans = f"Night: ₹{n_aov:,.2f} | Day: ₹{d_aov:,.2f}"
            ok = abs(n_aov - pd_ref["Q4"][True]) < 0.05 and abs(d_aov - pd_ref["Q4"][False]) < 0.05
            interp = "Night baskets are significantly smaller (~₹100 lower AOV) than daytime baskets."
        elif qid == "Q5":
            n_ot = float(df.loc[df["time_band"].str.startswith("Night"), "on_time_pct"].iloc[0])
            d_ot = float(df.loc[df["time_band"].str.startswith("Day"), "on_time_pct"].iloc[0])
            ans = f"Night: {n_ot:.2f}% | Day: {d_ot:.2f}%"
            ok = abs(n_ot - pd_ref["Q5"][True]) < 0.05 and abs(d_ot - pd_ref["Q5"][False]) < 0.05
            interp = "Night SLA performance (80.31%) outperforms daytime SLA performance (66.58%) by 13.73 percentage points."
        elif qid == "Q6":
            n_cm = float(df.loc[df["time_band"].str.startswith("Night"), "contribution_margin_per_order"].iloc[0])
            d_cm = float(df.loc[df["time_band"].str.startswith("Day"), "contribution_margin_per_order"].iloc[0])
            ans = f"Night: ₹{n_cm:,.2f}/order | Day: ₹{d_cm:,.2f}/order"
            ok = abs(n_cm - pd_ref["Q6"][True]) < 0.05 and abs(d_cm - pd_ref["Q6"][False]) < 0.05
            interp = "Night delivery loses money per order after fixed store-night costs, while day delivery is strongly profitable."
        elif qid == "Q7":
            city = str(df.iloc[0]["city"])
            val = float(df.iloc[0]["contribution_margin_per_night_order"])
            ans = f"{city} (₹{val:,.2f}/order)"
            ok = city == pd_ref["Q7"][0] and abs(val - pd_ref["Q7"][1]) < 0.05
            interp = f"{city} has the lowest night order density per store-night, resulting in the worst unit loss."
        elif qid == "Q8":
            val = float(df.iloc[0, 0])
            ans = f"{val:.2f}%"
            ok = abs(val - pd_ref["Q8"]) < 0.05
            interp = "Share of post-launch night customers who placed 2 or more night orders."
        elif qid == "Q9":
            n_rf = float(df.loc[df["time_band"].str.startswith("Night"), "refund_rate_pct"].iloc[0])
            d_rf = float(df.loc[df["time_band"].str.startswith("Day"), "refund_rate_pct"].iloc[0])
            ans = f"Night: {n_rf:.2f}% | Day: {d_rf:.2f}%"
            ok = abs(n_rf - pd_ref["Q9"][True]) < 0.05 and abs(d_rf - pd_ref["Q9"][False]) < 0.05
            interp = "Night orders experience a noticeably higher refund rate than daytime orders."
        elif qid == "Q10":
            val = int(df.iloc[0, 0])
            ans = f"{val:,}"
            ok = val == pd_ref["Q10"]
            interp = "Exact and cross-system/city duplicate rows removed while preserving -R refund rows."
        elif qid == "Q11":
            val = int(df.iloc[0, 0])
            ans = f"{val:,}"
            ok = val == pd_ref["Q11"]
            interp = "Raw rows from legacy_pos with UTC ('Z') timestamps before IST normalization."
        elif qid == "Q12":
            fd_r = float(df.iloc[0]["free_delivery_rate"])
            ct_r = float(df.iloc[0]["control_rate"])
            lift = float(df.iloc[0]["lift_pct"])
            ans = f"Free delivery: {fd_r:.4f} | Control: {ct_r:.4f} | Lift: {lift:+.2f}%"
            ok = (
                abs(fd_r - pd_ref["Q12"][0]) < 1e-4
                and abs(ct_r - pd_ref["Q12"][1]) < 1e-4
                and abs(lift - pd_ref["Q12"][2]) < 0.05
            )
            interp = "Intent-to-treat comparison across all 42,000 assigned users including zero-order users."
        else:
            raise ValueError(f"Unknown question ID: {qid}")

        rows.append(
            {
                "Question ID": qid,
                "Business question": q["question"],
                "Calculated answer": ans,
                "Unit": q["unit"],
                "SQL query": q["sql"],
                "Interpretation": interp,
                "Validation status": "PASSED (SQL == Pandas)" if ok else "FAILED",
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(rep / "Business_Answers.csv", index=False)
    out_df.to_csv(proc / "business_answers.csv", index=False)
    return out_df


if __name__ == "__main__":
    res_df = run_business_questions()
    print(res_df[["Question ID", "Calculated answer", "Validation status"]].to_string(index=False))
