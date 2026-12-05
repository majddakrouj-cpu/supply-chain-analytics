-- =====================================================================
-- Analysis queries (SQLite). Each query answers one business question.
-- Run all:  python analysis/run_sql.py
-- =====================================================================

-- Q1. Revenue, gross margin and YoY growth by year  (LAG window function)
WITH y AS (
    SELECT d.year,
           SUM(f.net_revenue)  AS revenue,
           SUM(f.gross_profit) AS gross_profit
    FROM fact_sales f JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year
)
SELECT year,
       ROUND(revenue, 0)                                   AS revenue_eur,
       ROUND(100.0 * gross_profit / revenue, 1)            AS gross_margin_pct,
       ROUND(100.0 * (revenue / LAG(revenue) OVER (ORDER BY year) - 1), 1) AS yoy_growth_pct
FROM y ORDER BY year;

-- Q2. ABC classification of products by revenue  (running total window)
WITH p AS (
    SELECT product_id, SUM(net_revenue) AS revenue
    FROM fact_sales GROUP BY product_id
), r AS (
    SELECT product_id, revenue,
           SUM(revenue) OVER (ORDER BY revenue DESC ROWS UNBOUNDED PRECEDING)
             / SUM(revenue) OVER ()                         AS cum_share,
           ROW_NUMBER() OVER (ORDER BY revenue DESC)        AS rnk,
           COUNT(*) OVER ()                                 AS n
    FROM p
)
SELECT CASE WHEN cum_share <= 0.80 THEN 'A' WHEN cum_share <= 0.95 THEN 'B' ELSE 'C' END AS abc_class,
       COUNT(*)                                   AS products,
       ROUND(100.0 * COUNT(*) / MAX(n), 1)        AS pct_of_products,
       ROUND(SUM(revenue), 0)                     AS revenue_eur
FROM r GROUP BY abc_class ORDER BY abc_class;

-- Q3. Sales vs target by region, 2025
WITH act AS (
    SELECT c.sales_region, SUM(f.net_revenue) AS actual
    FROM fact_sales f
    JOIN dim_customer c ON c.customer_id = f.customer_id
    JOIN dim_date d     ON d.date_key = f.order_date_key
    WHERE d.year = 2025 GROUP BY c.sales_region
), tgt AS (
    SELECT sales_region, SUM(target_revenue) AS target
    FROM fact_sales_target WHERE month_date_key BETWEEN 20250101 AND 20251231
    GROUP BY sales_region
)
SELECT a.sales_region,
       ROUND(a.actual, 0) AS actual_eur, ROUND(t.target, 0) AS target_eur,
       ROUND(100.0 * a.actual / t.target, 1) AS attainment_pct
FROM act a JOIN tgt t USING (sales_region)
ORDER BY attainment_pct;

-- Q4. Rolling 3-month revenue  (moving window)
WITH m AS (
    SELECT d.year_month, SUM(f.net_revenue) AS revenue
    FROM fact_sales f JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year_month
)
SELECT year_month, ROUND(revenue, 0) AS revenue_eur,
       ROUND(AVG(revenue) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0)
         AS rolling_3m_avg_eur
FROM m ORDER BY year_month;

-- Q5. Supplier OTIF by half-year, with change vs previous half  (LAG partitioned)
WITH h AS (
    SELECT s.supplier_name,
           d.year || '-H' || CASE WHEN d.month <= 6 THEN 1 ELSE 2 END AS half,
           AVG(po.on_time_flag * po.in_full_flag) AS otif,
           COUNT(*) AS pos
    FROM fact_purchase_order po
    JOIN dim_supplier s ON s.supplier_id = po.supplier_id
    JOIN dim_date d     ON d.date_key = po.po_date_key
    WHERE po.is_open = 0
    GROUP BY s.supplier_name, half
)
SELECT supplier_name, half, pos,
       ROUND(100 * otif, 1) AS otif_pct,
       ROUND(100 * (otif - LAG(otif) OVER (PARTITION BY supplier_name ORDER BY half)), 1) AS change_pp
FROM h
WHERE supplier_name IN (SELECT supplier_name FROM h GROUP BY supplier_name HAVING SUM(pos) >= 100)
ORDER BY supplier_name, half;

-- Q6. Supplier scorecard 2025: OTIF, avg delay, defect rate, rank  (RANK)
SELECT s.supplier_name,
       COUNT(*)                                                    AS pos,
       ROUND(100.0 * AVG(po.on_time_flag * po.in_full_flag), 1)    AS otif_pct,
       ROUND(AVG(CASE WHEN po.days_late > 0 THEN po.days_late END), 1) AS avg_days_late_when_late,
       ROUND(100.0 * SUM(po.qty_defective) / SUM(po.qty_received), 2)  AS defect_rate_pct,
       RANK() OVER (ORDER BY AVG(po.on_time_flag * po.in_full_flag)) AS worst_rank
