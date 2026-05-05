import re
from pathlib import Path
import unittest

from ashare_data.ui.table_catalog import TABLE_CATALOG, column_label, get_table_info


class UiCatalogTest(unittest.TestCase):
    def test_catalog_covers_all_ddl_tables(self):
        ddl = Path("sql/init_db.sql").read_text()
        ddl_tables = set(re.findall(r"CREATE TABLE IF NOT EXISTS ([a-z_]+)", ddl))

        self.assertEqual(ddl_tables, set(TABLE_CATALOG))

    def test_catalog_has_chinese_titles_and_primary_keys(self):
        for table_name, info in TABLE_CATALOG.items():
            with self.subTest(table_name=table_name):
                self.assertEqual(info.name, table_name)
                self.assertTrue(info.title)
                self.assertTrue(info.description)
                self.assertTrue(info.primary_key)

    def test_column_label_prefers_table_specific_labels(self):
        self.assertEqual(column_label("dwd_stock_daily", "ts_code"), "股票代码")
        self.assertEqual(column_label("dwd_daily_basic", "turnover_rate"), "换手率")
        self.assertEqual(column_label("dwd_stock_daily", "unknown_column"), "unknown_column")

    def test_unknown_table_is_rejected(self):
        with self.assertRaises(ValueError):
            get_table_info("not_a_table")


if __name__ == "__main__":
    unittest.main()
