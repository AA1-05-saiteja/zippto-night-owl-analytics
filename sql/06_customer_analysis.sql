-- 06_customer_analysis.sql
-- Bonus Feature 1: Customer behaviour, repeat rates, and pre/post daytime activity.

-- 1. Night repeat rate by city
WITH cust_night AS (
    SELECT
        city,
        customer_id,
        COUNT(*) AS night_orders
    FROM cleaned_orders
    WHERE is_post_launch AND is_night
    GROUP BY 1, 2
)
SELECT
    city,
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct,
    ROUND(AVG(night_orders), 2) AS avg_night_orders
FROM cust_night
GROUP BY 1
ORDER BY repeat_rate_pct DESC;

-- 2. Pre-launch vs Post-launch daytime orders by night-user status
WITH pre AS (
    SELECT customer_id, COUNT(*) AS pre_day_orders
    FROM cleaned_orders
    WHERE NOT is_post_launch
    GROUP BY 1
),
post_day AS (
    SELECT customer_id, COUNT(*) AS post_day_orders
    FROM cleaned_orders
    WHERE is_post_launch AND NOT is_night
    GROUP BY 1
),
post_night AS (
    SELECT customer_id, COUNT(*) AS post_night_orders
    FROM cleaned_orders
    WHERE is_post_launch AND is_night
    GROUP BY 1
)
SELECT
    CASE WHEN COALESCE(pn.post_night_orders, 0) >= 1 THEN 'Night User' ELSE 'Non-Night User' END AS segment,
    COUNT(*) AS customers,
    ROUND(AVG(COALESCE(pre.pre_day_orders, 0)), 2) AS avg_pre_day_orders,
    ROUND(AVG(COALESCE(pd.post_day_orders, 0)), 2) AS avg_post_day_orders
FROM experiment_assignment e
LEFT JOIN pre ON e.customer_id = pre.customer_id
LEFT JOIN post_day pd ON e.customer_id = pd.customer_id
LEFT JOIN post_night pn ON e.customer_id = pn.customer_id
GROUP BY 1;
