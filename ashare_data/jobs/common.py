from __future__ import annotations

from datetime import datetime
from typing import Callable, Iterable

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ashare_data.config import Settings, get_settings
from ashare_data.normalize import convert_date_columns, parse_date
from ashare_data.storage.db import job_log
from ashare_data.storage.raw_archive import archive_raw
from ashare_data.storage.upsert import upsert_dataframe


def already_succeeded(
    engine: Engine,
    job_name: str,
    source: str,
    interface_name: str,
    trade_date: object | None,
) -> bool:
    parsed_trade_date = parse_date(trade_date) if trade_date else None
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                SELECT 1
                FROM ingestion_job_log
                WHERE job_name = :job_name
                  AND source = :source
                  AND interface_name = :interface_name
                  AND status = 'SUCCESS'
                  AND row_count > 0
                  AND (
                    (:trade_date IS NULL AND trade_date IS NULL)
                    OR trade_date = :trade_date
                  )
                ORDER BY id DESC
                LIMIT 1
                """
            ),
            {
                "job_name": job_name,
                "source": source,
                "interface_name": interface_name,
                "trade_date": parsed_trade_date,
            },
        )
        return result.first() is not None


def normalize_for_db(
    df,
    date_columns: Iterable[str] = (),
    rename: dict[str, str] | None = None,
    source: str = "tushare",
):
    normalized = df.copy()
    if rename:
        normalized = normalized.rename(columns=rename)
    normalized = convert_date_columns(normalized, date_columns)
    normalized["source"] = source
    normalized["fetched_at"] = datetime.utcnow()
    return normalized


def sync_dataframe(
    *,
    engine: Engine,
    job_name: str,
    source: str,
    interface_name: str,
    fetcher: Callable[[], object],
    table_name: str,
    conflict_columns: list[str],
    trade_date: object | None = None,
    date_columns: Iterable[str] = (),
    rename: dict[str, str] | None = None,
    transform: Callable[[object], object] | None = None,
    partition: dict[str, object] | None = None,
    force: bool = False,
    settings: Settings | None = None,
) -> int:
    if not force and trade_date is not None and already_succeeded(
        engine, job_name, source, interface_name, trade_date
    ):
        return 0

    resolved_settings = settings or get_settings()
    with job_log(engine, job_name, source, interface_name, trade_date) as state:
        raw_df = fetcher()
        archive_raw(
            raw_df,
            source=source,
            interface_name=interface_name,
            partition=partition or ({"trade_date": trade_date} if trade_date else None),
            settings=resolved_settings,
        )
        normalized = normalize_for_db(raw_df, date_columns, rename=rename, source=source)
        if transform:
            normalized = transform(normalized)
        row_count = upsert_dataframe(engine, normalized, table_name, conflict_columns)
        state["row_count"] = row_count
        return row_count