FROM fact_purchase_order po
JOIN dim_supplier s ON s.supplier_id = po.supplier_id
WHERE po.is_open = 0 AND po.po_date_key >= 20250101
GROUP BY s.supplier_name
HAVING COUNT(*) >= 20
ORDER BY otif_pct
LIMIT 10;

-- Q7. Dead stock: stock value of products with no sales in the last 6 months
WITH last_sale AS (
    SELECT product_id, MAX(order_date_key) AS last_key
    FROM fact_sales WHERE status <> 'Cancelled' GROUP BY product_id
), stock AS (
    SELECT product_id, SUM(on_hand_qty) AS qty, SUM(stock_value) AS value
    FROM fact_inventory_snapshot WHERE snapshot_date_key = 20251231
    GROUP BY product_id
)
SELECT p.product_id, p.category, p.status, ls.last_key AS last_sale_date_key,
       st.qty AS on_hand_qty, ROUND(st.value, 0) AS stock_value_eur
FROM stock st
JOIN dim_product p USING (product_id)
LEFT JOIN last_sale ls USING (product_id)
WHERE st.qty > 0 AND (ls.last_key IS NULL OR ls.last_key < 20250701)
ORDER BY stock_value_eur DESC;

-- Q8. Inventory turnover and days of inventory by category, 2025
WITH cogs AS (
    SELECT p.category, SUM(f.cogs) AS cogs
    FROM fact_sales f JOIN dim_product p USING (product_id)
    WHERE f.order_date_key BETWEEN 20250101 AND 20251231
    GROUP BY p.category
)
SELECT c.category, ROUND(c.cogs, 0) AS cogs_eur,
       ROUND(i.avg_stock_value, 0) AS avg_stock_value_eur,
       ROUND(c.cogs / i.avg_stock_value, 2) AS turnover,
       ROUND(365.0 * i.avg_stock_value / c.cogs, 0) AS days_of_inventory
FROM cogs c JOIN (
    SELECT category, AVG(v) AS avg_stock_value FROM (
        SELECT i.snapshot_date_key, p.category, SUM(i.stock_value) AS v
        FROM fact_inventory_snapshot i JOIN dim_product p USING (product_id)
        WHERE i.snapshot_date_key BETWEEN 20250101 AND 20251231
        GROUP BY i.snapshot_date_key, p.category
    ) GROUP BY category
) i USING (category)
ORDER BY turnover;

-- Q9. OEE by machine and half-year  (Availability x Performance x Quality)
SELECT f.machine_id,
       d.year || '-H' || CASE WHEN d.month <= 6 THEN 1 ELSE 2 END AS half,
       ROUND(100.0 * SUM(f.run_min) / SUM(f.planned_min), 1)                              AS availability_pct,
       ROUND(100.0 * SUM(f.units_produced * f.ideal_cycle_sec / 60.0) / SUM(f.run_min), 1) AS performance_pct,
       ROUND(100.0 * SUM(f.units_good) / SUM(f.units_produced), 1)                       AS quality_pct,
       ROUND(100.0 * SUM(f.units_good * f.ideal_cycle_sec / 60.0) / SUM(f.planned_min), 1) AS oee_pct
FROM fact_production_shift f JOIN dim_date d ON d.date_key = f.prod_date_key
GROUP BY f.machine_id, half
ORDER BY f.machine_id, half;

-- Q10. Downtime Pareto by reason  (cumulative share window)
SELECT reason, reason_group,
       ROUND(SUM(duration_min) / 60.0, 0) AS downtime_hours,
       ROUND(100.0 * SUM(duration_min) / SUM(SUM(duration_min)) OVER (), 1) AS share_pct,
       ROUND(100.0 * SUM(SUM(duration_min)) OVER (ORDER BY SUM(duration_min) DESC)
             / SUM(SUM(duration_min)) OVER (), 1) AS cumulative_pct
FROM fact_downtime_event
GROUP BY reason, reason_group
ORDER BY downtime_hours DESC;

-- Q11. Customer delivery performance (OTD) by warehouse and year
SELECT w.warehouse_name, d.year,
       COUNT(*) AS shipped_lines,
       ROUND(100.0 * AVG(f.on_time_flag), 1) AS otd_pct
FROM fact_sales f
JOIN dim_warehouse w ON w.warehouse_id = f.warehouse_id
JOIN dim_date d      ON d.date_key = f.order_date_key
WHERE f.on_time_flag IS NOT NULL
GROUP BY w.warehouse_name, d.year
ORDER BY w.warehouse_name, d.year;

-- Q12. Top 10 customers 2025 and their share of revenue  (window share)
SELECT c.customer_name, c.segment, c.sales_region,
       ROUND(SUM(f.net_revenue), 0) AS revenue_eur,
       ROUND(100.0 * SUM(f.net_revenue) / SUM(SUM(f.net_revenue)) OVER (), 2) AS share_pct
FROM fact_sales f
JOIN dim_customer c USING (customer_id)
WHERE f.order_date_key BETWEEN 20250101 AND 20251231
GROUP BY c.customer_id
ORDER BY revenue_eur DESC
LIMIT 10;
