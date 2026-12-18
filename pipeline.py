"""Rebuild the dashboard artifacts from the UCI Online Retail workbook."""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parent
DATA_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
START = pd.Timestamp("2010-12-06")
END = pd.Timestamp("2011-12-05")  # exclusive, drop the partial final week
HOLDOUT_WEEKS = 8
VALIDATION_WEEKS = 6
FEATURES = [
    "lag_1", "lag_2", "lag_4", "mean_4", "mean_8", "revenue_mean_4",
    "active_weeks_4", "cohort_mean", "season_sin", "season_cos",
]
MODELS = ["last_week", "four_week_mean", "boosted_trees"]


def load_workbook(path: Path) -> pd.DataFrame:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(DATA_URL, timeout=90) as response:
            body = response.read()
        with ZipFile(BytesIO(body)) as archive:
            archive.testzip()
        path.write_bytes(body)
    with ZipFile(path) as archive:
        workbook = next(name for name in archive.namelist() if name.endswith(".xlsx"))
        return pd.read_excel(BytesIO(archive.read(workbook)))


def prepare(raw: pd.DataFrame, limit: int = 120):
    data = raw.rename(columns={
        "InvoiceNo": "invoice", "StockCode": "sku", "Description": "description",
        "Quantity": "quantity", "InvoiceDate": "timestamp", "UnitPrice": "price",
    }).copy()
    total = len(data)
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce")
    data["sku"] = data["sku"].astype("string").str.strip().str.upper()
    data["quantity"] = pd.to_numeric(data["quantity"], errors="coerce")
    data["price"] = pd.to_numeric(data["price"], errors="coerce")
    valid = (
        data["sku"].str.fullmatch(r"[0-9]{5}[A-Z]*", na=False)
        & data["invoice"].notna() & ~data["invoice"].astype(str).str.upper().str.startswith("C")
        & data["quantity"].gt(0) & data["price"].gt(0)
        & data["timestamp"].ge(START) & data["timestamp"].lt(END)
        & data["Country"].eq("United Kingdom")
    )
    data = data.loc[valid].copy()
    before_dedup = len(data)
    data = data.drop_duplicates().copy()
    data["week_index"] = (data["timestamp"] - START).dt.days // 7
    history_size = (END - START).days // 7
    cutoff = history_size - HOLDOUT_WEEKS - VALIDATION_WEEKS
    early = data.loc[data.week_index < cutoff]
    ranked = (early.groupby("sku", as_index=False).quantity.sum()
              .sort_values(["quantity", "sku"], ascending=[False, True]))
    products = ranked.head(limit)[["sku"]].merge(
        early.dropna(subset=["description"]).sort_values("timestamp")
        .drop_duplicates("sku", keep="last")[["sku", "description"]], how="left", on="sku"
    )
    products["description"] = products["description"].fillna(products["sku"]).str.strip()
    sales = data.loc[data.sku.isin(products.sku), ["sku", "week_index", "quantity", "price"]]
    calendar = pd.DataFrame({
        "week_index": range(history_size + 1),
        "week_start": pd.date_range(START, END, freq="W-MON").strftime("%Y-%m-%d"),
    })
    audit = {
        "raw_rows": total, "excluded_by_policy": total - before_dedup,
        "exact_duplicates_removed": before_dedup - len(data), "eligible_rows": len(data),
        "cohort_transaction_rows": len(sales), "sku_count": len(products),
        "historical_weeks": history_size,
    }
    if products.empty or sales.empty:
        raise ValueError("No eligible UK retail sales or SKUs")
    return sales, products, calendar, audit


def run_sql(sales, products, calendar):
    with sqlite3.connect(":memory:") as connection:
        for name, frame in (("sales", sales), ("products", products), ("calendar", calendar)):
            frame.to_sql(name, connection, index=False, if_exists="replace")
        return pd.read_sql_query((ROOT / "sql/features.sql").read_text(), connection)


