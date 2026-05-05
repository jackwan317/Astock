from __future__ import annotations

from dataclasses import dataclass

from ashare_data.normalize import ak_market_from_symbol, to_ts_code


@dataclass
class AKShareCollector:
    def __post_init__(self) -> None:
        import akshare as ak

        self.ak = ak

    def stock_daily(self, symbol: str, start_date: str, end_date: str, adjust: str = ""):
        return self.ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust=adjust,
        )

    def trade_calendar(self):
        return self.ak.tool_trade_date_hist_sina()

    def stock_st(self):
        return self.ak.stock_zh_a_st_em()

    def normalize_stock_daily(self, df):
        renamed = df.rename(
            columns={
                "日期": "trade_date",
                "股票代码": "symbol",
                "开盘": "open",
                "收盘": "close",
                "最高": "high",
                "最低": "low",
                "成交量": "vol",
                "成交额": "amount",
                "涨跌幅": "pct_chg",
                "涨跌额": "change",
            }
        ).copy()
        if "symbol" in renamed.columns:
            renamed["ts_code"] = renamed["symbol"].map(to_ts_code)
        return renamed

    def cninfo_announcement(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        category: str = "",
        market: str = "沪深京",
    ):
        return self.ak.stock_zh_a_disclosure_report_cninfo(
            symbol=symbol,
            market=market,
            category=category,
            start_date=start_date,
            end_date=end_date,
        )

    def board_list(self, board_type: str):
        if board_type == "industry":
            return self.ak.stock_board_industry_name_em()
        if board_type == "concept":
            return self.ak.stock_board_concept_name_em()
        raise ValueError("board_type must be industry or concept")

    def board_members(self, board_name: str, board_type: str):
        if board_type == "industry":
            return self.ak.stock_board_industry_cons_em(symbol=board_name)
        if board_type == "concept":
            return self.ak.stock_board_concept_cons_em(symbol=board_name)
        raise ValueError("board_type must be industry or concept")

    def lhb(self, date: str):
        return self.ak.stock_lhb_detail_em(date=date)

    def individual_fund_flow(self, symbol: str):
        return self.ak.stock_individual_fund_flow(
            stock=symbol,
            market=ak_market_from_symbol(symbol),
        )
