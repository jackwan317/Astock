from __future__ import annotations

from dataclasses import dataclass

from ashare_data.normalize import to_baostock_code


BAOSTOCK_HISTORY_FIELDS = (
    "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,"
    "tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"
)


@dataclass
class BaoStockCollector:
    logged_in: bool = False

    def __post_init__(self) -> None:
        import baostock as bs

        self.bs = bs

    def login(self) -> None:
        if self.logged_in:
            return
        result = self.bs.login()
        if getattr(result, "error_code", "0") != "0":
            raise RuntimeError(f"BaoStock login failed: {getattr(result, 'error_msg', '')}")
        self.logged_in = True

    def logout(self) -> None:
        if self.logged_in:
            self.bs.logout()
            self.logged_in = False

    def __enter__(self) -> "BaoStockCollector":
        self.login()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.logout()

    def history_k_data(
        self,
        ts_code: str,
        start_date: str,
        end_date: str,
        frequency: str = "d",
        adjustflag: str = "3",
    ):
        self.login()
        rs = self.bs.query_history_k_data_plus(
            to_baostock_code(ts_code),
            BAOSTOCK_HISTORY_FIELDS,
            start_date=start_date,
            end_date=end_date,
            frequency=frequency,
            adjustflag=adjustflag,
        )
        if rs.error_code != "0":
            raise RuntimeError(f"BaoStock query failed: {rs.error_msg}")

        rows = []
        while rs.next():
            rows.append(rs.get_row_data())

        import pandas as pd

        return pd.DataFrame(rows, columns=rs.fields)
