from __future__ import annotations

from sqlalchemy.engine import Engine

from ashare_data.collectors.akshare_collector import AKShareCollector
from ashare_data.collectors.tushare_collector import TushareCollector
from ashare_data.config import Settings
from ashare_data.jobs.common import sync_dataframe
from ashare_data.normalize import classify_announcement, convert_date_columns, to_ts_code, yyyymmdd
from ashare_data.storage.db import get_engine


def _engine(engine: Engine | None, settings: Settings | None) -> Engine:
    return engine or get_engine(settings=settings)


def _tushare(collector: TushareCollector | None) -> TushareCollector:
    return collector or TushareCollector()


def sync_financial_indicator(
    ts_code: str | None = None,
    period: object | None = None,
    start_date: object | None = None,
    end_date: object | None = None,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    start = yyyymmdd(start_date) if start_date else None
    end = yyyymmdd(end_date) if end_date else None
    report_period = yyyymmdd(period) if period else None
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_financial_indicator",
        source="tushare",
        interface_name="fina_indicator",
        fetcher=lambda: ts.financial_indicator(ts_code, start, end, report_period),
        table_name="dwd_financial_indicator",
        conflict_columns=["ts_code", "end_date", "ann_date"],
        date_columns=("ann_date", "end_date"),
        partition={"ts_code": ts_code, "period": report_period, "start": start, "end": end},
        force=force,
        settings=settings,
    )


def _classify_announcement_df(df):
    if "ts_code" in df.columns:
        df["symbol"] = df["ts_code"].str.split(".", n=1).str[0]
    if "title" in df.columns:
        classified = df["title"].map(classify_announcement)
        df["event_type"] = classified.map(lambda item: item[0])
        df["sentiment"] = classified.map(lambda item: item[1])
        df["risk_level"] = classified.map(lambda item: item[2])
    return df


def sync_announcement(
    ann_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    dt = yyyymmdd(ann_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_announcement",
        source="tushare",
        interface_name="anns_d",
        fetcher=lambda: ts.announcement(dt),
        table_name="dwd_announcement",
        conflict_columns=["ts_code", "ann_date", "title"],
        trade_date=dt,
        date_columns=("ann_date",),
        transform=_classify_announcement_df,
        force=force,
        settings=settings,
    )


def sync_repurchase(
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_repurchase",
        source="tushare",
        interface_name="repurchase",
        fetcher=lambda: ts.repurchase(start, end),
        table_name="dwd_repurchase",
        conflict_columns=["ts_code", "ann_date", "proc"],
        date_columns=("ann_date", "end_date", "exp_date"),
        partition={"start": start, "end": end},
        force=force,
        settings=settings,
    )


def sync_moneyflow(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_moneyflow",
        source="tushare",
        interface_name="moneyflow",
        fetcher=lambda: ts.moneyflow(dt),
        table_name="dwd_moneyflow",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_hsgt_moneyflow(
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_hsgt_moneyflow",
        source="tushare",
        interface_name="moneyflow_hsgt",
        fetcher=lambda: ts.hsgt_moneyflow(start, end),
        table_name="dwd_hsgt_moneyflow",
        conflict_columns=["trade_date"],
        date_columns=("trade_date",),
        partition={"start": start, "end": end},
        force=force,
        settings=settings,
    )


def sync_margin_detail(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_margin_detail",
        source="tushare",
        interface_name="margin_detail",
        fetcher=lambda: ts.margin_detail(dt),
        table_name="dwd_margin_detail",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_top_list(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_top_list",
        source="tushare",
        interface_name="top_list",
        fetcher=lambda: ts.top_list(dt),
        table_name="dwd_top_list",
        conflict_columns=["ts_code", "trade_date", "reason"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_top_inst(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_top_inst",
        source="tushare",
        interface_name="top_inst",
        fetcher=lambda: ts.top_inst(dt),
        table_name="dwd_top_inst",
        conflict_columns=["ts_code", "trade_date", "exalter", "side", "reason"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_ak_stock_daily(
    symbol: str,
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ak = collector or AKShareCollector()
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)

    def fetch():
        return ak.stock_daily(symbol, start, end)

    def transform(df):
        if "symbol" in df.columns:
            df["ts_code"] = df["symbol"].map(to_ts_code)
        return df

    rename = {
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

    return sync_dataframe(
        engine=db_engine,
        job_name="sync_ak_stock_daily",
        source="akshare",
        interface_name="stock_zh_a_hist",
        fetcher=fetch,
        table_name="dwd_stock_daily",
        conflict_columns=["ts_code", "trade_date"],
        date_columns=("trade_date",),
        rename=rename,
        transform=transform,
        partition={"symbol": symbol, "start": start, "end": end},
        force=force,
        settings=settings,
    )


def _normalize_cninfo(df, symbol: str):
    rename = {
        "代码": "symbol",
        "简称": "name",
        "公告日期": "ann_date",
        "公告标题": "title",
        "公告链接": "url",
        "网址": "url",
    }
    normalized = df.rename(columns=rename).copy()
    if "symbol" not in normalized.columns:
        normalized["symbol"] = symbol
    normalized = convert_date_columns(normalized, ("ann_date",))
    normalized["ts_code"] = normalized["symbol"].map(to_ts_code)
    if "title" in normalized.columns:
        classified = normalized["title"].map(classify_announcement)
        normalized["event_type"] = classified.map(lambda item: item[0])
        normalized["sentiment"] = classified.map(lambda item: item[1])
        normalized["risk_level"] = classified.map(lambda item: item[2])
    return normalized


def sync_ak_cninfo_announcement(
    symbol: str,
    start_date: object,
    end_date: object,
    category: str = "",
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ak = collector or AKShareCollector()
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_ak_cninfo_announcement",
        source="akshare",
        interface_name="stock_zh_a_disclosure_report_cninfo",
        fetcher=lambda: ak.cninfo_announcement(symbol, start, end, category=category),
        table_name="dwd_announcement",
        conflict_columns=["ts_code", "ann_date", "title"],
        date_columns=("ann_date",),
        transform=lambda df: _normalize_cninfo(df, symbol),
        partition={"symbol": symbol, "start": start, "end": end, "category": category or "all"},
        force=force,
        settings=settings,
    )


def sync_ak_lhb(
    date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ak = collector or AKShareCollector()
    dt = yyyymmdd(date)
    rename = {
        "代码": "ts_code",
        "名称": "name",
        "上榜日": "trade_date",
        "收盘价": "close",
        "涨跌幅": "pct_change",
        "龙虎榜净买额": "net_amount",
        "上榜原因": "reason",
    }

    def transform(df):
        if "ts_code" in df.columns:
            df["ts_code"] = df["ts_code"].map(to_ts_code)
        return df

    return sync_dataframe(
        engine=db_engine,
        job_name="sync_ak_lhb",
        source="akshare",
        interface_name="stock_lhb_detail_em",
        fetcher=lambda: ak.lhb(dt),
        table_name="dwd_top_list",
        conflict_columns=["ts_code", "trade_date", "reason"],
        trade_date=dt,
        date_columns=("trade_date",),
        rename=rename,
        transform=transform,
        force=force,
        settings=settings,
    )


def sync_p1_for_trade_date(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> dict[str, int]:
    db_engine = _engine(engine, settings)
    ts = _tushare(collector)
    dt = yyyymmdd(trade_date)
    return {
        "moneyflow": sync_moneyflow(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "margin_detail": sync_margin_detail(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "top_list": sync_top_list(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "top_inst": sync_top_inst(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "announcement": sync_announcement(dt, engine=db_engine, collector=ts, settings=settings, force=force),
    }
