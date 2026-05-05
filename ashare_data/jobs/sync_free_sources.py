from __future__ import annotations

import time
from datetime import datetime
from typing import Iterable

from loguru import logger
from sqlalchemy import text
from sqlalchemy.engine import Engine

from ashare_data.collectors.akshare_collector import AKShareCollector
from ashare_data.config import Settings, get_settings
from ashare_data.jobs.common import normalize_for_db
from ashare_data.normalize import parse_date, st_type_from_name, to_ts_code, yyyymmdd
from ashare_data.storage.db import get_engine, job_log
from ashare_data.storage.raw_archive import archive_raw
from ashare_data.storage.upsert import upsert_dataframe


def _engine(engine: Engine | None, settings: Settings | None) -> Engine:
    return engine or get_engine(settings=settings)


def _akshare(collector: AKShareCollector | None) -> AKShareCollector:
    return collector or AKShareCollector()


def _first_present(columns: Iterable[str], candidates: Iterable[str]) -> str | None:
    existing = set(columns)
    for candidate in candidates:
        if candidate in existing:
            return candidate
    return None


def _stock_pool(
    engine: Engine,
    symbols: list[str] | None = None,
    limit: int | None = None,
) -> list[dict[str, str]]:
    params: dict[str, object] = {}
    where = "WHERE list_status = 'L'"
    if symbols:
        normalized_symbols = [symbol.split(".", 1)[0].zfill(6) for symbol in symbols]
        where += " AND symbol = ANY(:symbols)"
        params["symbols"] = normalized_symbols
    sql = f"""
        SELECT ts_code, symbol, name
        FROM dwd_stock_basic
        {where}
        ORDER BY symbol
    """
    if limit:
        sql += " LIMIT :limit"
        params["limit"] = limit

    with engine.begin() as conn:
        rows = conn.execute(text(sql), params).mappings().all()
    return [dict(row) for row in rows]


