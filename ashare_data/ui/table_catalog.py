from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TableInfo:
    name: str
    title: str
    layer: str
    description: str
    primary_key: tuple[str, ...]
    common_filters: tuple[str, ...] = ()
    column_labels: dict[str, str] | None = None


COMMON_COLUMN_LABELS = {
    "id": "自增 ID",
    "ts_code": "股票代码",
    "symbol": "股票代码数字部分",
    "name": "股票名称",
    "trade_date": "交易日期",
    "ann_date": "公告日期",
    "end_date": "报告期/结束日期",
    "cal_date": "日历日期",
    "source": "数据来源",
    "fetched_at": "采集时间",
    "created_at": "创建时间",
    "updated_at": "更新时间",
    "open": "开盘价",
    "high": "最高价",
    "low": "最低价",
    "close": "收盘价",
    "pre_close": "昨收价",
    "change": "涨跌额",
    "pct_chg": "涨跌幅",
    "vol": "成交量",
    "amount": "成交额",
}


TABLE_CATALOG: dict[str, TableInfo] = {
    "dwd_stock_basic": TableInfo(
        name="dwd_stock_basic",
        title="股票基础信息",
        layer="P0 必须数据",
        description="A 股股票主数据，包含代码、名称、行业、市场、上市状态与上市/退市日期。",
        primary_key=("ts_code",),
        common_filters=("ts_code", "symbol", "name", "list_status"),
        column_labels={
            **COMMON_COLUMN_LABELS,
            "area": "地区",
            "industry": "所属行业",
            "market": "市场类型",
            "exchange": "交易所",
            "list_date": "上市日期",
            "delist_date": "退市日期",
            "is_hs": "沪深港通标记",
            "list_status": "上市状态",
        },
    ),
    "dwd_stock_st": TableInfo(
        name="dwd_stock_st",
        title="ST 股票标签",
        layer="P0 必须数据",
        description="按日期记录风险警示股票，支持识别 ST、*ST 等状态。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "st_type": "ST 类型", "type_name": "风险类型名称"},
    ),
    "dwd_trade_calendar": TableInfo(
        name="dwd_trade_calendar",
        title="交易日历",
        layer="P0 必须数据",
        description="交易所自然日历，标记是否开市与上一交易日。",
        primary_key=("exchange", "cal_date"),
        common_filters=("cal_date", "exchange", "is_open"),
        column_labels={**COMMON_COLUMN_LABELS, "exchange": "交易所", "is_open": "是否开市", "pretrade_date": "上一交易日"},
    ),
    "dwd_stock_daily": TableInfo(
        name="dwd_stock_daily",
        title="股票日线行情",
        layer="P0 必须数据",
        description="个股日频 OHLCV 行情，保存未复权价格和成交数据。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels=COMMON_COLUMN_LABELS,
    ),
    "dwd_daily_basic": TableInfo(
        name="dwd_daily_basic",
        title="每日估值与流动性",
        layer="P0 必须数据",
        description="个股每日估值、换手率、市值、股本等基础指标。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels={
            **COMMON_COLUMN_LABELS,
            "turnover_rate": "换手率",
            "turnover_rate_f": "自由流通股换手率",
            "volume_ratio": "量比",
            "pe": "市盈率",
            "pe_ttm": "滚动市盈率",
            "pb": "市净率",
            "ps": "市销率",
            "ps_ttm": "滚动市销率",
            "dv_ratio": "股息率",
            "dv_ttm": "滚动股息率",
            "total_share": "总股本",
            "float_share": "流通股本",
            "free_share": "自由流通股本",
            "total_mv": "总市值",
            "circ_mv": "流通市值",
        },
    ),
    "dwd_adj_factor": TableInfo(
        name="dwd_adj_factor",
        title="复权因子",
        layer="P0 必须数据",
        description="个股每日复权因子，用于后续动态计算前复权/后复权价格。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "adj_factor": "复权因子"},
    ),
    "dwd_limit_price": TableInfo(
        name="dwd_limit_price",
        title="涨跌停价格",
        layer="P0 必须数据",
        description="个股每日涨停价、跌停价与昨收价。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "up_limit": "涨停价", "down_limit": "跌停价"},
    ),
    "dwd_suspend": TableInfo(
        name="dwd_suspend",
        title="停复牌记录",
        layer="P0 必须数据",
        description="记录个股停牌、复牌类型和停牌时点。",
        primary_key=("ts_code", "trade_date", "suspend_type"),
        common_filters=("ts_code", "trade_date", "suspend_type"),
        column_labels={**COMMON_COLUMN_LABELS, "suspend_type": "停复牌类型", "suspend_timing": "停牌时点"},
    ),
    "dwd_index_daily": TableInfo(
        name="dwd_index_daily",
        title="指数日线行情",
        layer="P0 必须数据",
        description="主要指数日频 OHLCV 行情。",
        primary_key=("index_code", "trade_date"),
        common_filters=("index_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "index_code": "指数代码"},
    ),
    "dwd_financial_indicator": TableInfo(
        name="dwd_financial_indicator",
        title="财务指标",
        layer="P1 扩展数据",
        description="按公告日期和报告期记录 EPS、ROE、利润率、成长性、资产负债率等指标。",
        primary_key=("ts_code", "end_date", "ann_date"),
        common_filters=("ts_code", "ann_date", "end_date"),
        column_labels={
            **COMMON_COLUMN_LABELS,
            "eps": "每股收益",
            "roe": "净资产收益率",
            "roe_dt": "扣非净资产收益率",
            "grossprofit_margin": "毛利率",
            "netprofit_margin": "净利率",
            "profit_dedt": "扣非净利润",
            "or_yoy": "营业收入同比",
            "netprofit_yoy": "净利润同比",
            "debt_to_assets": "资产负债率",
            "ocfps": "每股经营现金流",
        },
    ),
    "dwd_announcement": TableInfo(
        name="dwd_announcement",
        title="公告事件",
        layer="P1 扩展数据",
        description="上市公司公告及事件分类，包含标题、链接、情绪和风险等级。",
        primary_key=("id",),
        common_filters=("ts_code", "symbol", "ann_date", "event_type"),
        column_labels={
            **COMMON_COLUMN_LABELS,
            "rec_time": "接收时间",
            "title": "公告标题",
            "url": "公告链接",
            "event_type": "事件类型",
            "sentiment": "情绪倾向",
            "risk_level": "风险等级",
        },
    ),
    "dwd_repurchase": TableInfo(
        name="dwd_repurchase",
        title="股票回购",
        layer="P1 扩展数据",
        description="上市公司回购公告、回购进度、金额和价格区间。",
        primary_key=("ts_code", "ann_date", "proc"),
        common_filters=("ts_code", "ann_date"),
        column_labels={**COMMON_COLUMN_LABELS, "proc": "进度", "exp_date": "预计完成日期", "high_limit": "回购价格上限", "low_limit": "回购价格下限"},
    ),
    "dwd_moneyflow": TableInfo(
        name="dwd_moneyflow",
        title="个股资金流",
        layer="P1 扩展数据",
        description="个股小单、中单、大单、特大单买卖额和净流入。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "net_mf_vol": "净流入量", "net_mf_amount": "净流入额"},
    ),
    "dwd_hsgt_moneyflow": TableInfo(
        name="dwd_hsgt_moneyflow",
        title="沪深港通资金",
        layer="P1 扩展数据",
        description="沪股通、深股通、港股通与南北向资金每日流向。",
        primary_key=("trade_date",),
        common_filters=("trade_date",),
        column_labels={**COMMON_COLUMN_LABELS, "hgt": "沪股通", "sgt": "深股通", "north_money": "北向资金", "south_money": "南向资金"},
    ),
    "dwd_margin_detail": TableInfo(
        name="dwd_margin_detail",
        title="融资融券明细",
        layer="P1 扩展数据",
        description="个股每日融资融券余额、买入额、偿还额和余量。",
        primary_key=("ts_code", "trade_date"),
        common_filters=("ts_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "rzye": "融资余额", "rqye": "融券余额", "rzrqye": "融资融券余额"},
    ),
    "dwd_top_list": TableInfo(
        name="dwd_top_list",
        title="龙虎榜个股",
        layer="P1 扩展数据",
        description="龙虎榜上榜个股、原因、买卖额和净买入。",
        primary_key=("ts_code", "trade_date", "reason"),
        common_filters=("ts_code", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "reason": "上榜原因", "net_amount": "净买入额", "net_rate": "净买入占比"},
    ),
    "dwd_top_inst": TableInfo(
        name="dwd_top_inst",
        title="龙虎榜机构席位",
        layer="P1 扩展数据",
        description="龙虎榜机构/营业部席位买卖明细。",
        primary_key=("id",),
        common_filters=("ts_code", "trade_date", "side"),
        column_labels={**COMMON_COLUMN_LABELS, "exalter": "席位名称", "side": "买卖方向", "buy": "买入额", "sell": "卖出额", "net_buy": "净买入额", "reason": "上榜原因"},
    ),
    "dwd_board": TableInfo(
        name="dwd_board",
        title="板块列表",
        layer="板块数据",
        description="行业、概念等板块基础信息。",
        primary_key=("board_code", "board_type", "source"),
        common_filters=("board_code", "board_type"),
        column_labels={**COMMON_COLUMN_LABELS, "board_code": "板块代码", "board_name": "板块名称", "board_type": "板块类型"},
    ),
    "dwd_board_member": TableInfo(
        name="dwd_board_member",
        title="板块成分",
        layer="板块数据",
        description="板块与股票成分关系及生效日期。",
        primary_key=("board_code", "board_type", "ts_code", "effective_date", "source"),
        common_filters=("board_code", "board_type", "ts_code", "effective_date"),
        column_labels={**COMMON_COLUMN_LABELS, "board_code": "板块代码", "board_name": "板块名称", "board_type": "板块类型", "effective_date": "生效日期"},
    ),
    "dwd_board_daily": TableInfo(
        name="dwd_board_daily",
        title="板块日线",
        layer="板块数据",
        description="板块每日收盘、涨跌幅、成交额和换手率。",
        primary_key=("board_code", "board_type", "trade_date", "source"),
        common_filters=("board_code", "board_type", "trade_date"),
        column_labels={**COMMON_COLUMN_LABELS, "board_code": "板块代码", "board_name": "板块名称", "board_type": "板块类型", "turnover_rate": "换手率"},
    ),
    "ingestion_job_log": TableInfo(
        name="ingestion_job_log",
        title="采集任务日志",
        layer="元数据",
        description="记录每次采集任务状态、行数和错误信息，也是断点续传依据。",
        primary_key=("id",),
        common_filters=("trade_date", "status", "source", "interface_name"),
        column_labels={**COMMON_COLUMN_LABELS, "job_name": "任务名称", "interface_name": "接口名称", "started_at": "开始时间", "finished_at": "结束时间", "status": "状态", "row_count": "写入行数", "error_message": "错误信息"},
    ),
    "data_quality_log": TableInfo(
        name="data_quality_log",
        title="数据质量日志",
        layer="元数据",
        description="记录质量检查结果、错误数量和检查明细。",
        primary_key=("id",),
        common_filters=("check_date", "status", "check_name"),
        column_labels={**COMMON_COLUMN_LABELS, "check_name": "检查名称", "check_date": "检查日期", "status": "状态", "error_count": "错误数量", "detail": "检查明细"},
    ),
}


def table_names() -> list[str]:
    return sorted(TABLE_CATALOG)


def get_table_info(table_name: str) -> TableInfo:
    try:
        return TABLE_CATALOG[table_name]
    except KeyError as exc:
        raise ValueError(f"Unsupported table: {table_name}") from exc


def column_label(table_name: str, column_name: str) -> str:
    labels = get_table_info(table_name).column_labels or {}
    return labels.get(column_name, COMMON_COLUMN_LABELS.get(column_name, column_name))
