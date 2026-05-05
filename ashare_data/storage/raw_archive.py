from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping

from ashare_data.config import Settings, get_settings


def _safe_part(value: object) -> str:
    text = str(value)
    return re.sub(r"[^0-9A-Za-z_.=-]+", "_", text)


def archive_raw(
    df,
    source: str,
    interface_name: str,
    partition: Mapping[str, object] | None = None,
    settings: Settings | None = None,
) -> Path:
    resolved_settings = settings or get_settings()
    base_dir = resolved_settings.raw_data_dir / source / interface_name
    base_dir.mkdir(parents=True, exist_ok=True)

    if partition:
        name = "__".join(f"{_safe_part(key)}={_safe_part(value)}" for key, value in partition.items())
    else:
        name = "snapshot"
    path = base_dir / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path
