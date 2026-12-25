"""M2 Unit Economics calculations, store-night ledger, and sensitivity analysis."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.database import get_db_path, query_df
from src.download_data import get_processed_dir


def compute_unit_economics(db_path: Path | None = None) -> dict[str, Any]:
    """Compute post-launch unit economics using DuckDB and validate store-night ledger."""
    path = db_path or get_db_path()

    # 1. Store-night ledger reconciliation
    ledger_summary = query_df(
        """
        SELECT
            COUNT(*) AS total_store_nights,
            SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
            SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) AS active_store_nights,
            ROUND(SUM(store_night_cost), 2) AS complete_store_cost,
            ROUND(SUM(allocated_store_cost), 2) AS allocated_store_cost,
            ROUND(SUM(unallocated_store_cost), 2) AS unallocated_store_cost
        FROM store_night_ledger
        """,
        db_path=path,
    ).iloc[0].to_dict()

    # 2. Night vs Day summary (since launch: 2026-09-28 onwards)
    night_day_df = query_df(
        """
        WITH ord AS (
            SELECT
                is_night,
                time_band,
                COUNT(*) AS delivered_orders,
                SUM(gmv) AS gross_gmv,
                SUM(refund_amount) AS total_refunds,
                SUM(net_gmv) AS net_gmv,
                SUM(discount) AS total_discount,
                SUM(delivery_fee) AS total_delivery_fee,
                SUM(net_revenue) AS net_revenue,
                SUM(rider_cost) AS total_rider_cost,
                SUM(packaging_cost) AS total_packaging_cost,
                SUM(variable_contribution) AS variable_contribution,
                SUM(variable_contribution_refund_adj) AS variable_contribution_refund_adj
            FROM order_unit_economics
            WHERE is_post_launch
            GROUP BY 1, 2
        ),
        sc AS (
            SELECT TRUE AS is_night, SUM(store_night_cost) AS store_operating_cost
            FROM store_night_ledger
        )
        SELECT
            ord.is_night,
            ord.time_band,
            ord.delivered_orders,
            ROUND(ord.gross_gmv, 2) AS gross_gmv,
            ROUND(ord.total_refunds, 2) AS total_refunds,
            ROUND(ord.net_gmv, 2) AS net_gmv,
            ROUND(ord.total_discount, 2) AS total_discount,
            ROUND(ord.total_delivery_fee, 2) AS total_delivery_fee,
            ROUND(ord.net_revenue, 2) AS net_revenue,
            ROUND(ord.total_rider_cost, 2) AS total_rider_cost,
            ROUND(ord.total_packaging_cost, 2) AS total_packaging_cost,
            ROUND(COALESCE(sc.store_operating_cost, 0.0), 2) AS store_operating_cost,
            ROUND(ord.variable_contribution, 2) AS variable_contribution,
            ROUND(ord.variable_contribution - COALESCE(sc.store_operating_cost, 0.0), 2) AS total_contribution,
            ROUND((ord.variable_contribution - COALESCE(sc.store_operating_cost, 0.0)) / ord.delivered_orders, 2) AS contribution_margin_per_order,
            ROUND(ord.variable_contribution / ord.delivered_orders, 2) AS variable_contribution_per_order,
            ROUND((ord.variable_contribution_refund_adj - COALESCE(sc.store_operating_cost, 0.0)) / ord.delivered_orders, 2) AS refund_adj_margin_per_order,
            ROUND(ord.variable_contribution_refund_adj - COALESCE(sc.store_operating_cost, 0.0), 2) AS refund_adj_total_contribution
        FROM ord
        LEFT JOIN sc ON ord.is_night = sc.is_night
        ORDER BY ord.is_night DESC
        """,
        db_path=path,
    )

    # 3. City-level night profitability (post-launch, including zero-order store-nights)
    city_night_df = query_df(
        """
        WITH city_ord AS (
            SELECT
                city,
                COUNT(*) AS night_orders,
                SUM(gmv) AS gross_gmv,
                SUM(refund_amount) AS total_refunds,
                SUM(net_gmv) AS net_gmv,
                SUM(net_revenue) AS net_revenue,
                SUM(rider_cost) AS total_rider_cost,
                SUM(packaging_cost) AS total_packaging_cost,
                SUM(variable_contribution) AS variable_contribution,
                SUM(variable_contribution_refund_adj) AS variable_contribution_refund_adj,
                AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END) * 100.0 AS on_time_pct
            FROM order_unit_economics
            WHERE is_post_launch AND is_night
            GROUP BY 1
        ),
        city_store AS (
            SELECT
                city,
                COUNT(*) AS total_store_nights,
                SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
                SUM(store_night_cost) AS store_operating_cost,
                SUM(allocated_store_cost) AS allocated_store_cost,
                SUM(unallocated_store_cost) AS unallocated_store_cost
            FROM store_night_ledger
            GROUP BY 1
        )
        SELECT
            o.city,
            o.night_orders,
            ROUND(o.gross_gmv, 2) AS gross_gmv,
            ROUND(o.net_gmv, 2) AS net_gmv,
            ROUND(o.net_revenue, 2) AS net_revenue,
            ROUND(o.total_rider_cost, 2) AS total_rider_cost,
            ROUND(o.total_packaging_cost, 2) AS total_packaging_cost,
            ROUND(s.store_operating_cost, 2) AS store_operating_cost,
            s.total_store_nights,
            s.zero_order_store_nights,
            ROUND(o.variable_contribution, 2) AS variable_contribution,
            ROUND(o.variable_contribution / o.night_orders, 2) AS variable_contribution_per_order,
            ROUND(o.variable_contribution - s.store_operating_cost, 2) AS total_contribution,
            ROUND((o.variable_contribution - s.store_operating_cost) / o.night_orders, 2) AS contribution_margin_per_order,
            ROUND((o.variable_contribution_refund_adj - s.store_operating_cost) / o.night_orders, 2) AS refund_adj_margin_per_order,
            ROUND(o.on_time_pct, 2) AS on_time_pct,
            ROUND(o.total_refunds / o.gross_gmv * 100.0, 2) AS refund_rate_pct
        FROM city_ord o
        JOIN city_store s ON o.city = s.city
        ORDER BY contribution_margin_per_order DESC
        """,
        db_path=path,
    )
    city_night_df["profitability_rank"] = range(1, len(city_night_df) + 1)
    # Break-even night orders per store per night = 2300 / variable_contribution_per_order
    city_night_df["breakeven_orders_per_store_night"] = np.where(
        city_night_df["variable_contribution_per_order"] > 0,
        np.ceil(2300.0 / city_night_df["variable_contribution_per_order"]),
        np.inf,
    )
    city_night_df["actual_orders_per_store_night"] = (
        city_night_df["night_orders"] / city_night_df["total_store_nights"]
    ).round(2)

    # 4. Hourly unit economics (post-launch)
    hourly_df = query_df(
        """
        SELECT
            order_hour,
            is_night,
            COUNT(*) AS delivered_orders,
            ROUND(AVG(gmv), 2) AS aov,
            ROUND(SUM(net_revenue), 2) AS net_revenue,
            ROUND(SUM(rider_cost), 2) AS total_rider_cost,
            ROUND(SUM(packaging_cost), 2) AS total_packaging_cost,
            ROUND(SUM(variable_contribution), 2) AS variable_contribution,
            ROUND(AVG(variable_contribution), 2) AS variable_contribution_per_order,
            ROUND(SUM(allocated_store_cost), 2) AS allocated_store_cost_in_hour,
            ROUND(AVG(contribution_after_allocated_store_cost), 2) AS margin_after_allocated_store_cost_per_order
        FROM order_unit_economics
        WHERE is_post_launch
        GROUP BY 1, 2
        ORDER BY 1
        """,
        db_path=path,
    )

    # Overall night break-even calculation
    night_row = night_day_df.loc[night_day_df["is_night"]].iloc[0]
    var_cm_per_night_order = float(night_row["variable_contribution_per_order"])
    breakeven_orders_per_store_night = (
        float(np.ceil(2300.0 / var_cm_per_night_order))
        if var_cm_per_night_order > 0
        else float("inf")
    )
    actual_orders_per_store_night = float(
        night_row["delivered_orders"] / ledger_summary["total_store_nights"]
    )

    most_unprofitable_city = str(
        city_night_df.sort_values("contribution_margin_per_order", ascending=True).iloc[0]["city"]
    )

    # Waterfall data for night orders (since launch)
    waterfall = [
        {"step": "Net Revenue (22%*(GMV-Disc)+Fee)", "amount": float(night_row["net_revenue"])},
        {"step": "Rider Cost", "amount": -float(night_row["total_rider_cost"])},
        {"step": "Packaging Cost", "amount": -float(night_row["total_packaging_cost"])},
        {"step": "Night Store Cost (Allocated)", "amount": -float(ledger_summary["allocated_store_cost"])},
        {"step": "Night Store Cost (Zero-Order Nights)", "amount": -float(ledger_summary["unallocated_store_cost"])},
        {"step": "Total Night Contribution", "amount": float(night_row["total_contribution"])},
    ]

    return {
        "ledger_summary": ledger_summary,
        "night_day": night_day_df.to_dict(orient="records"),
        "city_night": city_night_df.to_dict(orient="records"),
        "hourly": hourly_df.to_dict(orient="records"),
        "breakeven_orders_per_store_night": breakeven_orders_per_store_night,
        "actual_orders_per_store_night": round(actual_orders_per_store_night, 2),
        "most_unprofitable_city": most_unprofitable_city,
        "waterfall_night": waterfall,
    }


if __name__ == "__main__":
    res = compute_unit_economics()
    print(json.dumps(res, indent=2, default=str))
