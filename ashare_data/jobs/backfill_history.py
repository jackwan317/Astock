from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ashare_data.collectors.tushare_collector import TushareCollector
from ashare_data.config import Settings
from ashare_data.jobs.sync_p0_daily import (
    sync_adj_factor,
    sync_all_index_daily,
    sync_daily_basic,
    sync_limit_price,
    sync_stock_daily,
    sync_suspend,
)
from ashare_data.normalize import yyyymmdd
from ashare_data.storage.db import get_engine


def _engine(engine: Engine | None, settings: Settings | None) -> Engine:
    return engine or get_engine(settings=settings)


def get_trade_dates(engine: Engine, start_date: object, end_date: object) -> list[str]:
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                """
                SELECT to_char(cal_date, 'YYYYMMDD') AS trade_date
                FROM dwd_trade_calendar
                WHERE is_open = TRUE
                  AND cal_date BETWEEN to_date(:start_date, 'YYYYMMDD')
                                   AND to_date(:end_date, 'YYYYMMDD')
                ORDER BY cal_date
                """
            ),
            {"start_date": start, "end_date": end},
        )
        return [row.trade_date for row in rows]


def backfill_p0_by_trade_date(
    start_date: object,
    end_date: object,
    *,
    interfaces: Iterable[str] = ("daily", "daily_basic", "adj_factor", "limit_price", "suspend", "index_daily"),
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> dict[str, int]:
    db_engine = _engine(engine, settings)
    ts = collector or TushareCollector()
    trade_dates = get_trade_dates(db_engine, start_date, end_date)
    totals = {name: 0 for name in interfaces}

    for trade_date in trade_dates:
        if "daily" in interfaces:
            totals["daily"] += sync_stock_daily(trade_date, engine=db_engine, collector=ts, settings=settings, force=force)
        if "daily_basic" in interfaces:
            totals["daily_basic"] += sync_daily_basic(trade_date, engine=db_engine, collector=ts, settings=settings, force=force)
        if "adj_factor" in interfaces:
            totals["adj_factor"] += sync_adj_factor(trade_date, engine=db_engine, collector=ts, settings=settings, force=force)
        if "limit_price" in interfaces:
            totals["limit_price"] += sync_limit_price(trade_date, engine=db_engine, collector=ts, settings=settings, force=force)
        if "suspend" in interfaces:
            totals["suspend"] += sync_suspend(trade_date, engine=db_engine, collector=ts, settings=settings, force=force)
        if "index_daily" in interfaces:
            totals["index_daily"] += sync_all_index_daily(
                trade_date,
                trade_date,
                engine=db_engine,
                collector=ts,
                settings=settings,
                force=force,
            )

    return totals


def backfill_stock_history(
    ts_codes: Iterable[str],
    start_date: object,
    end_date: object,
    *,
    interfaces: Iterable[str] = ("daily", "adj_factor"),
    engine: Engine | None = None,
    collector: TushareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> dict[str, int]:
    db_engine = _engine(engine, settings)
    ts = collector or TushareCollector()
    totals = {name: 0 for name in interfaces}
    for ts_code in ts_codes:
        if "daily" in interfaces:
            totals["daily"] += sync_stock_daily(
                ts_code=ts_code,
                start_date=start_date,
                end_date=end_date,
                engine=db_engine,
                collector=ts,
                settings=settings,
                force=force,
            )
        if "adj_factor" in interfaces:
            totals["adj_factor"] += sync_adj_factor(
                ts_code=ts_code,
                start_date=start_date,
                end_date=end_date,
                engine=db_engine,
                collector=ts,
                settings=settings,
                force=force,
            )
    return totals
