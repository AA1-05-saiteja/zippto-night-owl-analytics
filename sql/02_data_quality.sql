-- 02_data_quality.sql
-- Data quality verification queries on raw and cleaned tables.

-- 1. Check duplicate order_ids in raw_orders
SELECT
    COUNT(*) AS total_raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- 2. Verify zero test orders and zero null delivered_minutes in cleaned_orders
SELECT
    SUM(CASE WHEN is_test THEN 1 ELSE 0 END) AS test_orders_remaining,
    SUM(CASE WHEN delivered_minutes IS NULL THEN 1 ELSE 0 END) AS null_delivered_minutes,
    SUM(CASE WHEN status != 'DELIVERED' THEN 1 ELSE 0 END) AS non_delivered_rows
FROM cleaned_orders;

-- 3. Verify refund linkage and reconciliation
SELECT
    COUNT(*) AS refund_rows,
    ROUND(SUM(refund_amount), 2) AS total_refund_inr,
    SUM(CASE WHEN orig_created_at_ist IS NULL THEN 1 ELSE 0 END) AS unmatched_refunds
FROM refunds;

-- 4. Financial reconciliation: Gross GMV - Refunds = Net GMV
SELECT
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS total_refunds,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    ROUND(SUM(gmv) - SUM(refund_amount) - SUM(net_gmv), 4) AS reconciliation_diff
FROM cleaned_orders;
