from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Callable

import pandas as pd
import streamlit as st

from ashare_data.config import get_settings
from ashare_data.jobs.backfill_history import backfill_p0_by_trade_date, backfill_stock_history
from ashare_data.jobs.quality_check import run_quality_checks
from ashare_data.jobs.sync_free_sources import sync_ak_stock_pool_daily_bundle, sync_free_base
from ashare_data.jobs.sync_p0_daily import (
    sync_adj_factor,
    sync_daily_basic,
    sync_limit_price,
    sync_p0_for_trade_date,
    sync_stock_basic,
    sync_stock_daily,
    sync_stock_st,
    sync_suspend,
)
from ashare_data.jobs.sync_p1_daily import (
    sync_announcement,
    sync_financial_indicator,
    sync_margin_detail,
    sync_moneyflow,
    sync_p1_for_trade_date,
    sync_repurchase,
    sync_top_inst,
    sync_top_list,
)
from ashare_data.normalize import to_ts_code
from ashare_data.storage.db import get_engine, init_database
from ashare_data.ui.jobs import JOB_MANAGER
from ashare_data.ui.queries import get_table_schema, list_stock_options, query_table, recent_job_logs
from ashare_data.ui.table_catalog import TABLE_CATALOG, column_label, get_table_info, table_names


st.set_page_config(page_title="A 股数据工作台", layout="wide")


def _ymd(value: date) -> str:
    return value.strftime("%Y%m%d")


@st.cache_resource(show_spinner=False)
def _engine():
    settings = get_settings()
    return get_engine(settings=settings)


