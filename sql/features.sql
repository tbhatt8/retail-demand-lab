-- One row per SKU and Monday. Every predictor stops before the target week.
WITH weekly AS (
    SELECT sku, week_index, SUM(quantity) AS units, SUM(quantity * price) AS revenue
    FROM sales
    GROUP BY sku, week_index
),
dense AS (
    SELECT p.sku, p.description, c.week_index, c.week_start,
           COALESCE(w.units, 0) AS units,
           COALESCE(w.revenue, 0) AS revenue
    FROM products p CROSS JOIN calendar c
    LEFT JOIN weekly w ON w.sku = p.sku AND w.week_index = c.week_index
)
SELECT sku, description, week_index, week_start, units,
       LAG(units, 1) OVER (PARTITION BY sku ORDER BY week_index) AS lag_1,
       LAG(units, 2) OVER (PARTITION BY sku ORDER BY week_index) AS lag_2,
       LAG(units, 4) OVER (PARTITION BY sku ORDER BY week_index) AS lag_4,
       AVG(units) OVER (PARTITION BY sku ORDER BY week_index
                        ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS mean_4,
       AVG(units) OVER (PARTITION BY sku ORDER BY week_index
                        ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING) AS mean_8,
       AVG(revenue) OVER (PARTITION BY sku ORDER BY week_index
                          ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS revenue_mean_4,
       SUM(CASE WHEN units > 0 THEN 1 ELSE 0 END) OVER (
           PARTITION BY sku ORDER BY week_index ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING
       ) AS active_weeks_4
FROM dense
ORDER BY sku, week_index
