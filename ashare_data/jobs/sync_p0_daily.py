from __future__ import annotations

from datetime import date, datetime
from typing import Iterable

import pandas as pd
from loguru import logger
from sqlalchemy.engine import Engine

from ashare_data.collectors.tushare_collector import TushareCollector
from ashare_data.config import Settings, get_settings
from ashare_data.jobs.common import sync_dataframe
from ashare_data.normalize import INDEX_CODES, yyyymmdd
from ashare_data.storage.db import get_engine


def _engine(engine: Engine | None, settings: Settings | None) -> Engine:
    return engine or get_engine(settings=settings)


def _collector(collector: TushareCollector | None) -> TushareCollector:
    return collector or TushareCollector()


def sync_stock_basic(
    list_statuses: Iterable[str] = ("L", "D", "P"),
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)

    def fetch():
        frames = [ts.stock_basic(status) for status in list_statuses]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    return sync_dataframe(
        engine=db_engine,
        job_name="sync_stock_basic",
        source="tushare",
        interface_name="stock_basic",
        fetcher=fetch,
        table_name="dwd_stock_basic",
        conflict_columns=["ts_code"],
        date_columns=("list_date", "delist_date"),
        partition={"list_status": "-".join(list_statuses)},
        force=force,
        settings=settings,
    )


def sync_stock_st(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_stock_st",
        source="tushare",
        interface_name="stock_st",
        fetcher=lambda: ts.stock_st(dt),
        table_name="dwd_stock_st",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        rename={"type": "st_type"},
        force=force,
        settings=settings,
    )


def sync_trade_calendar(
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)

    def transform(df):
        if "is_open" in df.columns:
            df["is_open"] = df["is_open"].astype(bool)
        return df

    return sync_dataframe(
        engine=db_engine,
        job_name="sync_trade_calendar",
        source="tushare",
        interface_name="trade_cal",
        fetcher=lambda: ts.trade_calendar(start, end),
        table_name="dwd_trade_calendar",
        conflict_columns=["exchange", "cal_date"],
        date_columns=("cal_date", "pretrade_date"),
        transform=transform,
        partition={"start": start, "end": end},
        force=force,
        settings=settings,
    )


def sync_stock_daily(
    trade_date: object | None = None,
    ts_code: str | None = None,
    start_date: object | None = None,
    end_date: object | None = None,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date) if trade_date else None
    start = yyyymmdd(start_date) if start_date else None
    end = yyyymmdd(end_date) if end_date else None
    partition = {"trade_date": dt} if dt else {"ts_code": ts_code, "start": start, "end": end}
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_stock_daily",
        source="tushare",
        interface_name="daily",
        fetcher=lambda: ts.stock_daily(dt, ts_code, start, end),
        table_name="dwd_stock_daily",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        partition=partition,
        force=force,
        settings=settings,
    )


def sync_daily_basic(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_daily_basic",
        source="tushare",
        interface_name="daily_basic",
        fetcher=lambda: ts.daily_basic(dt),
        table_name="dwd_daily_basic",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_adj_factor(
    trade_date: object | None = None,
    ts_code: str | None = None,
    start_date: object | None = None,
    end_date: object | None = None,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date) if trade_date else None
    start = yyyymmdd(start_date) if start_date else None
    end = yyyymmdd(end_date) if end_date else None
    partition = {"trade_date": dt} if dt else {"ts_code": ts_code, "start": start, "end": end}
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_adj_factor",
        source="tushare",
        interface_name="adj_factor",
        fetcher=lambda: ts.adj_factor(dt, ts_code, start, end),
        table_name="dwd_adj_factor",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        partition=partition,
        force=force,
        settings=settings,
    )


def sync_limit_price(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_limit_price",
        source="tushare",
        interface_name="stk_limit",
        fetcher=lambda: ts.limit_price(dt),
        table_name="dwd_limit_price",
        conflict_columns=["ts_code", "trade_date"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_suspend(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date)

    def fetch():
        frames = [ts.suspend(dt, suspend_type) for suspend_type in ("S", "R")]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    return sync_dataframe(
        engine=db_engine,
        job_name="sync_suspend",
        source="tushare",
        interface_name="suspend_d",
        fetcher=fetch,
        table_name="dwd_suspend",
        conflict_columns=["ts_code", "trade_date", "suspend_type"],
        trade_date=dt,
        date_columns=("trade_date",),
        force=force,
        settings=settings,
    )


def sync_index_daily(
    index_code: str,
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)
    return sync_dataframe(
        engine=db_engine,
        job_name="sync_index_daily",
        source="tushare",
        interface_name="index_daily",
        fetcher=lambda: ts.index_daily(index_code, start, end),
        table_name="dwd_index_daily",
        conflict_columns=["index_code", "trade_date"],
        date_columns=("trade_date",),
        rename={"ts_code": "index_code"},
        partition={"index_code": index_code, "start": start, "end": end},
        force=force,
        settings=settings,
    )


def sync_all_index_daily(
    start_date: object,
    end_date: object,
    *,
    index_codes: Iterable[str] = INDEX_CODES,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    total = 0
    for index_code in index_codes:
        logger.info("sync index_daily {}", index_code)
        total += sync_index_daily(
            index_code,
            start_date,
            end_date,
            engine=db_engine,
            collector=ts,
            settings=settings,
            force=force,
        )
    return total


def sync_p0_for_trade_date(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> dict[str, int]:
    db_engine = _engine(engine, settings)
    ts = _collector(collector)
    dt = yyyymmdd(trade_date)
    results = {
        "stock_st": sync_stock_st(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "limit_price": sync_limit_price(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "stock_daily": sync_stock_daily(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "daily_basic": sync_daily_basic(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "adj_factor": sync_adj_factor(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "suspend": sync_suspend(dt, engine=db_engine, collector=ts, settings=settings, force=force),
        "index_daily": sync_all_index_daily(
            dt,
            dt,
            engine=db_engine,
            collector=ts,
            settings=settings,
            force=force,
        ),
    }
    return results


def default_calendar_range(today: date | None = None) -> tuple[str, str]:
    current = today or datetime.today().date()
    return f"{current.year}-01-01", f"{current.year + 1}-12-31"
