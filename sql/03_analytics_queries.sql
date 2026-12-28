-- NovaMart analytics queries (run after the ETL), MySQL 8.0+
USE novamart_dw;

-- Query 1: Month-over-Month revenue growth % across all stores
WITH monthly AS (
    SELECT d.`year`, d.`month`, SUM(f.total_revenue) AS revenue
    FROM Fact_Sales f
    JOIN Dim_Date d ON d.date_key = f.date_key
    GROUP BY d.`year`, d.`month`
),
with_previous AS (
    SELECT `year`, `month`, revenue,
           LAG(revenue) OVER (ORDER BY `year`, `month`) AS previous_revenue
    FROM monthly
)
SELECT `year`, `month`, revenue, previous_revenue,
       ROUND((revenue - previous_revenue) * 100 / NULLIF(previous_revenue, 0), 2) AS mom_growth_pct
FROM with_previous
ORDER BY `year`, `month`;

-- Query 2: Top 3 best-selling products (by units) per category within each region
-- DENSE_RANK keeps ties, so a group can return more than 3 rows
WITH product_sales AS (
    SELECT s.region, p.category_name, p.product_name,
           SUM(f.quantity_sold) AS units_sold,
           SUM(f.total_revenue) AS revenue
    FROM Fact_Sales f
    JOIN Dim_Store s   ON s.store_key = f.store_key
    JOIN Dim_Product p ON p.product_key = f.product_key
    GROUP BY s.region, p.category_name, p.product_key, p.product_name
),
ranked AS (
    SELECT product_sales.*,
           DENSE_RANK() OVER (PARTITION BY region, category_name
                              ORDER BY units_sold DESC) AS sales_rank
    FROM product_sales
)
SELECT region, category_name, sales_rank, product_name, units_sold, revenue
FROM ranked
WHERE sales_rank <= 3
ORDER BY region, category_name, sales_rank;

-- Query 3: Customer segmentation by lifetime spend
-- Active = has at least one purchase. Gold >= 10000, Silver >= 5000, else Bronze.
-- Grouped by customer_id so that SCD Type 2 versions are counted as one customer.
WITH spend AS (
    SELECT c.customer_id,
           SUM(f.total_revenue) AS lifetime_spend,
           SUM(CASE WHEN d.`year` = 2025 THEN f.total_revenue ELSE 0 END) AS spend_2025,
           SUM(CASE WHEN d.`year` = 2026 THEN f.total_revenue ELSE 0 END) AS spend_2026,
           COUNT(DISTINCT f.order_id) AS orders
    FROM Fact_Sales f
    JOIN Dim_Customer c ON c.customer_key = f.customer_key
    JOIN Dim_Date d     ON d.date_key = f.date_key
    GROUP BY c.customer_id
)
SELECT s.customer_id, c.full_name, s.orders, s.spend_2025, s.spend_2026, s.lifetime_spend,
       CASE
           WHEN s.lifetime_spend >= 10000 THEN 'Gold'
           WHEN s.lifetime_spend >= 5000  THEN 'Silver'
           ELSE 'Bronze'
       END AS spending_tier
FROM spend s
JOIN Dim_Customer c ON c.customer_id = s.customer_id AND c.is_current
ORDER BY s.lifetime_spend DESC;

-- Query 4: Weekend vs weekday performance
SELECT CASE WHEN d.is_weekend THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       COUNT(DISTINCT f.order_id) AS order_volume,
       SUM(f.quantity_sold) AS units_sold,
       SUM(f.total_revenue) AS revenue,
       ROUND(SUM(f.total_revenue) / COUNT(DISTINCT f.order_id), 2) AS avg_order_value
FROM Fact_Sales f
JOIN Dim_Date d ON d.date_key = f.date_key
GROUP BY day_type;
