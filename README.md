# Retail Demand Lab

**Can a boosted model beat simple sales baselines for next-week SKU forecasting?**

This project turns UCI Online Retail transactions into weekly forecasts for
120 UK-market products. It includes a reproducible Python/SQL pipeline,
a held-out model comparison, and an interactive dashboard for inspecting
forecast errors by product.

[Dashboard source](docs/index.html) ·
[Download the Tableau-ready data](docs/data/product_week.csv) ·
[Inspect the SQL](sql/features.sql)

## Results

| Method | Holdout MAE (units / SKU-week) | WAPE | Bias |
|---|---:|---:|---:|
| Last week's sales | 188.63 | 73.43% | +1.30% |
| **Trailing four-week mean** | **156.80** | **61.05%** | **−1.78%** |
| Histogram gradient boosting | 158.88 | 61.85% | −14.30% |

The trailing mean was selected on the six-week validation window and also
had the lowest MAE on the eight-week holdout. It reduced MAE by **16.9%**
relative to last week's sales. Boosting was competitive on absolute error
but systematically underpredicted during the holdout. The remaining error
is substantial, so forecasts are best used to prioritize review.

## Data and methodology

- **Ingest and validate.** Read 541,909 historical order lines. Keep positive UK
  product sales in complete reporting weeks and remove 4,764 exact duplicate
  rows after filtering. Select 120 SKUs by pre-validation unit volume.
- **Build weekly features in SQL.** Aggregate order lines, join a calendar and
  SKU dimension, fill missing SKU-weeks with zero observed units, and use
  window functions for lagged units, trailing revenue, and activity.
- **Evaluate chronologically.** Fit on the earlier weeks, select on six
  validation weeks starting August 29, and report performance on eight
  later weeks starting October 10, 2011. During holdout, predictors update
  with prior-week actuals while model parameters stay fixed. After
  evaluation, refit the candidate on all historical weeks to show the
  December 5 forecast. Future actuals are blank.
- **Publish the analysis.** Filter the dashboard by SKU and method, inspect
  forecast bias, or load the same data into Tableau.

MAE averages absolute error per SKU-week. WAPE divides total absolute error
by total actual units. Signed bias uses forecast minus actual. The dataset
records transactions and has no inventory, stockout or promotion fields.
Zero means no retained orders for that SKU-week. The analysis focuses on an
established, high-volume UK cohort and does not estimate unmet demand.

## Reproduce locally

Use Python 3.11 or 3.12.

```sh
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python pipeline.py
python -m unittest discover -s tests
python -m http.server 8000 --directory docs
```

Open [localhost:8000](http://localhost:8000). The raw ZIP is downloaded into
`.work/` and can also be supplied with `python pipeline.py --data path/to/file.zip`.
The committed dashboard data and metrics let readers explore the results
without rerunning training.

## Databricks and Tableau

- **Databricks:** Import [the notebook](databricks/retail_demand.py) into a
  workspace copy of this repository. Set its volume and schema parameters.
  It runs the shared SQL in Spark and writes two Delta tables. The
  downloadable workbook is prepared in Python on the driver before the
  Spark SQL stage. The published results were produced using the local
  SQLite/Python path.
- **Tableau:** Use the [build guide](tableau/README.md) and the exported CSV
  to recreate the performance and product views in Tableau Public.

## Data credit

Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository.
[DOI 10.24432/C5BW33](https://doi.org/10.24432/C5BW33), CC BY 4.0.
The derived files aggregate and transform the source data.
