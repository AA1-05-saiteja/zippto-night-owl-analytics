-- 01_data_cleaning.sql
-- Reference SQL representation of the Zippto Night Owl M1 cleaning rules in DuckDB.

-- 1. Raw UTC row count (Q11)
SELECT
    COUNT(*) AS raw_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' OR RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) AS utc_raw_rows
FROM raw_orders;

-- 2. City normalization mapping verification
SELECT
    city_raw,
    city AS city_normalized,
    COUNT(*) AS delivered_rows
FROM cleaned_orders
GROUP BY 1, 2
ORDER BY 2, 3 DESC;

-- 3. Post-cleaning table row counts
SELECT 'cleaned_orders (DELIVERED)' AS table_name, COUNT(*) AS row_count FROM cleaned_orders
UNION ALL
SELECT 'refunds (REFUNDED)', COUNT(*) FROM refunds
UNION ALL
SELECT 'cancelled_orders (CANCELLED)', COUNT(*) FROM cancelled_orders;
