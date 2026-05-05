from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ashare_data.config import Settings
from ashare_data.normalize import parse_date
from ashare_data.storage.db import get_engine, record_quality_log


@dataclass(frozen=True)
class QualityResult:
    check_name: str
    status: str
    error_count: int
    detail: dict


def _engine(engine: Engine | None, settings: Settings | None) -> Engine:
    return engine or get_engine(settings=settings)


def _count(engine: Engine, sql: str, params: dict) -> int:
    with engine.begin() as conn:
        return int(conn.execute(text(sql), params).scalar_one())


def run_quality_checks(
    check_date: object,
    *,
    engine: Engine | None = None,
    settings: Settings | None = None,
    completeness_warning_ratio: float = 0.15,
) -> list[QualityResult]:
    db_engine = _engine(engine, settings)
    parsed_date = parse_date(check_date)
    params = {"check_date": parsed_date, "warning_ratio": completeness_warning_ratio}

    specs = [
        (
            "daily_price_valid",
            """
            SELECT COUNT(*)
            FROM dwd_stock_daily
            WHERE trade_date = :check_date
              AND (
                high < low
                OR open < 0
                OR high < 0
                OR low < 0
                OR close < 0
                OR pre_close < 0
              )
            """,
        ),
        (
            "daily_volume_valid",
            """
            SELECT COUNT(*)
            FROM dwd_stock_daily
            WHERE trade_date = :check_date
              AND (vol < 0 OR amount < 0)
            """,
        ),
        (
            "adj_factor_missing",
            """
            SELECT COUNT(*)
            FROM dwd_stock_daily d
            LEFT JOIN dwd_adj_factor a
              ON a.ts_code = d.ts_code
             AND a.trade_date = d.trade_date
            WHERE d.trade_date = :check_date
              AND a.ts_code IS NULL
            """,
        ),
        (
            "limit_price_missing",
            """
            SELECT COUNT(*)
            FROM dwd_stock_daily d
            LEFT JOIN dwd_limit_price l
              ON l.ts_code = d.ts_code
             AND l.trade_date = d.trade_date
            WHERE d.trade_date = :check_date
              AND (l.ts_code IS NULL OR l.up_limit IS NULL OR l.down_limit IS NULL)
            """,
        ),
        (
            "suspend_unexplained_missing_daily",
            """
            WITH active_stock AS (
              SELECT ts_code
              FROM dwd_stock_basic
              WHERE list_status = 'L'
                AND (list_date IS NULL OR list_date <= :check_date)
                AND (delist_date IS NULL OR delist_date > :check_date)
            )
            SELECT COUNT(*)
            FROM active_stock s
            LEFT JOIN dwd_stock_daily d
              ON d.ts_code = s.ts_code
             AND d.trade_date = :check_date
            LEFT JOIN dwd_suspend sp
              ON sp.ts_code = s.ts_code
             AND sp.trade_date = :check_date
             AND sp.suspend_type = 'S'
            WHERE d.ts_code IS NULL
              AND sp.ts_code IS NULL
            """,
        ),
    ]

    results: list[QualityResult] = []
    for check_name, sql in specs:
        error_count = _count(db_engine, sql, params)
        result = QualityResult(
            check_name=check_name,
            status="PASS" if error_count == 0 else "WARN",
            error_count=error_count,
            detail={"check_date": str(parsed_date)},
        )
        record_quality_log(
            db_engine,
            check_name=result.check_name,
            check_date=parsed_date,
            status=result.status,
            error_count=result.error_count,
            detail=result.detail,
        )
        results.append(result)

    completeness = _daily_completeness(db_engine, parsed_date, completeness_warning_ratio)
    record_quality_log(
        db_engine,
        check_name=completeness.check_name,
        check_date=parsed_date,
        status=completeness.status,
        error_count=completeness.error_count,
        detail=completeness.detail,
    )
    results.append(completeness)
    return results


def _daily_completeness(
    engine: Engine,
    check_date,
    warning_ratio: float,
) -> QualityResult:
    with engine.begin() as conn:
        row = conn.execute(
            text(
                """
                WITH active_stock AS (
                  SELECT COUNT(*) AS active_count
                  FROM dwd_stock_basic
                  WHERE list_status = 'L'
                    AND (list_date IS NULL OR list_date <= :check_date)
                    AND (delist_date IS NULL OR delist_date > :check_date)
                ),
                daily_count AS (
                  SELECT COUNT(*) AS daily_count
                  FROM dwd_stock_daily
                  WHERE trade_date = :check_date
                )
                SELECT active_count, daily_count
                FROM active_stock CROSS JOIN daily_count
                """
            ),
            {"check_date": check_date},
        ).one()

    active_count = int(row.active_count or 0)
    daily_count = int(row.daily_count or 0)
    missing_count = max(active_count - daily_count, 0)
    ratio = missing_count / active_count if active_count else 0
    status = "PASS" if ratio <= warning_ratio else "WARN"
    return QualityResult(
        check_name="daily_completeness",
        status=status,
        error_count=missing_count,
        detail={
            "check_date": str(check_date),
            "active_count": active_count,
            "daily_count": daily_count,
            "missing_count": missing_count,
            "missing_ratio": ratio,
            "warning_ratio": warning_ratio,
        },
    )
