-- 05_experiment_analysis.sql
-- M4: Intent-to-Treat (ITT) Experiment Analysis SQL Queries.

-- 1. Sample-ratio & assignment balance check
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM experiment_assignment
GROUP BY 1;

-- 2. ITT night order metrics by group (including 0-order users)
WITH grp_users AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY 1
),
grp_orders AS (
    SELECT
        experiment_group,
        COUNT(DISTINCT customer_id) AS converted_users,
        COUNT(*) AS night_orders,
        ROUND(SUM(gmv), 2) AS gross_gmv,
        ROUND(SUM(net_gmv), 2) AS net_gmv,
        ROUND(SUM(delivery_fee), 2) AS delivery_fee_revenue,
        ROUND(SUM(variable_contribution), 2) AS variable_contribution
    FROM order_unit_economics
    WHERE is_post_launch AND is_night
    GROUP BY 1
)
SELECT
    u.experiment_group,
    u.assigned_users,
    o.converted_users,
    ROUND(100.0 * o.converted_users / u.assigned_users, 2) AS conversion_rate_pct,
    o.night_orders,
    ROUND(CAST(o.night_orders AS DOUBLE) / u.assigned_users, 4) AS night_orders_per_assigned_user,
    o.gross_gmv,
    o.net_gmv,
    o.delivery_fee_revenue,
    o.variable_contribution,
    ROUND(o.variable_contribution / u.assigned_users, 2) AS var_contrib_per_assigned_user,
    ROUND(o.variable_contribution / o.night_orders, 2) AS var_contrib_per_order
FROM grp_users u
JOIN grp_orders o ON u.experiment_group = o.experiment_group;

-- 3. Weekly novelty trend (post-launch weeks 9-16)
SELECT
    o.week_num - 8 AS post_launch_week,
    o.experiment_group,
    COUNT(DISTINCT o.customer_id) AS active_night_users,
    COUNT(*) AS night_orders,
    ROUND(AVG(o.gmv), 2) AS aov,
    ROUND(SUM(o.variable_contribution), 2) AS variable_contribution
FROM order_unit_economics o
WHERE o.is_post_launch AND o.is_night
GROUP BY 1, 2
ORDER BY 1, 2;
