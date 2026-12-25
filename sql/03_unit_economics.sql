-- 03_unit_economics.sql
-- M2 Unit Economics: Night vs Day, City Ranking, Hourly Margin, and Store-Night Ledger Reconciliation.

-- 1. Store-night ledger reconciliation (allocated + unallocated = complete cost)
SELECT
    COUNT(*) AS total_store_nights,
    SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
    ROUND(SUM(allocated_store_cost), 2) AS allocated_store_cost,
    ROUND(SUM(unallocated_store_cost), 2) AS unallocated_store_cost,
    ROUND(SUM(store_night_cost), 2) AS complete_store_night_cost
FROM store_night_ledger;

-- 2. Night vs Day unit economics since launch
WITH ord AS (
    SELECT
        is_night,
        time_band,
        COUNT(*) AS delivered_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(variable_contribution) AS variable_contribution
    FROM order_unit_economics
    WHERE is_post_launch
    GROUP BY 1, 2
),
sc AS (
    SELECT TRUE AS is_night, SUM(store_night_cost) AS store_operating_cost
    FROM store_night_ledger
)
SELECT
    ord.time_band,
    ord.delivered_orders,
    ROUND(ord.net_revenue, 2) AS net_revenue,
    ROUND(ord.total_rider_cost, 2) AS total_rider_cost,
    ROUND(ord.total_packaging_cost, 2) AS total_packaging_cost,
    ROUND(COALESCE(sc.store_operating_cost, 0.0), 2) AS store_operating_cost,
    ROUND(ord.variable_contribution - COALESCE(sc.store_operating_cost, 0.0), 2) AS total_contribution,
    ROUND((ord.variable_contribution - COALESCE(sc.store_operating_cost, 0.0)) / ord.delivered_orders, 2) AS contribution_margin_per_order
FROM ord
LEFT JOIN sc ON ord.is_night = sc.is_night
ORDER BY ord.is_night DESC;

-- 3. City-level night profitability ranking (including zero-order store-nights)
WITH city_ord AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(variable_contribution) AS variable_contribution
    FROM order_unit_economics
    WHERE is_post_launch AND is_night
    GROUP BY 1
),
city_store AS (
    SELECT
        city,
        SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(store_night_cost) AS store_operating_cost
    FROM store_night_ledger
    GROUP BY 1
)
SELECT
    o.city,
    o.night_orders,
    s.zero_order_store_nights,
    ROUND(o.variable_contribution, 2) AS variable_contribution,
    ROUND(s.store_operating_cost, 2) AS store_operating_cost,
    ROUND(o.variable_contribution - s.store_operating_cost, 2) AS total_contribution,
    ROUND((o.variable_contribution - s.store_operating_cost) / o.night_orders, 2) AS contribution_margin_per_order
FROM city_ord o
JOIN city_store s ON o.city = s.city
ORDER BY contribution_margin_per_order DESC;