def evaluate(panel: pd.DataFrame, audit: dict):
    panel = panel.copy()
    future = panel.week_index.max()
    test_start = future - HOLDOUT_WEEKS
    validation_start = test_start - VALIDATION_WEEKS
    if panel.duplicated(["sku", "week_index"]).any() or len(panel) != audit["sku_count"] * (future + 1):
        raise ValueError("Feature grid must contain exactly one row per SKU and week")
    if panel.units.isna().any() or panel.units.lt(0).any():
        raise ValueError("Unit counts must be nonnegative and complete")
    # A fixed SKU-level scale from the initial training window only.
    early = panel.loc[panel.week_index < validation_start]
    panel["cohort_mean"] = panel.sku.map(early.groupby("sku").units.mean())
    angle = 2 * np.pi * pd.to_datetime(panel.week_start).dt.dayofyear / 365.25
    panel["season_sin"], panel["season_cos"] = np.sin(angle), np.cos(angle)
    usable = panel.loc[panel.week_index >= 8].copy()
    train = usable.loc[usable.week_index < validation_start]
    validation = usable.loc[usable.week_index.between(validation_start, test_start - 1)]
    test = usable.loc[usable.week_index.between(test_start, future - 1)]
    next_week = usable.loc[usable.week_index.eq(future)]

    def fit(rows):
        model = HistGradientBoostingRegressor(
            loss="poisson", max_iter=180, learning_rate=.06, max_leaf_nodes=15,
            min_samples_leaf=30, l2_regularization=2, early_stopping=False, random_state=42,
        )
        return model.fit(rows[FEATURES], rows.units)

    def forecast(model, rows):
        return rows[["sku", "description", "week_start", "units"]].assign(
            last_week=rows.lag_1,
            four_week_mean=rows.mean_4,
            boosted_trees=model.predict(rows[FEATURES]).clip(min=0),
        )

    def metrics(rows):
        return {
            name: {
                "mae": float((rows[name] - rows.units).abs().mean()),
                "wape": float((rows[name] - rows.units).abs().sum() / rows.units.sum()),
                "bias": float((rows[name] - rows.units).sum() / rows.units.sum()),
            }
            for name in MODELS
        }

    validation_scores = metrics(forecast(fit(train), validation))
    selected = min(MODELS, key=lambda name: validation_scores[name]["mae"])
    test_predictions = forecast(fit(usable.loc[usable.week_index < test_start]), test)
    scores = metrics(test_predictions)
    future_predictions = forecast(fit(usable.loc[usable.week_index < future]), next_week)
    future_predictions["units"] = np.nan
    future_predictions["recent_four_week_mean"] = next_week.mean_4
    summary = {
        **audit, "validation_start": validation.week_start.min(),
        "test_start": test.week_start.min(), "test_end": test.week_start.max(),
        "forecast_week": next_week.week_start.min(), "selected_model": selected,
        "validation_metrics": validation_scores, "holdout_metrics": scores,
        "holdout_rows": len(test_predictions),
    }
    return test_predictions, future_predictions, summary


def export(test, future, summary, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    selected = summary["selected_model"]
    test = test.assign(record_type="Backtest", forecast_units=test[selected])
    future = future.assign(record_type="Forecast", forecast_units=future[selected])
    results = pd.concat([test, future], ignore_index=True).rename(columns={"units": "actual_units"})
    results["error_units"] = results.forecast_units - results.actual_units
    results["absolute_error_units"] = results.error_units.abs()
    results.round(3).to_csv(output / "product_week.csv", index=False)
    (output / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    payload = {"summary": summary, "rows": json.loads(results.round(3).to_json(orient="records"))}
    (output / "data.js").write_text("window.RETAIL_DATA = " + json.dumps(payload) + ";\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / ".work/online-retail.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/data")
    args = parser.parse_args()
    sales, products, calendar, audit = prepare(load_workbook(args.data))
    test, future, summary = evaluate(run_sql(sales, products, calendar), audit)
    export(test, future, summary, args.output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
