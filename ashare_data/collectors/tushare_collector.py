from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from ashare_data.config import Settings, get_settings


STOCK_BASIC_FIELDS = "ts_code,symbol,name,area,industry,market,exchange,list_date,delist_date,is_hs"
STOCK_ST_FIELDS = "ts_code,name,trade_date,type,type_name"
TRADE_CAL_FIELDS = "exchange,cal_date,is_open,pretrade_date"
DAILY_FIELDS = "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount"
DAILY_BASIC_FIELDS = (
    "ts_code,trade_date,turnover_rate,turnover_rate_f,volume_ratio,"
    "pe,pe_ttm,pb,ps,ps_ttm,dv_ratio,dv_ttm,"
    "total_share,float_share,free_share,total_mv,circ_mv"
)
ADJ_FACTOR_FIELDS = "ts_code,trade_date,adj_factor"
LIMIT_PRICE_FIELDS = "trade_date,ts_code,pre_close,up_limit,down_limit"
SUSPEND_FIELDS = "ts_code,trade_date,suspend_timing,suspend_type"
INDEX_DAILY_FIELDS = "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount"
FINANCIAL_FIELDS = (
    "ts_code,ann_date,end_date,eps,roe,roe_dt,grossprofit_margin,"
    "netprofit_margin,profit_dedt,or_yoy,netprofit_yoy,debt_to_assets,ocfps"
)
ANNOUNCEMENT_FIELDS = "ann_date,ts_code,name,title,url,rec_time"
REPURCHASE_FIELDS = "ts_code,ann_date,end_date,proc,exp_date,vol,amount,high_limit,low_limit"
MONEYFLOW_FIELDS = (
    "ts_code,trade_date,buy_sm_vol,buy_sm_amount,sell_sm_vol,sell_sm_amount,"
    "buy_md_vol,buy_md_amount,sell_md_vol,sell_md_amount,"
    "buy_lg_vol,buy_lg_amount,sell_lg_vol,sell_lg_amount,"
    "buy_elg_vol,buy_elg_amount,sell_elg_vol,sell_elg_amount,"
    "net_mf_vol,net_mf_amount"
)
HSGT_FIELDS = "trade_date,ggt_ss,ggt_sz,hgt,sgt,north_money,south_money"
MARGIN_FIELDS = "trade_date,ts_code,name,rzye,rqye,rzmre,rqyl,rzche,rqchl,rqmcl,rzrqye"
TOP_LIST_FIELDS = (
    "trade_date,ts_code,name,close,pct_change,turnover_rate,amount,"
    "l_sell,l_buy,l_amount,net_amount,net_rate,amount_rate,float_values,reason"
)
TOP_INST_FIELDS = "trade_date,ts_code,exalter,side,buy,buy_rate,sell,sell_rate,net_buy,reason"


@dataclass
class TushareCollector:
    token: str | None = None
    retry_attempts: int = 3

    def __post_init__(self) -> None:
        settings = get_settings()
        token = self.token or settings.require_tushare_token()
        self.retry_attempts = self.retry_attempts or settings.tushare_retry_attempts

        import tushare as ts

        ts.set_token(token)
        self.pro = ts.pro_api(token)

    def _call(self, interface_name: str, **kwargs: Any):
        def invoke():
            if hasattr(self.pro, interface_name):
                return getattr(self.pro, interface_name)(**kwargs)
            return self.pro.query(interface_name, **kwargs)

        for attempt in Retrying(
            stop=stop_after_attempt(self.retry_attempts),
            wait=wait_exponential(multiplier=2, min=2, max=60),
            retry=retry_if_exception_type(Exception),
            reraise=True,
        ):
            with attempt:
                return invoke()
        raise RuntimeError(f"Tushare call did not return: {interface_name}")

    def stock_basic(self, list_status: str = "L"):
        df = self._call(
            "stock_basic",
            exchange="",
            list_status=list_status,
            fields=STOCK_BASIC_FIELDS,
        )
        df["list_status"] = list_status
        return df

    def stock_st(self, trade_date: str):
        return self._call("stock_st", trade_date=trade_date, fields=STOCK_ST_FIELDS)

    def trade_calendar(self, start_date: str, end_date: str):
        return self._call(
            "trade_cal",
            exchange="",
            start_date=start_date,
            end_date=end_date,
            fields=TRADE_CAL_FIELDS,
        )

    def stock_daily(
        self,
        trade_date: str | None = None,
        ts_code: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ):
        kwargs = {"fields": DAILY_FIELDS}
        if trade_date:
            kwargs["trade_date"] = trade_date
        if ts_code:
            kwargs["ts_code"] = ts_code
        if start_date:
            kwargs["start_date"] = start_date
        if end_date:
            kwargs["end_date"] = end_date
        return self._call("daily", **kwargs)

    def daily_basic(self, trade_date: str):
        return self._call("daily_basic", trade_date=trade_date, fields=DAILY_BASIC_FIELDS)

    def adj_factor(
        self,
        trade_date: str | None = None,
        ts_code: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ):
        kwargs = {"fields": ADJ_FACTOR_FIELDS}
        if trade_date:
            kwargs["trade_date"] = trade_date
        if ts_code:
            kwargs["ts_code"] = ts_code
        if start_date:
            kwargs["start_date"] = start_date
        if end_date:
            kwargs["end_date"] = end_date
        return self._call("adj_factor", **kwargs)

    def limit_price(self, trade_date: str):
        return self._call("stk_limit", trade_date=trade_date, fields=LIMIT_PRICE_FIELDS)

    def suspend(self, trade_date: str, suspend_type: str):
        return self._call(
            "suspend_d",
            trade_date=trade_date,
            suspend_type=suspend_type,
            fields=SUSPEND_FIELDS,
        )

    def index_daily(self, index_code: str, start_date: str, end_date: str):
        return self._call(
            "index_daily",
            ts_code=index_code,
            start_date=start_date,
            end_date=end_date,
            fields=INDEX_DAILY_FIELDS,
        )

    def financial_indicator(
        self,
        ts_code: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        period: str | None = None,
        prefer_vip: bool = True,
    ):
        if period and prefer_vip:
            return self._call("fina_indicator_vip", period=period, fields=FINANCIAL_FIELDS)

        kwargs = {"fields": FINANCIAL_FIELDS}
        if ts_code:
            kwargs["ts_code"] = ts_code
        if start_date:
            kwargs["start_date"] = start_date
        if end_date:
            kwargs["end_date"] = end_date
        if period:
            kwargs["period"] = period
        return self._call("fina_indicator", **kwargs)

    def announcement(self, ann_date: str):
        return self._call("anns_d", ann_date=ann_date, fields=ANNOUNCEMENT_FIELDS)

    def repurchase(self, start_date: str, end_date: str):
        return self._call("repurchase", start_date=start_date, end_date=end_date, fields=REPURCHASE_FIELDS)

    def moneyflow(self, trade_date: str):
        return self._call("moneyflow", trade_date=trade_date, fields=MONEYFLOW_FIELDS)

    def hsgt_moneyflow(self, start_date: str, end_date: str):
        return self._call("moneyflow_hsgt", start_date=start_date, end_date=end_date, fields=HSGT_FIELDS)

    def margin_detail(self, trade_date: str):
        return self._call("margin_detail", trade_date=trade_date, fields=MARGIN_FIELDS)

    def top_list(self, trade_date: str):
        return self._call("top_list", trade_date=trade_date, fields=TOP_LIST_FIELDS)

    def top_inst(self, trade_date: str):
        return self._call("top_inst", trade_date=trade_date, fields=TOP_INST_FIELDS)
