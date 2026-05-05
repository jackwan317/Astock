from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine

from ashare_data.ui.table_catalog import TABLE_CATALOG, column_label, get_table_info


IDENTIFIER_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
MAX_LIMIT = 5000


@dataclass(frozen=True)
class ColumnInfo:
    name: str
    data_type: str
    nullable: bool
    default: str | None
    ordinal_position: int
    label: str


def _validate_identifier(identifier: str, allowed: set[str], kind: str) -> str:
    if not IDENTIFIER_RE.fullmatch(identifier) or identifier not in allowed:
        raise ValueError(f"Unsupported {kind}: {identifier}")
    return identifier


def validate_table_name(table_name: str) -> str:
    return _validate_identifier(table_name, set(TABLE_CATALOG), "table")


def _quote(identifier: str) -> str:
    if not IDENTIFIER_RE.fullmatch(identifier):
        raise ValueError(f"Unsafe identifier: {identifier}")
    return f'"{identifier}"'


def get_table_schema(engine: "Engine", table_name: str) -> list[ColumnInfo]:
    from sqlalchemy import text

    table = validate_table_name(table_name)
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                """
                SELECT column_name, data_type, is_nullable, column_default, ordinal_position
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = :table_name
                ORDER BY ordinal_position
                """
            ),
            {"table_name": table},
        ).mappings().all()

    return [
        ColumnInfo(
            name=row["column_name"],
            data_type=row["data_type"],
            nullable=row["is_nullable"] == "YES",
            default=row["column_default"],
            ordinal_position=int(row["ordinal_position"]),
            label=column_label(table, row["column_name"]),
        )
        for row in rows
    ]


def list_stock_options(engine: "Engine", keyword: str = "", limit: int = 100) -> list[dict[str, str]]:
    from sqlalchemy import text

    safe_limit = max(1, min(limit, 500))
    pattern = f"%{keyword.strip()}%" if keyword else "%"
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                """
                SELECT ts_code, symbol, name
                FROM dwd_stock_basic
                WHERE list_status = 'L'
                  AND (:keyword = '' OR ts_code ILIKE :pattern OR symbol ILIKE :pattern OR name ILIKE :pattern)
                ORDER BY symbol
                LIMIT :limit
                """
            ),
            {"keyword": keyword.strip(), "pattern": pattern, "limit": safe_limit},
        ).mappings().all()
    return [dict(row) for row in rows]


def recent_job_logs(engine: "Engine", limit: int = 20) -> list[dict[str, Any]]:
    from sqlalchemy import text

    safe_limit = max(1, min(limit, 100))
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, job_name, source, interface_name, trade_date, started_at,
                       finished_at, status, row_count, error_message
                FROM ingestion_job_log
                ORDER BY id DESC
                LIMIT :limit
                """
            ),
            {"limit": safe_limit},
        ).mappings().all()
    return [dict(row) for row in rows]


def _normalize_filters(filters: dict[str, Any], available_columns: set[str]) -> tuple[list[str], dict[str, Any], dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    applied: dict[str, Any] = {}

    for column in ("ts_code", "symbol", "index_code", "board_code", "board_type", "exchange", "source", "status", "interface_name", "event_type", "suspend_type", "side", "check_name", "list_status"):
        value = filters.get(column)
        if value not in (None, "") and column in available_columns:
            _validate_identifier(column, available_columns, "column")
            clauses.append(f"{_quote(column)} = :{column}")
            params[column] = value
            applied[column] = value

    name_keyword = filters.get("name_keyword")
    if name_keyword and "name" in available_columns:
        clauses.append('"name" ILIKE :name_keyword')
        params["name_keyword"] = f"%{name_keyword}%"
        applied["name_keyword"] = name_keyword

    for date_column in ("trade_date", "ann_date", "end_date", "cal_date", "check_date", "effective_date", "list_date"):
        if date_column not in available_columns:
            continue
        start_key = f"{date_column}_start"
        end_key = f"{date_column}_end"
        if filters.get(start_key):
            clauses.append(f"{_quote(date_column)} >= :{start_key}")
            params[start_key] = filters[start_key]
            applied[start_key] = filters[start_key]
        if filters.get(end_key):
            clauses.append(f"{_quote(date_column)} <= :{end_key}")
            params[end_key] = filters[end_key]
            applied[end_key] = filters[end_key]

    return clauses, params, applied


def build_table_query(
    table_name: str,
    available_columns: set[str],
    filters: dict[str, Any] | None = None,
    *,
    limit: int = 100,
    offset: int = 0,
    order_by: str | None = None,
) -> tuple[str, str, dict[str, Any], dict[str, Any]]:
    table = validate_table_name(table_name)
    info = get_table_info(table)
    filters = filters or {}
    clauses, params, applied = _normalize_filters(filters, available_columns)

    if order_by is None:
        preferred = [column for column in (*info.primary_key, "trade_date", "ann_date", "cal_date", "id") if column in available_columns]
        order_by = preferred[-1] if preferred else sorted(available_columns)[0]
    _validate_identifier(order_by, available_columns, "column")

    safe_limit = max(1, min(limit, MAX_LIMIT))
    safe_offset = max(0, offset)
    params["limit"] = safe_limit
    params["offset"] = safe_offset

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    table_sql = _quote(table)
    order_sql = _quote(order_by)
    data_sql = f"SELECT * FROM {table_sql}{where_sql} ORDER BY {order_sql} DESC LIMIT :limit OFFSET :offset"
    count_sql = f"SELECT COUNT(*) FROM {table_sql}{where_sql}"
    return data_sql, count_sql, params, applied


def query_table(
    engine: "Engine",
    table_name: str,
    filters: dict[str, Any] | None = None,
    *,
    limit: int = 100,
    offset: int = 0,
    order_by: str | None = None,
) -> dict[str, Any]:
    from sqlalchemy import text

    schema = get_table_schema(engine, table_name)
    if not schema:
        raise ValueError(f"Table does not exist or has no columns: {table_name}")
    columns = [column.name for column in schema]
    data_sql, count_sql, params, applied = build_table_query(
        table_name,
        set(columns),
        filters,
        limit=limit,
        offset=offset,
        order_by=order_by,
    )
    with engine.begin() as conn:
        rows = conn.execute(text(data_sql), params).mappings().all()
        count_params = {key: value for key, value in params.items() if key not in {"limit", "offset"}}
        total_count = int(conn.execute(text(count_sql), count_params).scalar_one())

    return {
        "rows": [dict(row) for row in rows],
        "columns": columns,
        "total_count": total_count,
        "applied_filters": applied,
    }
