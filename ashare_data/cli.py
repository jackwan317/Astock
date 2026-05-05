from __future__ import annotations

import argparse
import json
from datetime import datetime

from ashare_data.config import get_settings
from ashare_data.jobs.backfill_history import backfill_p0_by_trade_date, backfill_stock_history
from ashare_data.jobs.quality_check import run_quality_checks
from ashare_data.jobs.sync_free_sources import (
    sync_ak_stock_pool_daily_bundle,
    sync_ak_trade_calendar,
    sync_free_base,
    sync_free_stock_st,
)
from ashare_data.jobs.sync_p0_daily import (
    default_calendar_range,
    sync_adj_factor,
    sync_all_index_daily,
    sync_daily_basic,
    sync_limit_price,
    sync_p0_for_trade_date,
    sync_stock_basic,
    sync_stock_daily,
    sync_stock_st,
    sync_suspend,
    sync_trade_calendar,
)
from ashare_data.jobs.sync_p1_daily import (
    sync_ak_cninfo_announcement,
    sync_ak_lhb,
    sync_ak_stock_daily,
    sync_announcement,
    sync_financial_indicator,
    sync_hsgt_moneyflow,
    sync_margin_detail,
    sync_moneyflow,
    sync_p1_for_trade_date,
    sync_repurchase,
    sync_top_inst,
    sync_top_list,
)
from ashare_data.storage.db import get_engine, init_database


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def _csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _print(value) -> None:
    if hasattr(value, "__dict__"):
        value = value.__dict__
    if isinstance(value, list):
        value = [item.__dict__ if hasattr(item, "__dict__") else item for item in value]
    print(json.dumps(value, ensure_ascii=False, default=str, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ashare-data")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="初始化 PostgreSQL 表结构")

    p0 = sub.add_parser("sync-p0", help="同步 P0 数据")
    p0.add_argument("--task", required=True, choices=[
        "all",
        "calendar",
        "stock-basic",
        "stock-st",
        "daily",
        "daily-basic",
        "adj-factor",
        "limit-price",
        "suspend",
        "index-daily",
    ])
    p0.add_argument("--date", default=_today(), help="交易日，格式 YYYYMMDD")
    p0.add_argument("--start-date")
    p0.add_argument("--end-date")
    p0.add_argument("--ts-code")
    p0.add_argument("--index-code")
    p0.add_argument("--force", action="store_true")

    p1 = sub.add_parser("sync-p1", help="同步 P1 数据")
    p1.add_argument("--task", required=True, choices=[
        "all",
        "financial",
        "announcement",
        "repurchase",
        "moneyflow",
        "hsgt-moneyflow",
        "margin-detail",
        "top-list",
        "top-inst",
        "ak-stock-daily",
        "ak-cninfo-announcement",
        "ak-lhb",
    ])
    p1.add_argument("--date", default=_today(), help="交易日/公告日，格式 YYYYMMDD")
    p1.add_argument("--start-date")
    p1.add_argument("--end-date")
    p1.add_argument("--ts-code")
    p1.add_argument("--symbol")
    p1.add_argument("--period")
    p1.add_argument("--category", default="")
    p1.add_argument("--force", action="store_true")

    free = sub.add_parser("sync-free", help="用 AKShare/本地规则同步免费源基础数据")
    free.add_argument("--task", required=True, choices=["base", "calendar", "st", "daily"])
    free.add_argument("--date", default=_today(), help="ST 标记日期，格式 YYYYMMDD")
    free.add_argument("--start-date", help="开始日期，格式 YYYYMMDD")
    free.add_argument("--end-date", help="结束日期，格式 YYYYMMDD")
    free.add_argument("--symbols", help="逗号分隔股票代码；不填则使用 dwd_stock_basic 全部上市股票")
    free.add_argument("--limit", type=int, help="最多处理多少只股票，适合先小批量试跑")
    free.add_argument("--sleep-seconds", type=float, default=0.2, help="每只股票之间的暂停秒数")
    free.add_argument("--force", action="store_true")

    backfill = sub.add_parser("backfill-p0", help="按交易日回补 P0 数据")
    backfill.add_argument("--start-date", required=True)
    backfill.add_argument("--end-date", required=True)
    backfill.add_argument("--interfaces", default="daily,daily_basic,adj_factor,limit_price,suspend,index_daily")
    backfill.add_argument("--force", action="store_true")

    backfill_stock = sub.add_parser("backfill-stock", help="按股票回补日线和复权因子")
    backfill_stock.add_argument("--ts-codes", required=True, help="逗号分隔，如 000001.SZ,600000.SH")
    backfill_stock.add_argument("--start-date", required=True)
    backfill_stock.add_argument("--end-date", required=True)
    backfill_stock.add_argument("--interfaces", default="daily,adj_factor")
    backfill_stock.add_argument("--force", action="store_true")

    qc = sub.add_parser("quality-check", help="运行数据质量检查")
    qc.add_argument("--date", default=_today())
    qc.add_argument("--warning-ratio", type=float, default=0.15)
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = get_settings()
    engine = get_engine(settings=settings)

    if args.command == "init-db":
        init_database(engine)
        _print({"status": "ok", "message": "database initialized"})
        return

    if args.command == "sync-p0":
        if args.task == "all":
            _print(sync_p0_for_trade_date(args.date, engine=engine, settings=settings, force=args.force))
        elif args.task == "calendar":
            start, end = (args.start_date, args.end_date) if args.start_date and args.end_date else default_calendar_range()
            _print({"rows": sync_trade_calendar(start, end, engine=engine, settings=settings, force=args.force)})
        elif args.task == "stock-basic":
            _print({"rows": sync_stock_basic(engine=engine, settings=settings, force=args.force)})
        elif args.task == "stock-st":
            _print({"rows": sync_stock_st(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "daily":
            _print({
                "rows": sync_stock_daily(
                    args.date if not args.ts_code else None,
                    ts_code=args.ts_code,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "daily-basic":
            _print({"rows": sync_daily_basic(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "adj-factor":
            _print({
                "rows": sync_adj_factor(
                    args.date if not args.ts_code else None,
                    ts_code=args.ts_code,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "limit-price":
            _print({"rows": sync_limit_price(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "suspend":
            _print({"rows": sync_suspend(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "index-daily":
            if args.index_code:
                _print({
                    "rows": sync_all_index_daily(
                        args.start_date or args.date,
                        args.end_date or args.date,
                        index_codes=[args.index_code],
                        engine=engine,
                        settings=settings,
                        force=args.force,
                    )
                })
            else:
                _print({
                    "rows": sync_all_index_daily(
                        args.start_date or args.date,
                        args.end_date or args.date,
                        engine=engine,
                        settings=settings,
                        force=args.force,
                    )
                })
        return

    if args.command == "sync-p1":
        if args.task == "all":
            _print(sync_p1_for_trade_date(args.date, engine=engine, settings=settings, force=args.force))
        elif args.task == "financial":
            _print({
                "rows": sync_financial_indicator(
                    ts_code=args.ts_code,
                    period=args.period,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "announcement":
            _print({"rows": sync_announcement(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "repurchase":
            _print({
                "rows": sync_repurchase(
                    args.start_date or args.date,
                    args.end_date or args.date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "moneyflow":
            _print({"rows": sync_moneyflow(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "hsgt-moneyflow":
            _print({
                "rows": sync_hsgt_moneyflow(
                    args.start_date or args.date,
                    args.end_date or args.date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "margin-detail":
            _print({"rows": sync_margin_detail(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "top-list":
            _print({"rows": sync_top_list(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "top-inst":
            _print({"rows": sync_top_inst(args.date, engine=engine, settings=settings, force=args.force)})
        elif args.task == "ak-stock-daily":
            if not args.symbol:
                parser.error("--symbol is required for ak-stock-daily")
            _print({
                "rows": sync_ak_stock_daily(
                    args.symbol,
                    args.start_date or args.date,
                    args.end_date or args.date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "ak-cninfo-announcement":
            if not args.symbol:
                parser.error("--symbol is required for ak-cninfo-announcement")
            _print({
                "rows": sync_ak_cninfo_announcement(
                    args.symbol,
                    args.start_date or args.date,
                    args.end_date or args.date,
                    args.category,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "ak-lhb":
            _print({"rows": sync_ak_lhb(args.date, engine=engine, settings=settings, force=args.force)})
        return

    if args.command == "sync-free":
        start_date = args.start_date or "20100101"
        end_date = args.end_date or f"{int(_today()[:4]) + 1}1231"
        if args.task == "base":
            _print(sync_free_base(args.date, start_date, end_date, engine=engine, settings=settings))
        elif args.task == "calendar":
            _print({
                "rows": sync_ak_trade_calendar(
                    start_date,
                    end_date,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            })
        elif args.task == "st":
            _print(sync_free_stock_st(args.date, engine=engine, settings=settings))
        elif args.task == "daily":
            if not args.start_date or not args.end_date:
                parser.error("--start-date and --end-date are required for sync-free --task daily")
            _print(
                sync_ak_stock_pool_daily_bundle(
                    args.start_date,
                    args.end_date,
                    symbols=_csv(args.symbols),
                    limit=args.limit,
                    sleep_seconds=args.sleep_seconds,
                    engine=engine,
                    settings=settings,
                    force=args.force,
                )
            )
        return

    if args.command == "backfill-p0":
        _print(
            backfill_p0_by_trade_date(
                args.start_date,
                args.end_date,
                interfaces=_csv(args.interfaces),
                engine=engine,
                settings=settings,
                force=args.force,
            )
        )
        return

    if args.command == "backfill-stock":
        _print(
            backfill_stock_history(
                _csv(args.ts_codes),
                args.start_date,
                args.end_date,
                interfaces=_csv(args.interfaces),
                engine=engine,
                settings=settings,
                force=args.force,
            )
        )
        return

    if args.command == "quality-check":
        _print(run_quality_checks(args.date, engine=engine, settings=settings, completeness_warning_ratio=args.warning_ratio))
        return
