# Recreate the dashboard in Tableau Public

Connect to `docs/data/product_week.csv` as a Text File. Set `week_start` to
Date, `sku` to String, and the forecast and actual measures to Number (decimal).
Each row is one SKU and forecast week.

1. **Actual vs forecast:** Filter `record_type` to Backtest. Place `week_start`
   on Columns, Measure Values on Rows, and Measure Names on Color. Keep
   `SUM(actual_units)` and `SUM(forecast_units)`. Add a SKU dropdown.
2. **Forecast misses:** Filter to Backtest. Use `description` and `sku` on
   Rows. Sort descending by `AVG(absolute_error_units)`. Add
   `AVG(error_units)` to the tooltip. A negative value indicates underforecasting.
3. **Next forecast:** Filter to Forecast. Show `SUM(forecast_units)` and
   `AVG(recent_four_week_mean)` by SKU. The trailing mean is context, not an actual.
4. **KPIs:** Use the calculated fields below on Backtest worksheets. Combine
   the three sheets and KPI cards in a dashboard. Apply the product filter
   to all worksheets using the same data source.

| Field | Formula |
|---|---|
| MAE | `AVG([absolute_error_units])` |
| WAPE | `IF SUM([actual_units]) > 0 THEN SUM([absolute_error_units]) / SUM([actual_units]) END` |
| Bias | `IF SUM([actual_units]) > 0 THEN SUM([error_units]) / SUM([actual_units]) END` |

Format WAPE and Bias as percentages. The default `forecast_units` column
holds the model chosen on validation. The CSV also includes columns for all
three methods for a side-by-side comparison.
