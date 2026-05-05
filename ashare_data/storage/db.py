from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from ashare_data.config import Settings, get_settings
from ashare_data.normalize import parse_date


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQL_PATH = PROJECT_ROOT / "sql" / "init_db.sql"


def get_engine(database_url: str | None = None, settings: Settings | None = None) -> Engine:
    resolved_settings = settings or get_settings()
    url = database_url or resolved_settings.require_database_url()
    return create_engine(url, pool_pre_ping=True, future=True)


def init_database(engine: Engine | None = None, sql_path: Path | None = None) -> None:
    db_engine = engine or get_engine()
    ddl_path = sql_path or DEFAULT_SQL_PATH
    statements = [part.strip() for part in ddl_path.read_text().split(";") if part.strip()]
    with db_engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))


def start_job_log(
    engine: Engine,
    job_name: str,
    source: str,
    interface_name: str,
    trade_date: object | None = None,
) -> int:
    started_at = datetime.utcnow()
    parsed_trade_date = parse_date(trade_date) if trade_date else None
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                INSERT INTO ingestion_job_log (
                  job_name, source, interface_name, trade_date, started_at, status
                )
                VALUES (:job_name, :source, :interface_name, :trade_date, :started_at, 'RUNNING')
                RETURNING id
                """
            ),
            {
                "job_name": job_name,
                "source": source,
                "interface_name": interface_name,
                "trade_date": parsed_trade_date,
                "started_at": started_at,
            },
        )
        return int(result.scalar_one())


def finish_job_log(
    engine: Engine,
    job_id: int,
    status: str,
    row_count: int = 0,
    error_message: str | None = None,
) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE ingestion_job_log
                SET finished_at = :finished_at,
                    status = :status,
                    row_count = :row_count,
                    error_message = :error_message
                WHERE id = :job_id
                """
            ),
            {
                "job_id": job_id,
                "finished_at": datetime.utcnow(),
                "status": status,
                "row_count": row_count,
                "error_message": error_message,
            },
        )


@contextmanager
def job_log(
    engine: Engine,
    job_name: str,
    source: str,
    interface_name: str,
    trade_date: object | None = None,
) -> Iterator[dict[str, int]]:
    job_id = start_job_log(engine, job_name, source, interface_name, trade_date)
    state = {"row_count": 0}
    try:
        yield state
    except Exception as exc:
        finish_job_log(engine, job_id, "FAILED", state["row_count"], str(exc)[:4000])
        raise
    else:
        finish_job_log(engine, job_id, "SUCCESS", state["row_count"])


def record_quality_log(
    engine: Engine,
    check_name: str,
    check_date: object,
    status: str,
    error_count: int,
    detail: dict | list | None = None,
) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO data_quality_log (
                  check_name, check_date, status, error_count, detail
                )
                VALUES (:check_name, :check_date, :status, :error_count, CAST(:detail AS JSONB))
                """
            ),
            {
                "check_name": check_name,
                "check_date": parse_date(check_date),
                "status": status,
                "error_count": error_count,
                "detail": json.dumps(detail or {}, ensure_ascii=False),
            },
        )
