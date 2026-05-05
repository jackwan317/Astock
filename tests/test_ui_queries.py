import unittest

from ashare_data.ui.queries import build_table_query, validate_table_name


class UiQueriesTest(unittest.TestCase):
    def test_validate_table_name_rejects_unknown_or_unsafe_names(self):
        self.assertEqual(validate_table_name("dwd_stock_daily"), "dwd_stock_daily")

        for table_name in ("dwd_stock_daily;drop table x", "unknown_table"):
            with self.subTest(table_name=table_name):
                with self.assertRaises(ValueError):
                    validate_table_name(table_name)

    def test_build_table_query_uses_bound_params_for_filters(self):
        data_sql, count_sql, params, applied = build_table_query(
            "dwd_stock_daily",
            {"ts_code", "trade_date", "close"},
            {
                "ts_code": "000001.SZ",
                "trade_date_start": "2026-04-01",
                "trade_date_end": "2026-04-30",
            },
            limit=100,
            offset=200,
            order_by="trade_date",
        )

        self.assertIn('FROM "dwd_stock_daily"', data_sql)
        self.assertIn('"ts_code" = :ts_code', data_sql)
        self.assertIn('"trade_date" >= :trade_date_start', data_sql)
        self.assertIn('"trade_date" <= :trade_date_end', data_sql)
        self.assertIn("LIMIT :limit OFFSET :offset", data_sql)
        self.assertIn('FROM "dwd_stock_daily"', count_sql)
        self.assertEqual(params["ts_code"], "000001.SZ")
        self.assertEqual(params["limit"], 100)
        self.assertEqual(params["offset"], 200)
        self.assertEqual(applied["trade_date_start"], "2026-04-01")

    def test_build_table_query_rejects_unknown_order_field(self):
        with self.assertRaises(ValueError):
            build_table_query(
                "dwd_stock_daily",
                {"ts_code", "trade_date"},
                {},
                order_by="bad_column",
            )

    def test_build_table_query_clamps_limit_and_offset(self):
        _, _, params, _ = build_table_query(
            "dwd_stock_daily",
            {"ts_code", "trade_date"},
            {},
            limit=100000,
            offset=-10,
        )

        self.assertEqual(params["limit"], 5000)
        self.assertEqual(params["offset"], 0)


if __name__ == "__main__":
    unittest.main()
