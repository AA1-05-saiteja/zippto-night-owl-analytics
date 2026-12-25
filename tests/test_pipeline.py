"""Comprehensive automated test suite for Zippto Night Owl Analytics."""

from __future__ import annotations

import pandas as pd
import pytest

from src.ai_analyst import answer_question_deterministic, execute_safe_sql, validate_sql
from src.business_questions import run_business_questions
from src.data_cleaning import (
    add_time_features,
    normalize_city,
    normalize_timestamps_to_ist,
)
from src.data_validation import validate_cleaned_data
from src.download_data import get_processed_dir
from src.experiment_analysis import _bootstrap_diff_ci
from src.forecasting import run_demand_forecast
from src.unit_economics import compute_unit_economics


def test_city_normalization():
    valid = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    s = pd.Series(["Bengaluru", "bengaluru ", "Bangalore", "BLR", "Bombay", "mumbai", "Gurgaon", "Hyd"])
    out = normalize_city(s, valid)
    assert list(out) == ["Bengaluru", "Bengaluru", "Bengaluru", "Bengaluru", "Mumbai", "Mumbai", "Gurugram", "Hyderabad"]


def test_utc_to_ist_and_boundaries():
    df = pd.DataFrame(
        {
            "created_at": [
                "2026-09-27T18:30:00Z",  # 2026-09-28 00:00:00 IST -> Post-launch, Night (hour 0)
                "2026-09-27T18:29:59Z",  # 2026-09-27 23:59:59 IST -> Pre-launch, Day (hour 23)
                "2026-09-28 03:59:59",   # IST -> Post-launch, Night (hour 3)
                "2026-09-28 04:00:00",   # IST -> Post-launch, Day (hour 4)
            ],
            "source_system": ["legacy_pos", "legacy_pos", "app", "app"],
        }
    )
    tz_df, utc_cnt = normalize_timestamps_to_ist(df)
    assert utc_cnt == 2
    feat = add_time_features(tz_df)
    assert list(feat["is_post_launch"]) == [True, False, True, True]
    assert list(feat["is_night"]) == [True, False, True, False]
    assert list(feat["order_hour"]) == [0, 23, 3, 4]


def test_cleaned_data_and_reconciliations():
    res = validate_cleaned_data()
    assert res["all_passed"] is True
    for k, v in res["checks"].items():
        assert v is True, f"Check failed: {k}"


def test_duplicate_removal_and_refund_preservation():
    proc = get_processed_dir()
    orders = pd.read_parquet(proc / "cleaned_orders.parquet")
    refunds = pd.read_parquet(proc / "refunds.parquet")
    assert orders["order_id"].is_unique
    assert len(refunds) == 10005
    assert (refunds["refund_amount"] > 0).all()
    assert refunds["orig_order_id"].isin(orders["order_id"]).all()


def test_unit_economics_and_store_night_ledger():
    ue = compute_unit_economics()
    ls = ue["ledger_summary"]
    assert ls["total_store_nights"] == 896
    assert abs((ls["allocated_store_cost"] + ls["unallocated_store_cost"]) - ls["complete_store_cost"]) < 1e-2
    assert abs(ls["complete_store_cost"] - (896 * 2300.0)) < 1e-2


def test_business_questions_sql_vs_pandas():
    df = run_business_questions()
    assert len(df) == 12
    assert (df["Validation status"] == "PASSED (SQL == Pandas)").all()


def test_customer_bootstrap_reproducibility():
    import numpy as np

    a = np.array([0.0, 1.0, 2.0, 0.0, 1.0])
    b = np.array([0.0, 0.0, 1.0, 0.0, 0.0])
    r1 = _bootstrap_diff_ci(a, b, n_boot=200, seed=42)
    r2 = _bootstrap_diff_ci(a, b, n_boot=200, seed=42)
    assert r1 == r2


def test_forecast_validation():
    fc = run_demand_forecast()
    assert fc["overall"]["best_model"] in fc["overall"]["model_scores"]
    assert len(fc["overall"]["forecast"]) == 28


def test_ai_query_safety():
    for bad in [
        "DROP TABLE cleaned_orders",
        "DELETE FROM cleaned_orders",
        "SELECT * FROM read_csv('orders.csv')",
        "SELECT 1; SELECT 2",
    ]:
        ok, _ = validate_sql(bad)
        assert ok is False

    with pytest.raises(ValueError):
        execute_safe_sql("SELECT customer_id FROM cleaned_orders")

    res = answer_question_deterministic("Which city loses the most money at night?")
    assert "Hyderabad" in res["answer"]
    assert not res["result"].empty

    res_why = answer_question_deterministic("Why is night delivery losing money?")
    assert "48.71" in res_why["answer"] and not res_why["result"].empty

    res_ret = answer_question_deterministic("How does customer retention differ by city?")
    assert len(res_ret["result"]) == 4