def _make_task(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Callable[[], Any]:
    def run() -> Any:
        settings = get_settings()
        engine = get_engine(settings=settings)
        return func(*args, engine=engine, settings=settings, **kwargs)

    return run


def _submit(name: str, task: Callable[[], Any]) -> None:
    job = JOB_MANAGER.submit(name, task)
    st.success(f"任务已提交：{job['job_id']}")


def _display_jobs(engine) -> None:
    st.subheader("前端任务")
    jobs = JOB_MANAGER.list_recent(20)
    if jobs:
        st.dataframe(pd.DataFrame(jobs), use_container_width=True, hide_index=True)
    else:
        st.info("暂无前端任务")

    st.subheader("采集日志")
    try:
        logs = recent_job_logs(engine, limit=20)
    except Exception as exc:
        st.warning(f"读取采集日志失败：{exc}")
        return
    if logs:
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
    else:
        st.info("暂无采集日志")


def _render_collection(engine) -> None:
    st.header("数据采集")
    mode = st.radio(
        "采集模式",
        ["基础操作", "单日采集", "定向采集", "批量采集", "质量检查"],
        horizontal=True,
        index=0,
    )

    if mode == "基础操作":
        col1, col2 = st.columns(2)
        with col1:
            if st.button("初始化数据库", use_container_width=True):
                _submit("初始化数据库", lambda: init_database(get_engine(settings=get_settings())))
        with col2:
            base_date = st.date_input("免费源基准日期", value=date.today(), key="free_base_date")
            start = st.date_input("日历开始日期", value=date.today() - timedelta(days=365), key="free_base_start")
            end = st.date_input("日历结束日期", value=date.today() + timedelta(days=365), key="free_base_end")
            if st.button("同步免费基础数据", use_container_width=True):
                _submit("同步免费基础数据", _make_task(sync_free_base, _ymd(base_date), _ymd(start), _ymd(end)))

    elif mode == "单日采集":
        trade_date = st.date_input("交易日期", value=date.today())
        source_group = st.radio("任务组", ["P0 全部", "P1 全部", "P0 指定任务", "P1 指定任务"], horizontal=True)
        force = st.checkbox("强制重跑", value=False)
        p0_tasks = {
            "股票基础信息": sync_stock_basic,
            "ST 股票": sync_stock_st,
            "日线行情": sync_stock_daily,
            "每日估值": sync_daily_basic,
            "复权因子": sync_adj_factor,
            "涨跌停": sync_limit_price,
            "停复牌": sync_suspend,
        }
        p1_tasks = {
            "财务指标": sync_financial_indicator,
            "公告": sync_announcement,
            "回购": sync_repurchase,
            "资金流": sync_moneyflow,
            "融资融券": sync_margin_detail,
            "龙虎榜": sync_top_list,
            "机构席位": sync_top_inst,
        }
        if source_group == "P0 全部":
            if st.button("启动 P0 全部", use_container_width=True):
                _submit("P0 全部采集", _make_task(sync_p0_for_trade_date, _ymd(trade_date), force=force))
        elif source_group == "P1 全部":
            if st.button("启动 P1 全部", use_container_width=True):
                _submit("P1 全部采集", _make_task(sync_p1_for_trade_date, _ymd(trade_date), force=force))
        elif source_group == "P0 指定任务":
            selected = st.multiselect("P0 任务", list(p0_tasks), default=["日线行情", "每日估值"])
            if st.button("启动 P0 指定任务", use_container_width=True):
                def run_selected() -> dict[str, Any]:
                    settings = get_settings()
                    db_engine = get_engine(settings=settings)
                    results: dict[str, Any] = {}
                    for label in selected:
                        func = p0_tasks[label]
                        if label == "股票基础信息":
                            results[label] = func(engine=db_engine, settings=settings, force=force)
                        else:
                            results[label] = func(_ymd(trade_date), engine=db_engine, settings=settings, force=force)
                    return results

                _submit("P0 指定任务采集", run_selected)
        else:
            selected = st.multiselect("P1 任务", list(p1_tasks), default=["资金流", "融资融券"])
            if st.button("启动 P1 指定任务", use_container_width=True):
                def run_selected() -> dict[str, Any]:
                    settings = get_settings()
                    db_engine = get_engine(settings=settings)
                    results: dict[str, Any] = {}
                    for label in selected:
                        func = p1_tasks[label]
                        if label == "财务指标":
                            results[label] = func(start_date=_ymd(trade_date), end_date=_ymd(trade_date), engine=db_engine, settings=settings, force=force)
                        elif label == "回购":
                            results[label] = func(_ymd(trade_date), _ymd(trade_date), engine=db_engine, settings=settings, force=force)
                        else:
                            results[label] = func(_ymd(trade_date), engine=db_engine, settings=settings, force=force)
                    return results

                _submit("P1 指定任务采集", run_selected)

    elif mode == "定向采集":
        keyword = st.text_input("股票搜索", value="")
        stock_rows = list_stock_options(engine, keyword=keyword, limit=100)
        options = [f"{row['ts_code']} {row['name']}" for row in stock_rows]
        selected_stock = st.selectbox("股票", options) if options else None
        if selected_stock is None:
            st.warning("未找到可选股票")
        start = st.date_input("开始日期", value=date.today() - timedelta(days=30), key="target_start")
        end = st.date_input("结束日期", value=date.today(), key="target_end")
        force = st.checkbox("强制重跑", value=False, key="target_force")
        items = st.multiselect("数据项", ["日线行情", "复权因子", "财务指标"], default=["日线行情", "复权因子"])
        if st.button("启动定向采集", use_container_width=True, disabled=not selected_stock):
            ts_code = selected_stock.split(" ", 1)[0]

            def run_targeted() -> dict[str, Any]:
                settings = get_settings()
                db_engine = get_engine(settings=settings)
                results: dict[str, Any] = {}
                if "日线行情" in items:
                    results["日线行情"] = sync_stock_daily(
                        ts_code=to_ts_code(ts_code),
                        start_date=_ymd(start),
                        end_date=_ymd(end),
                        engine=db_engine,
                        settings=settings,
                        force=force,
                    )
                if "复权因子" in items:
                    results["复权因子"] = sync_adj_factor(
                        ts_code=to_ts_code(ts_code),
                        start_date=_ymd(start),
                        end_date=_ymd(end),
                        engine=db_engine,
                        settings=settings,
                        force=force,
                    )
                if "财务指标" in items:
                    results["财务指标"] = sync_financial_indicator(
                        ts_code=to_ts_code(ts_code),
                        start_date=_ymd(start),
                        end_date=_ymd(end),
                        engine=db_engine,
                        settings=settings,
                        force=force,
                    )
                return results

            _submit(f"定向采集 {ts_code}", run_targeted)

    elif mode == "批量采集":
        source = st.radio("批量来源", ["免费源日线", "Tushare P0 回补"], horizontal=True)
        start = st.date_input("开始日期", value=date.today() - timedelta(days=30), key="batch_start")
        end = st.date_input("结束日期", value=date.today(), key="batch_end")
        force = st.checkbox("强制重跑", value=False, key="batch_force")
        if source == "免费源日线":
            workers = st.number_input("并发数", min_value=1, max_value=16, value=4, step=1)
            sleep_seconds = st.number_input("单股间隔秒数", min_value=0.0, max_value=10.0, value=0.1, step=0.05)
            limit = st.number_input("试跑股票数", min_value=0, max_value=10000, value=0, step=10)
            symbols = st.text_input("指定股票代码，逗号分隔", value="")
            if st.button("启动免费源批量采集", use_container_width=True):
                symbol_list = [item.strip() for item in symbols.split(",") if item.strip()]
                _submit(
                    "免费源批量日线采集",
                    _make_task(
                        sync_ak_stock_pool_daily_bundle,
                        _ymd(start),
                        _ymd(end),
                        symbols=symbol_list,
                        limit=int(limit) or None,
                        sleep_seconds=float(sleep_seconds),
                        workers=int(workers),
                        force=force,
                    ),
                )
        else:
            interfaces = st.multiselect(
                "P0 接口",
                ["daily", "daily_basic", "adj_factor", "limit_price", "suspend", "index_daily"],
                default=["daily", "daily_basic", "adj_factor"],
            )
            if st.button("启动 Tushare P0 回补", use_container_width=True):
                _submit(
                    "Tushare P0 时间段回补",
                    _make_task(backfill_p0_by_trade_date, _ymd(start), _ymd(end), interfaces=interfaces, force=force),
                )

    else:
        check_date = st.date_input("检查日期", value=date.today())
        warning_ratio = st.slider("缺失告警阈值", min_value=0.0, max_value=1.0, value=0.15, step=0.01)
        if st.button("运行质量检查", use_container_width=True):
            _submit(
                "数据质量检查",
                _make_task(run_quality_checks, _ymd(check_date), completeness_warning_ratio=warning_ratio),
            )

    st.divider()
    _display_jobs(engine)


def _date_filter(prefix: str, label: str, available: set[str]) -> dict[str, Any]:
    if prefix not in available:
        return {}
    enabled = st.checkbox(label, value=False, key=f"{prefix}_enabled")
    if not enabled:
        return {}
    col1, col2 = st.columns(2)
    with col1:
        start = st.date_input(f"{label}开始", value=date.today() - timedelta(days=30), key=f"{prefix}_start")
    with col2:
        end = st.date_input(f"{label}结束", value=date.today(), key=f"{prefix}_end")
    return {f"{prefix}_start": start, f"{prefix}_end": end}


def _render_query(engine) -> None:
    st.header("数据查询")
    selected_table = st.selectbox("表", table_names(), format_func=lambda item: f"{item}｜{TABLE_CATALOG[item].title}")
    schema = get_table_schema(engine, selected_table)
    columns = {column.name for column in schema}
    info = get_table_info(selected_table)

    st.caption(f"{info.layer}｜{info.description}")
    filters: dict[str, Any] = {}

    cols = st.columns(4)
    if "ts_code" in columns:
        with cols[0]:
            filters["ts_code"] = st.text_input("股票代码", value="")
    if "symbol" in columns:
        with cols[1]:
            filters["symbol"] = st.text_input("数字代码", value="")
    if "index_code" in columns:
        with cols[0]:
            filters["index_code"] = st.text_input("指数代码", value="")
    if "name" in columns:
        with cols[2]:
            filters["name_keyword"] = st.text_input("名称关键词", value="")
    for column in ("status", "source", "event_type", "board_type", "side", "list_status"):
        if column in columns:
            with cols[3]:
                filters[column] = st.text_input(column_label(selected_table, column), value="")

    for date_column, label in (
        ("trade_date", "交易日期"),
        ("ann_date", "公告日期"),
        ("end_date", "报告期"),
        ("cal_date", "日历日期"),
        ("check_date", "检查日期"),
        ("effective_date", "生效日期"),
        ("list_date", "上市日期"),
    ):
        filters.update(_date_filter(date_column, label, columns))

    col1, col2, col3 = st.columns(3)
    with col1:
        limit = st.number_input("每页行数", min_value=10, max_value=5000, value=200, step=10)
    with col2:
        page = st.number_input("页码", min_value=1, max_value=100000, value=1, step=1)
    with col3:
        order_by = st.selectbox("排序字段", [column.name for column in schema])

    result = query_table(
        engine,
        selected_table,
        filters,
        limit=int(limit),
        offset=(int(page) - 1) * int(limit),
        order_by=order_by,
    )
    df = pd.DataFrame(result["rows"], columns=result["columns"])
    st.metric("匹配行数", result["total_count"])
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.download_button(
        "下载当前页 CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{selected_table}.csv",
        mime="text/csv",
        disabled=df.empty,
    )


def _render_catalog(engine) -> None:
    st.header("表结构字典")
    selected_table = st.selectbox("数据表", table_names(), format_func=lambda item: f"{TABLE_CATALOG[item].title} ({item})")
    info = get_table_info(selected_table)
    schema = get_table_schema(engine, selected_table)

    col1, col2, col3 = st.columns(3)
    col1.metric("数据层级", info.layer)
    col2.metric("主键", ", ".join(info.primary_key))
    col3.metric("常用筛选", ", ".join(info.common_filters) or "-")
    st.write(info.description)

    rows = [
        {
            "字段": column.name,
            "中文": column.label,
            "类型": column.data_type,
            "可空": "是" if column.nullable else "否",
            "默认值": column.default or "",
        }
        for column in schema
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_analysis_placeholder(engine) -> None:
    st.header("分析预留")
    col1, col2, col3 = st.columns(3)
    col1.selectbox("策略类型", ["均线交叉", "动量反转", "风险事件过滤", "自定义模型"])
    col2.date_input("回测开始", value=date.today() - timedelta(days=365))
    col3.date_input("回测结束", value=date.today())

    col4, col5, col6 = st.columns(3)
    col4.number_input("短周期", min_value=1, max_value=250, value=5)
    col5.number_input("长周期", min_value=2, max_value=500, value=20)
    col6.number_input("最大持仓数", min_value=1, max_value=200, value=10)

    st.button("运行分析", disabled=True, use_container_width=True)
    st.subheader("买卖点结果")
    st.dataframe(
        pd.DataFrame(columns=["ts_code", "name", "signal_date", "signal", "score", "reason"]),
        use_container_width=True,
        hide_index=True,
    )
    st.subheader("图表区域")
    st.line_chart(pd.DataFrame({"portfolio": [], "benchmark": []}))


def main() -> None:
    st.title("A 股数据工作台")
    try:
        engine = _engine()
    except Exception as exc:
        st.error(f"数据库连接不可用：{exc}")
        return

    tabs = st.tabs(["数据采集", "数据查询", "表结构字典", "分析预留"])
    with tabs[0]:
        _render_collection(engine)
    with tabs[1]:
        _render_query(engine)
    with tabs[2]:
        _render_catalog(engine)
    with tabs[3]:
        _render_analysis_placeholder(engine)


if __name__ == "__main__":
    main()
