"""M4: Randomized Free-Delivery Experiment Analysis (ITT, Randomization, Bootstrap, Novelty)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest, proportion_confint

from src.database import get_db_path, query_df
from src.download_data import get_processed_dir, get_reports_dir

RANDOM_SEED = 42
N_BOOTSTRAP = 2000


def _smd(x_treat: np.ndarray, x_ctrl: np.ndarray) -> float:
    m1, m0 = np.mean(x_treat), np.mean(x_ctrl)
    s1, s0 = np.std(x_treat, ddof=1), np.std(x_ctrl, ddof=1)
    pooled = np.sqrt((s1**2 + s0**2) / 2.0)
    return float((m1 - m0) / pooled) if pooled > 0 else 0.0


def _bootstrap_diff_ci(
    treat_vals: np.ndarray,
    ctrl_vals: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> tuple[float, float, float, float]:
    """Customer-level bootstrap for difference in means (treat - ctrl) and relative lift %."""
    rng = np.random.default_rng(seed)
    n_t = len(treat_vals)
    n_c = len(ctrl_vals)

    # Vectorized bootstrap in chunks for speed & low memory
    diffs = np.empty(n_boot, dtype=np.float64)
    lifts = np.empty(n_boot, dtype=np.float64)
    chunk = 250
    for start in range(0, n_boot, chunk):
        end = min(start + chunk, n_boot)
        k = end - start
        idx_t = rng.integers(0, n_t, size=(k, n_t))
        idx_c = rng.integers(0, n_c, size=(k, n_c))
        m_t = treat_vals[idx_t].mean(axis=1)
        m_c = ctrl_vals[idx_c].mean(axis=1)
        diffs[start:end] = m_t - m_c
        lifts[start:end] = np.divide(
            (m_t - m_c) * 100.0,
            m_c,
            out=np.full_like(m_c, np.nan),
            where=m_c != 0,
        )

    ci_low, ci_high = np.percentile(diffs, [2.5, 97.5])
    # Two-sided bootstrap p-value
    obs_diff = float(np.mean(treat_vals) - np.mean(ctrl_vals))
    centered = diffs - np.mean(diffs)
    p_boot = float(np.mean(np.abs(centered) >= abs(obs_diff)))
    return float(obs_diff), float(ci_low), float(ci_high), p_boot


def run_experiment_analysis(
    db_path: Path | None = None,
    processed_dir: Path | None = None,
    reports_dir: Path | None = None,
) -> dict[str, Any]:
    """Run full M4 ITT experiment analysis and export Experiment_Results.csv."""
    db = db_path or get_db_path()
    proc = processed_dir or get_processed_dir()
    rep = reports_dir or get_reports_dir()
    rep.mkdir(parents=True, exist_ok=True)

    # Customer-level universe (all 42,000 assigned customers)
    cust_exp = query_df(
        """
        SELECT
            e.customer_id,
            e.experiment_group,
            e.assigned_at,
            c.city,
            CAST(c.signup_date AS DATE) AS signup_date
        FROM experiment_assignment e
        JOIN customers c ON e.customer_id = c.customer_id
        """,
        db_path=db,
    )
    orders_ue = query_df(
        """
        SELECT
            order_id,
            customer_id,
            experiment_group,
            is_post_launch,
            is_night,
            week_num,
            gmv,
            net_gmv,
            refund_amount,
            discount,
            delivery_fee,
            net_revenue,
            variable_contribution,
            allocated_store_cost,
            contribution_after_allocated_store_cost
        FROM order_unit_economics
        """,
        db_path=db,
    )

    # 1. Randomization & SRM checks
    n_fd = int((cust_exp["experiment_group"] == "free_delivery").sum())
    n_ct = int((cust_exp["experiment_group"] == "control").sum())
    n_tot = n_fd + n_ct
    srm_chi2, srm_p = stats.chisquare([n_fd, n_ct], f_exp=[n_tot / 2.0, n_tot / 2.0])

    city_ct = pd.crosstab(cust_exp["experiment_group"], cust_exp["city"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    min_signup = cust_exp["signup_date"].min()
    cust_exp["signup_days"] = (pd.to_datetime(cust_exp["signup_date"]) - pd.to_datetime(min_signup)).dt.days
    fd_signup = cust_exp.loc[cust_exp["experiment_group"] == "free_delivery", "signup_days"].to_numpy()
    ct_signup = cust_exp.loc[cust_exp["experiment_group"] == "control", "signup_days"].to_numpy()
    _, signup_p = stats.ttest_ind(fd_signup, ct_signup, equal_var=False)

    # Pre-launch behavior per assigned customer
    pre_orders = orders_ue.loc[~orders_ue["is_post_launch"]]
    pre_cust = (
        pre_orders.groupby("customer_id", as_index=False)
        .agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum"))
    )
    cust_base = cust_exp.merge(pre_cust, on="customer_id", how="left")
    cust_base["pre_orders"] = cust_base["pre_orders"].fillna(0.0)
    cust_base["pre_gmv"] = cust_base["pre_gmv"].fillna(0.0)

    fd_pre_ord = cust_base.loc[cust_base["experiment_group"] == "free_delivery", "pre_orders"].to_numpy()
    ct_pre_ord = cust_base.loc[cust_base["experiment_group"] == "control", "pre_orders"].to_numpy()
    _, pre_ord_p = stats.ttest_ind(fd_pre_ord, ct_pre_ord, equal_var=False)

    fd_pre_gmv = cust_base.loc[cust_base["experiment_group"] == "free_delivery", "pre_gmv"].to_numpy()
    ct_pre_gmv = cust_base.loc[cust_base["experiment_group"] == "control", "pre_gmv"].to_numpy()
    _, pre_gmv_p = stats.ttest_ind(fd_pre_gmv, ct_pre_gmv, equal_var=False)

    randomization = {
        "total_assigned_users": n_tot,
        "unique_customers": int(cust_exp["customer_id"].nunique()),
        "free_delivery_users": n_fd,
        "control_users": n_ct,
        "srm_chi2": round(float(srm_chi2), 4),
        "srm_p_value": round(float(srm_p), 4),
        "srm_passed": bool(srm_p >= 0.05),
        "city_chi2_p_value": round(float(city_p), 4),
        "signup_days_smd": round(_smd(fd_signup, ct_signup), 4),
        "signup_days_p_value": round(float(signup_p), 4),
        "pre_launch_orders_smd": round(_smd(fd_pre_ord, ct_pre_ord), 4),
        "pre_launch_orders_p_value": round(float(pre_ord_p), 4),
        "pre_launch_gmv_smd": round(_smd(fd_pre_gmv, ct_pre_gmv), 4),
        "pre_launch_gmv_p_value": round(float(pre_gmv_p), 4),
        "city_distribution": city_ct.to_dict(),
    }

    # 2. Compliance check on post-launch night orders
    post_night = orders_ue.loc[orders_ue["is_post_launch"] & orders_ue["is_night"]].copy()
    post_day = orders_ue.loc[orders_ue["is_post_launch"] & (~orders_ue["is_night"])].copy()

    compliance = (
        post_night.groupby("experiment_group")
        .agg(
            night_orders=("order_id", "count"),
            zero_fee_orders=("delivery_fee", lambda s: int((s == 0).sum())),
            avg_delivery_fee=("delivery_fee", "mean"),
        )
        .reset_index()
    )
    compliance["zero_fee_pct"] = (compliance["zero_fee_orders"] / compliance["night_orders"] * 100.0).round(2)
    compliance["avg_delivery_fee"] = compliance["avg_delivery_fee"].round(2)

    # 3. Customer-level post-launch aggregation (including 0-order users)
    cust_night = (
        post_night.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_refund=("refund_amount", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_net_revenue=("net_revenue", "sum"),
            night_var_contrib=("variable_contribution", "sum"),
            night_alloc_store=("allocated_store_cost", "sum"),
            night_contrib_after_alloc=("contribution_after_allocated_store_cost", "sum"),
        )
    )
    cust_day = (
        post_day.groupby("customer_id", as_index=False)
        .agg(day_orders=("order_id", "count"))
    )

    cust_all = cust_exp.merge(cust_night, on="customer_id", how="left").merge(cust_day, on="customer_id", how="left")
    fill_cols = [
        "night_orders", "night_gmv", "night_net_gmv", "night_refund",
        "night_delivery_fee", "night_net_revenue", "night_var_contrib",
        "night_alloc_store", "night_contrib_after_alloc", "day_orders",
    ]
    cust_all[fill_cols] = cust_all[fill_cols].fillna(0.0)
    cust_all["converted_night"] = (cust_all["night_orders"] >= 1).astype(int)
    cust_all["repeat_night"] = (cust_all["night_orders"] >= 2).astype(int)

    fd = cust_all.loc[cust_all["experiment_group"] == "free_delivery"]
    ct = cust_all.loc[cust_all["experiment_group"] == "control"]

    # Group summary metrics
    group_metrics = []
    for grp_name, gdf, odf in [
        ("free_delivery", fd, post_night.loc[post_night["experiment_group"] == "free_delivery"]),
        ("control", ct, post_night.loc[post_night["experiment_group"] == "control"]),
    ]:
        n_users = int(len(gdf))
        conv_users = int(gdf["converted_night"].sum())
        rep_users = int(gdf["repeat_night"].sum())
        n_ord = int(gdf["night_orders"].sum())
        gross_gmv = float(gdf["night_gmv"].sum())
        net_gmv = float(gdf["night_net_gmv"].sum())
        deliv_fee = float(gdf["night_delivery_fee"].sum())
        var_contrib = float(gdf["night_var_contrib"].sum())
        alloc_store = float(gdf["night_alloc_store"].sum())
        contrib_alloc = float(gdf["night_contrib_after_alloc"].sum())
        refunds = float(gdf["night_refund"].sum())
        day_ord = int(gdf["day_orders"].sum())

        group_metrics.append(
            {
                "experiment_group": grp_name,
                "assigned_users": n_users,
                "converted_users": conv_users,
                "night_conversion_rate_pct": round(conv_users / n_users * 100.0, 2),
                "night_orders": n_ord,
                "night_orders_per_assigned_user": round(n_ord / n_users, 4),
                "night_orders_per_converted_user": round(n_ord / conv_users, 4) if conv_users else 0.0,
                "aov_inr": round(gross_gmv / n_ord, 2) if n_ord else 0.0,
                "gross_gmv_inr": round(gross_gmv, 2),
                "net_gmv_inr": round(net_gmv, 2),
                "delivery_fee_revenue_inr": round(deliv_fee, 2),
                "variable_contribution_inr": round(var_contrib, 2),
                "variable_contribution_per_assigned_user_inr": round(var_contrib / n_users, 2),
                "variable_contribution_per_order_inr": round(var_contrib / n_ord, 2) if n_ord else 0.0,
                "pro_rata_allocated_store_cost_inr": round(alloc_store, 2),
                "contribution_margin_per_order_pro_rata_inr": round(contrib_alloc / n_ord, 2) if n_ord else 0.0,
                "refund_rate_pct": round(refunds / gross_gmv * 100.0, 2) if gross_gmv else 0.0,
                "repeat_rate_among_converted_pct": round(rep_users / conv_users * 100.0, 2) if conv_users else 0.0,
                "day_orders_per_assigned_user": round(day_ord / n_users, 4),
            }
        )

    # 4. Statistical tests
    # Two-proportion z-test for conversion
    conv_counts = np.array([int(fd["converted_night"].sum()), int(ct["converted_night"].sum())])
    conv_nobs = np.array([len(fd), len(ct)])
    conv_z, conv_p = proportions_ztest(conv_counts, conv_nobs)
    p_fd = conv_counts[0] / conv_nobs[0]
    p_ct = conv_counts[1] / conv_nobs[1]
    se_diff = np.sqrt(p_fd * (1 - p_fd) / conv_nobs[0] + p_ct * (1 - p_ct) / conv_nobs[1])
    conv_diff = p_fd - p_ct
    conv_ci = (conv_diff - 1.96 * se_diff, conv_diff + 1.96 * se_diff)

    # Customer-level bootstrap + Welch t-test for orders/user, var_contrib/user, day_orders/user
    ord_diff, ord_ci_l, ord_ci_h, ord_p_boot = _bootstrap_diff_ci(
        fd["night_orders"].to_numpy(), ct["night_orders"].to_numpy()
    )
    _, ord_p_welch = stats.ttest_ind(fd["night_orders"], ct["night_orders"], equal_var=False)

    vc_diff, vc_ci_l, vc_ci_h, vc_p_boot = _bootstrap_diff_ci(
        fd["night_var_contrib"].to_numpy(), ct["night_var_contrib"].to_numpy()
    )
    _, vc_p_welch = stats.ttest_ind(fd["night_var_contrib"], ct["night_var_contrib"], equal_var=False)

    day_diff, day_ci_l, day_ci_h, day_p_boot = _bootstrap_diff_ci(
        fd["day_orders"].to_numpy(), ct["day_orders"].to_numpy()
    )
    _, day_p_welch = stats.ttest_ind(fd["day_orders"], ct["day_orders"], equal_var=False)

    # Customer-level mean AOV among converted users (avoids treating orders as independent)
    fd_conv = fd.loc[fd["night_orders"] > 0]
    ct_conv = ct.loc[ct["night_orders"] > 0]
    fd_cust_aov = (fd_conv["night_gmv"] / fd_conv["night_orders"]).to_numpy()
    ct_cust_aov = (ct_conv["night_gmv"] / ct_conv["night_orders"]).to_numpy()
    aov_diff, aov_ci_l, aov_ci_h, aov_p_boot = _bootstrap_diff_ci(fd_cust_aov, ct_cust_aov)
    _, aov_p_welch = stats.ttest_ind(fd_cust_aov, ct_cust_aov, equal_var=False)

    stat_tests = [
        {
            "metric": "Night Conversion Rate (%)",
            "free_delivery": round(p_fd * 100.0, 2),
            "control": round(p_ct * 100.0, 2),
            "abs_diff": round(conv_diff * 100.0, 2),
            "rel_lift_pct": round((p_fd / p_ct - 1.0) * 100.0, 2),
            "ci_95_low": round(conv_ci[0] * 100.0, 2),
            "ci_95_high": round(conv_ci[1] * 100.0, 2),
            "p_value": float(conv_p),
            "test_method": "Two-proportion z-test",
            "significant_at_0_05": bool(conv_p < 0.05),
        },
        {
            "metric": "Night Orders per Assigned User",
            "free_delivery": round(float(fd["night_orders"].mean()), 4),
            "control": round(float(ct["night_orders"].mean()), 4),
            "abs_diff": round(ord_diff, 4),
            "rel_lift_pct": round((float(fd["night_orders"].mean()) / float(ct["night_orders"].mean()) - 1.0) * 100.0, 2),
            "ci_95_low": round(ord_ci_l, 4),
            "ci_95_high": round(ord_ci_h, 4),
            "p_value": float(ord_p_welch),
            "test_method": "Customer-level Bootstrap (n=2000) & Welch t-test",
            "significant_at_0_05": bool(ord_p_welch < 0.05),
        },
        {
            "metric": "Variable Contribution per Assigned User (INR)",
            "free_delivery": round(float(fd["night_var_contrib"].mean()), 2),
            "control": round(float(ct["night_var_contrib"].mean()), 2),
            "abs_diff": round(vc_diff, 2),
            "rel_lift_pct": round((float(fd["night_var_contrib"].mean()) / float(ct["night_var_contrib"].mean()) - 1.0) * 100.0, 2),
            "ci_95_low": round(vc_ci_l, 2),
            "ci_95_high": round(vc_ci_h, 2),
            "p_value": float(vc_p_welch),
            "test_method": "Customer-level Bootstrap (n=2000) & Welch t-test",
            "significant_at_0_05": bool(vc_p_welch < 0.05),
        },
        {
            "metric": "Customer-Level Night AOV (INR, converted)",
            "free_delivery": round(float(np.mean(fd_cust_aov)), 2),
            "control": round(float(np.mean(ct_cust_aov)), 2),
            "abs_diff": round(aov_diff, 2),
            "rel_lift_pct": round((float(np.mean(fd_cust_aov)) / float(np.mean(ct_cust_aov)) - 1.0) * 100.0, 2),
            "ci_95_low": round(aov_ci_l, 2),
            "ci_95_high": round(aov_ci_h, 2),
            "p_value": float(aov_p_welch),
            "test_method": "Customer-level Bootstrap (n=2000) & Welch t-test",
            "significant_at_0_05": bool(aov_p_welch < 0.05),
        },
        {
            "metric": "Post-Launch Day Orders per Assigned User",
            "free_delivery": round(float(fd["day_orders"].mean()), 4),
            "control": round(float(ct["day_orders"].mean()), 4),
            "abs_diff": round(day_diff, 4),
            "rel_lift_pct": round((float(fd["day_orders"].mean()) / float(ct["day_orders"].mean()) - 1.0) * 100.0, 2),
            "ci_95_low": round(day_ci_l, 4),
            "ci_95_high": round(day_ci_h, 4),
            "p_value": float(day_p_welch),
            "test_method": "Customer-level Bootstrap (n=2000) & Welch t-test",
            "significant_at_0_05": bool(day_p_welch < 0.05),
        },
    ]

    # 5. Weekly novelty effect (weeks 9..16 -> post_launch_week 1..8)
    weekly_rows = []
    for wk in sorted(post_night["week_num"].unique()):
        wk_ord = post_night.loc[post_night["week_num"] == wk]
        row: dict[str, Any] = {"week_num": int(wk), "post_launch_week": int(wk - 8)}
        for grp, n_u in [("free_delivery", n_fd), ("control", n_ct)]:
            g = wk_ord.loc[wk_ord["experiment_group"] == grp]
            conv_u = g["customer_id"].nunique()
            n_o = len(g)
            row[f"{grp}_conv_pct"] = round(conv_u / n_u * 100.0, 2)
            row[f"{grp}_orders_per_user"] = round(n_o / n_u, 4)
            row[f"{grp}_aov"] = round(float(g["gmv"].mean()), 2) if n_o else 0.0
            row[f"{grp}_var_contrib_per_user"] = round(float(g["variable_contribution"].sum()) / n_u, 2)
        row["lift_orders_pct"] = round(
            (row["free_delivery_orders_per_user"] / row["control_orders_per_user"] - 1.0) * 100.0, 2
        ) if row["control_orders_per_user"] > 0 else 0.0
        row["lift_conv_pct"] = round(
            (row["free_delivery_conv_pct"] / row["control_conv_pct"] - 1.0) * 100.0, 2
        ) if row["control_conv_pct"] > 0 else 0.0
        weekly_rows.append(row)

    weekly_df = pd.DataFrame(weekly_rows)
    early_lift = float(weekly_df.loc[weekly_df["post_launch_week"] <= 4, "lift_orders_pct"].mean())
    late_lift = float(weekly_df.loc[weekly_df["post_launch_week"] >= 5, "lift_orders_pct"].mean())

    # Export CSVs
    pd.DataFrame(stat_tests).to_csv(rep / "Experiment_Results.csv", index=False)
    pd.DataFrame(group_metrics).to_csv(proc / "experiment_group_metrics.csv", index=False)
    weekly_df.to_csv(proc / "experiment_weekly_novelty.csv", index=False)

    summary = {
        "randomization": randomization,
        "compliance": compliance.to_dict(orient="records"),
        "group_metrics": group_metrics,
        "statistical_tests": stat_tests,
        "weekly_novelty": weekly_rows,
        "early_vs_late": {
            "early_weeks_1_4_avg_lift_pct": round(early_lift, 2),
            "late_weeks_5_8_avg_lift_pct": round(late_lift, 2),
            "lift_change_pp": round(late_lift - early_lift, 2),
        },
    }
    with open(proc / "experiment_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    return summary


if __name__ == "__main__":
    res = run_experiment_analysis()
    print("=== Randomization ===")
    print(json.dumps(res["randomization"], indent=2, default=str))
    print("\n=== Statistical Tests ===")
    print(pd.DataFrame(res["statistical_tests"])[["metric", "free_delivery", "control", "rel_lift_pct", "p_value", "significant_at_0_05"]].to_string(index=False))
    print("\n=== Weekly Novelty ===")
    print(pd.DataFrame(res["weekly_novelty"])[["post_launch_week", "free_delivery_orders_per_user", "control_orders_per_user", "lift_orders_pct", "free_delivery_var_contrib_per_user", "control_var_contrib_per_user"]].to_string(index=False))
