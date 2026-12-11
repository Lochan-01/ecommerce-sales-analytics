-- =====================================================================
-- E-Commerce Sales Analytics - business questions answered with SQL
-- Database: data/ecommerce.db (SQLite)   Run all of them: python step2_run_sql.py
--
-- Definitions used everywhere:
--   gross amount  = quantity * unit_price
--   net revenue   = gross amount * (1 - discount_pct/100)   (money we actually received)
--   profit        = net revenue - quantity * cost_price
--   Only orders with status = 'Delivered' count as revenue.
-- Each query starts with a line "-- name: <name>" so Python can split them.
-- =====================================================================


-- name: q01_overall_kpis
-- Q1. What are the headline numbers for the business?
WITH line AS (
    SELECT o.order_id, o.customer_id,
           oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0) AS net_revenue,
           oi.quantity * p.cost_price                                 AS cost
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    JOIN products    p  ON p.product_id = oi.product_id
    WHERE o.status = 'Delivered'
)
SELECT ROUND(SUM(net_revenue), 0)                                 AS total_revenue,
       ROUND(SUM(net_revenue - cost), 0)                          AS total_profit,
       ROUND(100.0 * SUM(net_revenue - cost) / SUM(net_revenue), 1) AS profit_margin_pct,
       COUNT(DISTINCT order_id)                                   AS delivered_orders,
       COUNT(DISTINCT customer_id)                                AS active_customers,
       ROUND(SUM(net_revenue) / COUNT(DISTINCT order_id), 0)      AS avg_order_value
FROM line;


-- name: q02_monthly_revenue_growth
-- Q2. How does revenue change month by month, and what is the month-over-month growth?
--     (uses a window function LAG to look at the previous month)
WITH monthly AS (
    SELECT strftime('%Y-%m', o.order_date) AS month,
           SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)) AS revenue,
           COUNT(DISTINCT o.order_id) AS orders
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'Delivered'
    GROUP BY month
)
SELECT month,
       ROUND(revenue, 0) AS revenue,
       orders,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month)) / LAG(revenue) OVER (ORDER BY month), 1)
           AS mom_growth_pct
FROM monthly
ORDER BY month;


-- name: q03_yearly_comparison
-- Q3. How much did the business grow from 2024 to 2025?
SELECT strftime('%Y', o.order_date) AS year,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)), 0) AS revenue,
       COUNT(DISTINCT o.order_id)    AS orders,
       COUNT(DISTINCT o.customer_id) AS customers
FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status = 'Delivered'
GROUP BY year;


-- name: q04_category_performance
-- Q4. Which categories bring the most revenue and the most profit?
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)), 0) AS revenue,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0) - oi.quantity * p.cost_price), 0) AS profit,
       ROUND(100.0 * SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0) - oi.quantity * p.cost_price)
                   / SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)), 1) AS margin_pct,
       SUM(oi.quantity) AS units_sold
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products    p  ON p.product_id = oi.product_id
WHERE o.status = 'Delivered'
GROUP BY p.category
ORDER BY revenue DESC;


-- name: q05_top10_products
-- Q5. Top 10 products by revenue, with their rank (window function RANK).
SELECT RANK() OVER (ORDER BY SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)) DESC) AS rank,
       p.product_name, p.category,
       SUM(oi.quantity) AS units_sold,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)), 0) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products    p  ON p.product_id = oi.product_id
WHERE o.status = 'Delivered'
GROUP BY p.product_id
ORDER BY revenue DESC
LIMIT 10;


-- name: q06_region_city
-- Q6. Which regions and cities are strongest? (share of total revenue per region)
WITH city_rev AS (
    SELECT c.region, c.city,
           SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)) AS revenue,
           COUNT(DISTINCT c.customer_id) AS customers
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    JOIN customers   c  ON c.customer_id = o.customer_id
    WHERE o.status = 'Delivered'
    GROUP BY c.region, c.city
)
SELECT region, city, ROUND(revenue, 0) AS revenue, customers,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1)                AS pct_of_total,
       ROUND(100.0 * SUM(revenue) OVER (PARTITION BY region) / SUM(revenue) OVER (), 1) AS region_pct_of_total
FROM city_rev
ORDER BY revenue DESC;


-- name: q07_payment_methods
-- Q7. How do customers pay, and which methods get cancelled or returned most?
SELECT payment_method,
       COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_orders,
       ROUND(100.0 * SUM(status = 'Cancelled') / COUNT(*), 1) AS cancel_rate_pct,
       ROUND(100.0 * SUM(status = 'Returned')  / COUNT(*), 1) AS return_rate_pct
FROM orders
GROUP BY payment_method
ORDER BY orders DESC;


-- name: q08_festival_vs_normal
-- Q8. Do festival months (Oct-Nov, Diwali season) really sell more? Average revenue per day compared.
WITH daily AS (
    SELECT o.order_date,
           CASE WHEN strftime('%m', o.order_date) IN ('10', '11') THEN 'Festival (Oct-Nov)' ELSE 'Normal months' END AS period,
           SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)) AS revenue,
           AVG(o.discount_pct) AS avg_discount
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'Delivered'
    GROUP BY o.order_date
)
SELECT period, COUNT(*) AS days,
       ROUND(AVG(revenue), 0) AS avg_revenue_per_day,
       ROUND(AVG(avg_discount), 1) AS avg_discount_pct
FROM daily GROUP BY period;


-- name: q09_repeat_customers
-- Q9. How many customers come back? Revenue share of one-time vs repeat buyers.
WITH cust AS (
    SELECT o.customer_id,
           COUNT(DISTINCT o.order_id) AS orders,
           SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)) AS revenue
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'Delivered'
    GROUP BY o.customer_id
)
SELECT CASE WHEN orders = 1 THEN '1 order (one-time)'
            WHEN orders BETWEEN 2 AND 4 THEN '2-4 orders'
            ELSE '5+ orders (loyal)' END AS customer_type,
       COUNT(*) AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_customers,
       ROUND(SUM(revenue), 0) AS revenue,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS pct_revenue
FROM cust
GROUP BY customer_type
ORDER BY customers DESC;


-- name: q10_age_group_category
-- Q10. Which age group buys which category the most? (top category per age group)
WITH ag AS (
    SELECT c.age_group, p.category,
           SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct / 100.0)) AS revenue
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    JOIN products    p  ON p.product_id = oi.product_id
    JOIN customers   c  ON c.customer_id = o.customer_id
    WHERE o.status = 'Delivered'
    GROUP BY c.age_group, p.category
)
SELECT age_group, category AS top_category, ROUND(revenue, 0) AS revenue
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY age_group ORDER BY revenue DESC) AS rn FROM ag)
WHERE rn = 1
ORDER BY age_group;
