-- 04_business_questions.sql
-- Official DuckDB SQL queries for all 12 Zippto Night Owl business questions.

-- Q1: How many delivered orders are there after cleaning across all 16 weeks?
SELECT COUNT(*) AS delivered_orders
FROM cleaned_orders;

-- Q2: What is the net GMV by city since launch? Rank the cities.
SELECT
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM cleaned_orders
WHERE is_post_launch
GROUP BY city
ORDER BY city_rank;

-- Q3: What percentage of orders since launch are night orders?
SELECT
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM cleaned_orders
WHERE is_post_launch;

-- Q4: What is the average order value of night and day orders since launch?
SELECT
    time_band,
    ROUND(AVG(gmv), 2) AS aov
FROM cleaned_orders
WHERE is_post_launch
GROUP BY time_band, is_night
ORDER BY is_night DESC;

-- Q5: What is the on-time delivery percentage for night and day orders since launch?
SELECT
    time_band,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM cleaned_orders
WHERE is_post_launch
GROUP BY time_band, is_night
ORDER BY is_night DESC;

-- Q6: What is the contribution margin per order for night and day orders since launch, including store-nights with no orders?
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

-- Q7: Which city has the most negative contribution margin per night order?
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

-- Q8: What is the night repeat rate?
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

-- Q9: What is the refund rate for night and day orders since launch?
SELECT
    time_band,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM cleaned_orders
WHERE is_post_launch
GROUP BY time_band, is_night
ORDER BY is_night DESC;

-- Q10: How many duplicate order rows were removed?
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- Q11: How many original raw rows have timestamps stamped in UTC?
SELECT
    SUM(CASE WHEN source_system = 'legacy_pos' OR RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) AS utc_raw_rows
FROM raw_orders;

-- Q12: What are the night orders per assigned user in the free-delivery and control groups, and what is the percentage lift?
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
