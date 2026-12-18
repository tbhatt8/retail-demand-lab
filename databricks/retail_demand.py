# Databricks notebook source
# MAGIC %md
# MAGIC # Retail Demand Lab
# MAGIC Clone this project into the workspace and run the notebook from its
# MAGIC `databricks` folder. Upload the original UCI ZIP to a Unity Catalog
# MAGIC volume. Use dedicated schema/table names because this rebuilds its
# MAGIC managed Delta outputs on each run.
# COMMAND ----------
# MAGIC %pip install openpyxl==3.1.5 scikit-learn==1.8.0
# COMMAND ----------
dbutils.library.restartPython()
# COMMAND ----------
from pathlib import Path
import re
import sys

root = Path.cwd().parent
if not (root / "pipeline.py").is_file():
    raise FileNotFoundError("Run this notebook from the project's databricks folder")
sys.path.insert(0, str(root))
from pipeline import evaluate, export, load_workbook, prepare

dbutils.widgets.text("source_zip", "/Volumes/workspace/default/retail/online-retail.zip")
dbutils.widgets.text("target_schema", "workspace.default")
dbutils.widgets.text("output_folder", "/Volumes/workspace/default/retail/exports")
schema = dbutils.widgets.get("target_schema")
if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*", schema):
    raise ValueError("Use a catalog.schema name with letters, digits, or underscores")
source = Path(dbutils.widgets.get("source_zip"))
if not source.is_file():
    raise FileNotFoundError("Upload the UCI Online Retail ZIP to the source volume")
sales, products, calendar, audit = prepare(load_workbook(source))

# COMMAND ----------
for name, frame in (("sales", sales), ("products", products), ("calendar", calendar)):
    spark.createDataFrame(frame).createOrReplaceTempView(name)

features = spark.sql((root / "sql/features.sql").read_text())
features.write.format("delta").mode("overwrite").saveAsTable(f"{schema}.rdl_sku_week_features")
test, future, summary = evaluate(features.toPandas(), audit)
output = Path(dbutils.widgets.get("output_folder"))
export(test, future, summary, output)
forecasts = spark.read.option("header", True).option("inferSchema", True).csv(str(output / "product_week.csv"))
forecasts.write.format("delta").mode("overwrite").saveAsTable(f"{schema}.rdl_sku_week_forecasts")
display(forecasts.where("record_type = 'Forecast'").orderBy("forecast_units", ascending=False))
