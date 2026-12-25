"""DuckDB database builder and read-only query helper."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Iterable

import duckdb
import pandas as pd

from src.download_data import get_processed_dir, get_raw_dir

LOGGER = logging.getLogger(__name__)


def get_db_path(processed_dir: Path | None = None) -> Path:
    return (processed_dir or get_processed_dir()) / "zippto.duckdb"


def build_duckdb(processed_dir: Path | None = None, raw_dir: Path | None = None) -> Path:
    """Create/refresh DuckDB database with raw, cleaned, and dimension tables."""
    proc = processed_dir or get_processed_dir()
    raw = raw_dir or get_raw_dir()
    db_path = get_db_path(proc)

    if db_path.exists():
        db_path.unlink()

    con = duckdb.connect(str(db_path))
    try:
        # Raw orders view/table for Q10/Q11 and audit verification
        raw_orders_csv = (raw / "orders.csv").as_posix()
        con.execute(f"CREATE TABLE raw_orders AS SELECT * FROM read_csv_auto('{raw_orders_csv}', header=true)")

        tables = [
            "cleaned_orders",
            "refunds",
            "refunds_agg",
            "cancelled_orders",
            "customers",
            "stores",
            "riders",
            "experiment_assignment",
            "cost_rider_by_hour",
        ]
        for t in tables:
            pq_path = (proc / f"{t}.parquet").as_posix()
            con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_parquet('{pq_path}')")

        # Load cost_sheet parameters as a 1-row SQL table
        with open(raw / "cost_sheet.json", "r", encoding="utf-8") as f:
            cs = json.load(f)
        con.execute(
            """
            CREATE TABLE cost_sheet AS
            SELECT
                ?::DOUBLE AS gross_margin_on_goods,
                ?::DOUBLE AS packaging_cost_per_order,
                ?::DOUBLE AS night_store_cost_per_store_per_night_inr
            """,
            [
                float(cs["gross_margin_on_goods"]),
                float(cs["packaging_cost_per_order"]),
                float(cs["night_store_cost_per_store_per_night_inr"]),
            ],
        )

        # Store-night calendar table (all 56 nights from 2026-09-28 to 2026-11-22 x 16 night-enabled stores)
        con.execute(
            """
            CREATE TABLE store_night_calendar AS
            WITH dates AS (
                SELECT CAST(d AS TIMESTAMP) AS night_date
                FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
            )
            SELECT
                d.night_date,
                s.store_id,
                s.city,
                cs.night_store_cost_per_store_per_night_inr AS store_night_cost
            FROM dates d
            CROSS JOIN stores s
            CROSS JOIN cost_sheet cs
            WHERE s.night_enabled = TRUE
            """
        )

        # Store-night fixed-cost ledger with order counts and allocated vs unallocated cost
        con.execute(
            """
            CREATE TABLE store_night_ledger AS
            WITH night_counts AS (
                SELECT
                    order_date AS night_date,
                    store_id,
                    COUNT(*) AS night_orders
                FROM cleaned_orders
                WHERE is_post_launch AND is_night
                GROUP BY 1, 2
            )
            SELECT
                c.night_date,
                c.store_id,
                c.city,
                c.store_night_cost,
                COALESCE(n.night_orders, 0) AS night_orders,
                CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN c.store_night_cost ELSE 0.0 END AS allocated_store_cost,
                CASE WHEN COALESCE(n.night_orders, 0) = 0 THEN c.store_night_cost ELSE 0.0 END AS unallocated_store_cost,
                CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN c.store_night_cost / n.night_orders ELSE 0.0 END AS store_cost_per_order
            FROM store_night_calendar c
            LEFT JOIN night_counts n
                ON c.night_date = n.night_date AND c.store_id = n.store_id
            """
        )

        # Order-level unit economics view (post-launch & pre-launch)
        con.execute(
            """
            CREATE TABLE order_unit_economics AS
            SELECT
                o.*,
                cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
                rc.rider_cost_per_order AS rider_cost,
                cs.packaging_cost_per_order AS packaging_cost,
                (cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
                    - rc.rider_cost_per_order
                    - cs.packaging_cost_per_order AS variable_contribution,
                COALESCE(l.store_cost_per_order, 0.0) AS allocated_store_cost,
                ((cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
                    - rc.rider_cost_per_order
                    - cs.packaging_cost_per_order)
                    - COALESCE(l.store_cost_per_order, 0.0) AS contribution_after_allocated_store_cost,
                -- Refund-adjusted sensitivity: reduce revenue by 22% of refunded GMV
                ((cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
                    - (cs.gross_margin_on_goods * o.refund_amount))
                    - rc.rider_cost_per_order
                    - cs.packaging_cost_per_order AS variable_contribution_refund_adj
            FROM cleaned_orders o
            CROSS JOIN cost_sheet cs
            JOIN cost_rider_by_hour rc ON o.order_hour = rc.hour
            LEFT JOIN store_night_ledger l
                ON o.is_post_launch AND o.is_night
                AND o.order_date = l.night_date
                AND o.store_id = l.store_id
            """
        )
    finally:
        con.close()

    LOGGER.info("DuckDB built successfully at %s", db_path)
    return db_path


def query_df(sql: str, db_path: Path | None = None, read_only: bool = True) -> pd.DataFrame:
    """Execute a SQL query against DuckDB and return a DataFrame."""
    path = db_path or get_db_path()
    con = duckdb.connect(str(path), read_only=read_only)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    p = build_duckdb()
    print(f"Built DuckDB at {p}")
