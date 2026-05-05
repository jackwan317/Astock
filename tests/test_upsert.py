import math
import unittest

from ashare_data.storage.upsert import _prepare_records


class UpsertTest(unittest.TestCase):
    def test_prepare_records_drops_unknown_columns_and_nan(self):
        rows = [
            {"ts_code": "000001.SZ", "close": math.nan, "unknown": "x"},
            {"ts_code": "600000.SH", "close": 10.1},
        ]

        self.assertEqual(
            _prepare_records(rows, {"ts_code", "close"}),
            [
                {"ts_code": "000001.SZ", "close": None},
                {"ts_code": "600000.SH", "close": 10.1},
            ],
        )


if __name__ == "__main__":
    unittest.main()
