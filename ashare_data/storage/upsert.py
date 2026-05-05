from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(value != value)
    except TypeError:
        return False


def _prepare_records(rows: Iterable[dict[str, Any]], allowed_columns: set[str]) -> list[dict[str, Any]]:
    prepared: list[dict[str, Any]] = []
    for row in rows:
        clean_row = {
            key: (None if _is_missing(value) else value)
            for key, value in row.items()
            if key in allowed_columns
        }
        if clean_row:
            prepared.append(clean_row)
    return prepared


def upsert_dataframe(
    engine: "Engine",
    df,
    table_name: str,
    conflict_columns: list[str],
    update_columns: list[str] | None = None,
    chunk_size: int = 1000,
) -> int:
    from sqlalchemy import MetaData, Table
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    if df is None or df.empty:
        return 0

    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=engine)
    table_columns = {column.name for column in table.columns}
    records = _prepare_records(df.to_dict("records"), table_columns)
    if not records:
        return 0

    if not set(conflict_columns).issubset(table_columns):
        missing = sorted(set(conflict_columns) - table_columns)
        raise ValueError(f"{table_name} conflict columns not in table: {', '.join(missing)}")

    if update_columns is None:
        update_columns = [
            column.name
            for column in table.columns
            if column.name not in set(conflict_columns)
            and not column.primary_key
        ]
    update_columns = [column for column in update_columns if column in table_columns]

    affected = 0
    with engine.begin() as conn:
        for start in range(0, len(records), chunk_size):
            batch = records[start : start + chunk_size]
            statement = pg_insert(table).values(batch)
            assignments = {
                column: getattr(statement.excluded, column)
                for column in update_columns
                if column not in conflict_columns
            }
            if "updated_at" in table_columns and "updated_at" not in assignments:
                assignments["updated_at"] = datetime.utcnow()

            if assignments:
                statement = statement.on_conflict_do_update(
                    index_elements=conflict_columns,
                    set_=assignments,
                )
            else:
                statement = statement.on_conflict_do_nothing(index_elements=conflict_columns)

            result = conn.execute(statement)
            affected += result.rowcount or len(batch)

    return affected
