
-- WHY THIS FILE: the whole point of the warehouse is answering business
-- questions with simple SQL. Notice every query below follows the same
-- shape: fact table JOIN dimension(s), GROUP BY dimension attributes,
-- aggregate the measures. That repeatable pattern is the payoff of the
-- star schema — analysts don't have to rediscover the joins each time.
-- Run any of these with:  sqlite3 warehouse.db < 03_queries.sql

-- 1. Monthly revenue trend (the classic first dashboard chart)
SELECT d.year, d.month_name,
       ROUND(SUM(f.price), 2) AS revenue,
       COUNT(DISTINCT f.order_id) AS orders
FROM fact_order_items f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.year, d.month
ORDER BY d.year, d.month;

-- 2. Top product categories by revenue
SELECT p.product_category,
       ROUND(SUM(f.price), 2) AS revenue,
       COUNT(*) AS items_sold
FROM fact_order_items f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product_category
ORDER BY revenue DESC;

-- 3. Revenue by state — geography question, answered by the customer dim
SELECT c.customer_state,
       ROUND(SUM(f.price), 2) AS revenue
FROM fact_order_items f
JOIN dim_customer c ON c.customer_key = f.customer_key
GROUP BY c.customer_state
ORDER BY revenue DESC;

-- 4. Repeat-customer rate — note we aggregate to ORDER level first (a CTE),
--    because our fact grain is line items and counting orders needs DISTINCT.
--    Being conscious of grain when aggregating = the mark of someone who
--    actually understands their model. Say this in the interview.
WITH per_customer AS (
    SELECT customer_key, COUNT(DISTINCT order_id) AS n_orders
    FROM fact_order_items
    GROUP BY customer_key
)
SELECT ROUND(100.0 * SUM(n_orders > 1) / COUNT(*), 1) AS pct_repeat_customers
FROM per_customer;

-- 5. Month-over-month revenue growth — window functions (LAG) show
--    SQL depth beyond basic GROUP BY. Interviewers love these.
WITH monthly AS (
    SELECT d.year, d.month, SUM(f.price) AS revenue
    FROM fact_order_items f
    JOIN dim_date d ON d.date_key = f.date_key
    GROUP BY d.year, d.month
)
SELECT year, month, ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY year, month))
             / LAG(revenue) OVER (ORDER BY year, month), 1) AS mom_growth_pct
FROM monthly;

-- 6. Weekend vs weekday sales — trivially easy BECAUSE we built a date
--    dimension with an is_weekend flag. This query is the argument for
--    date dimensions in one screenshot.
SELECT CASE d.is_weekend WHEN 1 THEN 'weekend' ELSE 'weekday' END AS day_type,
       ROUND(SUM(f.price), 2) AS revenue,
       ROUND(AVG(f.price), 2) AS avg_item_price
FROM fact_order_items f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.is_weekend;