def sync_ak_trade_calendar(
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ak = _akshare(collector)
    resolved_settings = settings or get_settings()
    start = parse_date(start_date)
    end = parse_date(end_date)
    if start is None or end is None:
        raise ValueError("start_date and end_date are required")

    import pandas as pd

    with job_log(db_engine, "sync_ak_trade_calendar", "akshare", "tool_trade_date_hist_sina") as state:
        raw_df = ak.trade_calendar()
        archive_raw(
            raw_df,
            source="akshare",
            interface_name="tool_trade_date_hist_sina",
            partition={"start": yyyymmdd(start), "end": yyyymmdd(end)},
            settings=resolved_settings,
        )

        trade_dates = {parse_date(value) for value in raw_df["trade_date"].tolist()}
        all_dates = [item.date() for item in pd.date_range(start, end, freq="D")]
        rows = []
        previous_trade_date = None
        for cal_date in all_dates:
            is_open = cal_date in trade_dates
            rows.append(
                {
                    "exchange": "SSE",
                    "cal_date": cal_date,
                    "is_open": is_open,
                    "pretrade_date": previous_trade_date,
                    "source": "akshare",
                    "fetched_at": datetime.utcnow(),
                }
            )
            if is_open:
                previous_trade_date = cal_date

        df = pd.DataFrame(rows)
        row_count = upsert_dataframe(
            db_engine,
            df,
            "dwd_trade_calendar",
            ["exchange", "cal_date"],
        )
        state["row_count"] = row_count
        return row_count


def sync_derived_stock_st(
    trade_date: object,
    *,
    engine: Engine | None = None,
    settings: Settings | None = None,
) -> int:
    db_engine = _engine(engine, settings)
    parsed_trade_date = parse_date(trade_date)
    if parsed_trade_date is None:
        raise ValueError("trade_date is required")

    import pandas as pd

    with job_log(db_engine, "sync_derived_stock_st", "derived_name_rule", "stock_basic_name", parsed_trade_date) as state:
        with db_engine.begin() as conn:
            rows = conn.execute(
                text(
                    """
                    SELECT ts_code, name
                    FROM dwd_stock_basic
                    WHERE list_status = 'L'
                      AND upper(name) LIKE '%ST%'
                    ORDER BY ts_code
                    """
                )
            ).mappings().all()

        df = pd.DataFrame(
            [
                {
                    "ts_code": row["ts_code"],
                    "trade_date": parsed_trade_date,
                    "name": row["name"],
                    "st_type": st_type_from_name(row["name"]) or "ST",
                    "type_name": "名称规则推导",
                    "source": "derived_name_rule",
                    "fetched_at": datetime.utcnow(),
                }
                for row in rows
            ]
        )
        row_count = upsert_dataframe(db_engine, df, "dwd_stock_st", ["ts_code", "trade_date"])
        state["row_count"] = row_count
        return row_count


def sync_ak_current_st(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    db_engine = _engine(engine, settings)
    ak = _akshare(collector)
    resolved_settings = settings or get_settings()
    parsed_trade_date = parse_date(trade_date)
    if parsed_trade_date is None:
        raise ValueError("trade_date is required")

    import pandas as pd

    with job_log(db_engine, "sync_ak_current_st", "akshare", "stock_zh_a_st_em", parsed_trade_date) as state:
        raw_df = ak.stock_st()
        archive_raw(
            raw_df,
            source="akshare",
            interface_name="stock_zh_a_st_em",
            partition={"trade_date": yyyymmdd(parsed_trade_date)},
            settings=resolved_settings,
        )

        code_col = _first_present(raw_df.columns, ("代码", "证券代码", "股票代码", "code", "symbol"))
        name_col = _first_present(raw_df.columns, ("名称", "证券简称", "股票简称", "name"))
        if not code_col:
            raise ValueError("AKShare ST response missing code column")

        rows = []
        for _, row in raw_df.iterrows():
            name = row[name_col] if name_col else None
            st_type = st_type_from_name(name) or "ST"
            rows.append(
                {
                    "ts_code": to_ts_code(row[code_col]),
                    "trade_date": parsed_trade_date,
                    "name": name,
                    "st_type": st_type,
                    "type_name": "风险警示板",
                    "source": "akshare",
                    "fetched_at": datetime.utcnow(),
                }
            )

        df = pd.DataFrame(rows)
        row_count = upsert_dataframe(db_engine, df, "dwd_stock_st", ["ts_code", "trade_date"])
        state["row_count"] = row_count
        return row_count


def sync_free_stock_st(
    trade_date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
) -> dict[str, int | str]:
    db_engine = _engine(engine, settings)
    results: dict[str, int | str] = {
        "derived_name_rule": sync_derived_stock_st(trade_date, engine=db_engine, settings=settings),
    }
    try:
        results["akshare_current"] = sync_ak_current_st(
            trade_date,
            engine=db_engine,
            collector=collector,
            settings=settings,
        )
    except Exception as exc:
        results["akshare_current_error"] = str(exc)
        logger.warning("AKShare current ST sync failed: {}", exc)
    return results


def _normalize_ak_hist(raw_df, symbol: str):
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
        "换手率": "turnover_rate",
    }
    df = normalize_for_db(raw_df, date_columns=("trade_date",), rename=rename, source="akshare")
    if "symbol" not in df.columns:
        df["symbol"] = symbol
    df["symbol"] = df["symbol"].map(lambda value: str(value).split(".", 1)[0].zfill(6))
    df["ts_code"] = df["symbol"].map(to_ts_code)
    if "amount" in df.columns:
        # AKShare/Eastmoney stock_zh_a_hist amount is yuan; DWD keeps Tushare-compatible thousand yuan.
        df["amount"] = df["amount"] / 1000
    if "change" in df.columns and "close" in df.columns:
        df["pre_close"] = df["close"] - df["change"]
    return df


def sync_ak_stock_daily_bundle(
    symbol: str,
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> dict[str, int]:
    db_engine = _engine(engine, settings)
    ak = _akshare(collector)
    resolved_settings = settings or get_settings()
    start = yyyymmdd(start_date)
    end = yyyymmdd(end_date)

    with job_log(db_engine, "sync_ak_stock_daily_bundle", "akshare", "stock_zh_a_hist") as state:
        raw_df = ak.stock_daily(symbol, start, end)
        if raw_df.empty:
            state["row_count"] = 0
            return {"stock_daily": 0, "daily_basic": 0}
        archive_raw(
            raw_df,
            source="akshare",
            interface_name="stock_zh_a_hist",
            partition={"symbol": symbol, "start": start, "end": end},
            settings=resolved_settings,
        )
        df = _normalize_ak_hist(raw_df, symbol)
        daily_columns = [
            "ts_code",
            "trade_date",
            "open",
            "high",
            "low",
            "close",
            "pre_close",
            "change",
            "pct_chg",
            "vol",
            "amount",
            "source",
            "fetched_at",
        ]
        daily_df = df[[column for column in daily_columns if column in df.columns]].copy()
        daily_rows = upsert_dataframe(
            db_engine,
            daily_df,
            "dwd_stock_daily",
            ["ts_code", "trade_date"],
            update_columns=[
                "open",
                "high",
                "low",
                "close",
                "pre_close",
                "change",
                "pct_chg",
                "vol",
                "amount",
                "source",
                "fetched_at",
            ],
        )

        daily_basic_rows = 0
        if "turnover_rate" in df.columns:
            daily_basic_df = df[["ts_code", "trade_date", "turnover_rate", "source", "fetched_at"]].copy()
            daily_basic_rows = upsert_dataframe(
                db_engine,
                daily_basic_df,
                "dwd_daily_basic",
                ["ts_code", "trade_date"],
                update_columns=["turnover_rate", "source", "fetched_at"],
            )

        total_rows = daily_rows + daily_basic_rows
        state["row_count"] = total_rows
        return {"stock_daily": daily_rows, "daily_basic": daily_basic_rows}


def sync_ak_stock_pool_daily_bundle(
    start_date: object,
    end_date: object,
    *,
    symbols: list[str] | None = None,
    limit: int | None = None,
    sleep_seconds: float = 0.2,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
    force: bool = False,
) -> dict[str, object]:
    db_engine = _engine(engine, settings)
    ak = _akshare(collector)
    pool = _stock_pool(db_engine, symbols=symbols, limit=limit)
    totals = {"stock_daily": 0, "daily_basic": 0}
    failures: list[dict[str, str]] = []

    for index, stock in enumerate(pool, start=1):
        symbol = stock["symbol"]
        logger.info("AKShare daily bundle {}/{} {}", index, len(pool), symbol)
        try:
            result = sync_ak_stock_daily_bundle(
                symbol,
                start_date,
                end_date,
                engine=db_engine,
                collector=ak,
                settings=settings,
                force=force,
            )
            totals["stock_daily"] += result["stock_daily"]
            totals["daily_basic"] += result["daily_basic"]
        except Exception as exc:
            failures.append({"symbol": symbol, "error": str(exc)})
            logger.warning("AKShare daily bundle failed for {}: {}", symbol, exc)
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    return {
        "stock_count": len(pool),
        "stock_daily": totals["stock_daily"],
        "daily_basic": totals["daily_basic"],
        "failure_count": len(failures),
        "failures": failures[:20],
    }


def sync_free_base(
    trade_date: object,
    start_date: object,
    end_date: object,
    *,
    engine: Engine | None = None,
    collector: AKShareCollector | None = None,
    settings: Settings | None = None,
) -> dict[str, object]:
    db_engine = _engine(engine, settings)
    ak = _akshare(collector)
    return {
        "trade_calendar": sync_ak_trade_calendar(start_date, end_date, engine=db_engine, collector=ak, settings=settings),
        "stock_st": sync_free_stock_st(trade_date, engine=db_engine, collector=ak, settings=settings),
    }
