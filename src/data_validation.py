"""Data validation and financial reconciliation checks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.download_data import get_processed_dir


def validate_cleaned_data(processed_dir: Path | None = None) -> dict[str, Any]:
    """Run integrity and reconciliation checks on cleaned datasets."""
    proc = processed_dir or get_processed_dir()
    orders = pd.read_parquet(proc / "cleaned_orders.parquet")
    refunds = pd.read_parquet(proc / "refunds.parquet")
    customers = pd.read_parquet(proc / "customers.parquet")
    stores = pd.read_parquet(proc / "stores.parquet")
    riders = pd.read_parquet(proc / "riders.parquet")
    experiment = pd.read_parquet(proc / "experiment_assignment.parquet")

    gross_gmv = float(orders["gmv"].sum())
    total_refunds = float(refunds["refund_amount"].sum())
    net_gmv = float(orders["net_gmv"].sum())

    night_orders = int(orders["is_night"].sum())
    day_orders = int((~orders["is_night"]).sum())

    group_counts = experiment["experiment_group"].value_counts().to_dict()
    total_assigned = int(len(experiment))

    checks = {
        "unique_delivered_order_id": bool(orders["order_id"].is_unique),
        "no_test_orders_in_delivered": bool((~orders["is_test"]).all()),
        "only_delivered_status": bool((orders["status"] == "DELIVERED").all()),
        "valid_cities_only": bool(set(orders["city"].unique()).issubset(set(stores["city"].unique()))),
        "fk_customer_ok": bool(orders["customer_id"].isin(customers["customer_id"]).all()),
        "fk_store_ok": bool(orders["store_id"].isin(stores["store_id"]).all()),
        "fk_rider_ok": bool(orders["rider_id"].isin(riders["rider_id"]).all()),
        "gross_minus_refunds_eq_net": abs((gross_gmv - total_refunds) - net_gmv) < 1e-2,
        "night_plus_day_eq_total": (night_orders + day_orders) == len(orders),
        "experiment_groups_sum_to_total": sum(group_counts.values()) == total_assigned,
        "unique_experiment_assignment": bool(experiment["customer_id"].is_unique),
    }

    all_passed = all(checks.values())
    return {
        "all_passed": all_passed,
        "checks": checks,
        "metrics": {
            "delivered_orders": int(len(orders)),
            "gross_gmv": round(gross_gmv, 2),
            "total_refunds": round(total_refunds, 2),
            "net_gmv": round(net_gmv, 2),
            "night_orders": night_orders,
            "day_orders": day_orders,
            "total_assigned_users": total_assigned,
        },
    }


if __name__ == "__main__":
    result = validate_cleaned_data()
    print(json.dumps(result, indent=2))
