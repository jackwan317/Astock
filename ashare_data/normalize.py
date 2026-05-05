from __future__ import annotations

from datetime import date, datetime
from typing import Iterable


class DataSchemaError(ValueError):
    """Raised when an upstream response misses required columns."""


INDEX_CODES = (
    "000001.SH",
    "399001.SZ",
    "399006.SZ",
    "000688.SH",
    "000300.SH",
    "000905.SH",
    "000852.SH",
    "000985.SH",
)


ANNOUNCEMENT_RULES: tuple[tuple[str, tuple[str, ...], str, int], ...] = (
    ("reduce_holding", ("减持", "拟减持", "被动减持"), "negative", 3),
    ("repurchase", ("回购", "股份回购"), "positive", 1),
    ("unlock", ("解禁", "限售股上市流通"), "negative", 2),
    ("performance_warning", ("业绩预告", "预亏", "预减", "亏损"), "negative", 3),
    ("risk_warning", ("风险提示", "退市风险", "其他风险警示"), "negative", 3),
    ("inquiry", ("问询函", "监管函", "关注函"), "negative", 2),
    ("major_contract", ("重大合同", "中标", "签订合同"), "positive", 1),
)


def to_ts_code(symbol: str) -> str:
    normalized = str(symbol).strip().upper()
    if "." in normalized:
        code, suffix = normalized.split(".", 1)
        if suffix in {"SH", "SZ", "BJ"} and len(code) == 6:
            return f"{code}.{suffix}"
        raise ValueError(f"unknown A-share symbol: {symbol}")

    code = normalized.zfill(6)
    if code.startswith(("60", "68", "9")):
        return f"{code}.SH"
    if code.startswith(("00", "30", "20")):
        return f"{code}.SZ"
    if code.startswith(("8", "4")):
        return f"{code}.BJ"
    raise ValueError(f"unknown A-share symbol: {symbol}")


def to_symbol(ts_code: str) -> str:
    return to_ts_code(ts_code).split(".", 1)[0]


def to_baostock_code(ts_code: str) -> str:
    code, exchange = to_ts_code(ts_code).split(".", 1)
    prefix = {"SH": "sh", "SZ": "sz", "BJ": "bj"}[exchange]
    return f"{prefix}.{code}"


def ak_market_from_symbol(symbol: str) -> str:
    code = to_symbol(symbol)
    if code.startswith(("60", "68")):
        return "sh"
    if code.startswith(("00", "30")):
        return "sz"
    if code.startswith(("8", "4")):
        return "bj"
    raise ValueError(f"unknown A-share symbol: {symbol}")


def parse_date(value: object) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none"}:
        return None

    for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:10] if fmt != "%Y%m%d" else text[:8], fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unsupported date value: {value}")


def yyyymmdd(value: object) -> str:
    parsed = parse_date(value)
    if parsed is None:
        raise ValueError("date value is required")
    return parsed.strftime("%Y%m%d")


def ensure_columns(columns: Iterable[str], required: Iterable[str], context: str) -> None:
    existing = set(columns)
    missing = [column for column in required if column not in existing]
    if missing:
        raise DataSchemaError(f"{context} missing required columns: {', '.join(missing)}")


def classify_announcement(title: object) -> tuple[str | None, str | None, int | None]:
    text = "" if title is None else str(title)
    for event_type, keywords, sentiment, risk_level in ANNOUNCEMENT_RULES:
        if any(keyword in text for keyword in keywords):
            return event_type, sentiment, risk_level
    return None, None, None


def st_type_from_name(name: object) -> str | None:
    text = "" if name is None else str(name).upper()
    if "*ST" in text:
        return "*ST"
    if "ST" in text:
        return "ST"
    return None


def convert_date_columns(df, columns: Iterable[str]):
    result = df.copy()
    for column in columns:
        if column in result.columns:
            result[column] = result[column].map(parse_date)
    return result


def add_source(df, source: str):
    result = df.copy()
    result["source"] = source
    return result
