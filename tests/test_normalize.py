import unittest

from ashare_data.normalize import (
    ak_market_from_symbol,
    classify_announcement,
    parse_date,
    st_type_from_name,
    to_baostock_code,
    to_symbol,
    to_ts_code,
    yyyymmdd,
)


class NormalizeTest(unittest.TestCase):
    def test_to_ts_code(self):
        self.assertEqual(to_ts_code("000001"), "000001.SZ")
        self.assertEqual(to_ts_code("600000"), "600000.SH")
        self.assertEqual(to_ts_code("688001"), "688001.SH")
        self.assertEqual(to_ts_code("830799"), "830799.BJ")
        self.assertEqual(to_ts_code("000001.SZ"), "000001.SZ")

    def test_symbol_conversions(self):
        self.assertEqual(to_symbol("600000.SH"), "600000")
        self.assertEqual(to_baostock_code("600000.SH"), "sh.600000")
        self.assertEqual(ak_market_from_symbol("000001"), "sz")

    def test_parse_date(self):
        self.assertEqual(str(parse_date("20260430")), "2026-04-30")
        self.assertEqual(str(parse_date("2026-04-30 12:00:00")), "2026-04-30")
        self.assertEqual(yyyymmdd("2026-04-30"), "20260430")

    def test_classify_announcement(self):
        event_type, sentiment, risk_level = classify_announcement("关于控股股东拟减持股份的公告")
        self.assertEqual(event_type, "reduce_holding")
        self.assertEqual(sentiment, "negative")
        self.assertEqual(risk_level, 3)

        event_type, sentiment, risk_level = classify_announcement("关于股份回购进展的公告")
        self.assertEqual(event_type, "repurchase")
        self.assertEqual(sentiment, "positive")
        self.assertEqual(risk_level, 1)

    def test_st_type_from_name(self):
        self.assertEqual(st_type_from_name("*ST测试"), "*ST")
        self.assertEqual(st_type_from_name("ST测试"), "ST")
        self.assertIsNone(st_type_from_name("平安银行"))


if __name__ == "__main__":
    unittest.main()
