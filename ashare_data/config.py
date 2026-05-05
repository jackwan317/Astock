from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - dependency is installed in normal runtime.
    load_dotenv = None


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    tushare_token: str | None
    raw_data_dir: Path
    tushare_retry_attempts: int = 3

    @classmethod
    def from_env(cls) -> "Settings":
        if load_dotenv is not None:
            load_dotenv()

        return cls(
            database_url=os.getenv("DATABASE_URL"),
            tushare_token=os.getenv("TUSHARE_TOKEN"),
            raw_data_dir=Path(os.getenv("RAW_DATA_DIR", "data/raw")),
            tushare_retry_attempts=int(os.getenv("TUSHARE_RETRY_ATTEMPTS", "3")),
        )

    def require_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError("DATABASE_URL is required. Set it in the environment or .env.")
        return self.database_url

    def require_tushare_token(self) -> str:
        if not self.tushare_token:
            raise RuntimeError("TUSHARE_TOKEN is required. Provide it via environment variables.")
        return self.tushare_token


def get_settings() -> Settings:
    return Settings.from_env()
