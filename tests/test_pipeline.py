import unittest

import pandas as pd

from pipeline import run_sql


class FeatureSQLTests(unittest.TestCase):
    def test_gap_fill_and_no_target_week_leakage(self):
        sales = pd.DataFrame({
            "sku": ["A", "A", "A"], "week_index": [0, 2, 3],
            "quantity": [10, 20, 999], "price": [2, 2, 2],
        })
        products = pd.DataFrame({"sku": ["A"], "description": ["Test item"]})
        calendar = pd.DataFrame({
            "week_index": range(5),
            "week_start": pd.date_range("2020-01-06", periods=5, freq="W-MON").astype(str),
        })
        panel = run_sql(sales, products, calendar).set_index("week_index")
        self.assertEqual(panel.units.tolist(), [10, 0, 20, 999, 0])
        self.assertAlmostEqual(panel.loc[3, "mean_4"], 10)
        self.assertEqual(panel.loc[3, "lag_1"], 20)
        self.assertEqual(panel.loc[4, "lag_1"], 999)
        self.assertEqual(panel.loc[3, "active_weeks_4"], 2)
