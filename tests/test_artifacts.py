import json
from pathlib import Path
import unittest

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "docs" / "data"


class ArtifactTests(unittest.TestCase):
    def test_holdout_metric_and_future_missing_actuals(self):
        summary = json.loads((DATA / "metrics.json").read_text())
        rows = pd.read_csv(DATA / "product_week.csv", dtype={"sku": str})
        holdout = rows.loc[rows.record_type.eq("Backtest")]
        future = rows.loc[rows.record_type.eq("Forecast")]
        self.assertEqual(len(holdout), summary["holdout_rows"])
        self.assertEqual(len(future), summary["sku_count"])
        self.assertFalse(rows.duplicated(["sku", "week_start"]).any())
        self.assertTrue(future.actual_units.isna().all())
        self.assertLess(holdout.week_start.max(), future.week_start.min())
        for method, result in summary["holdout_metrics"].items():
            mae = (holdout[method] - holdout.actual_units).abs().mean()
            self.assertAlmostEqual(mae, result["mae"], places=3)
