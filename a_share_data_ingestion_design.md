# A 股量化数据采集与入库设计文档 V1

> 目标：先完成可落地的数据底座。程序每天自动获取 A 股研究所需数据，清洗后写入数据库，为后续回测、模型训练、信号输出服务。
>
> 当前版本范围：日频数据为主，盘后更新，不接实盘交易，不接 Level-2。

## 1. 总体方案

第一阶段采用“三层数据源”：

| 层级 | 数据源 | 用途 | 获取方式 | 说明 |
|---|---|---|---|---|
| 主数据源 | Tushare Pro | 股票基础、交易日历、日线、复权因子、估值、涨跌停、停复牌、财务、资金流、两融、龙虎榜、公告 | Python SDK/API | 第一阶段主源，字段稳定，适合自动化 |
| 备数据源 | AKShare | 行业/概念板块、巨潮公告、东方财富/同花顺公开数据补充 | Python 包 | 免费，覆盖面广，但字段可能随网页变化 |
| 兜底源 | BaoStock | 历史 K 线、估值、ST 字段备份 | Python 包 | 免费，可用于校验和补历史 |

推荐数据库：

```text
PostgreSQL 16+
```

开发阶段如果只做本地研究，也可以同时把原始数据归档成 Parquet：

```text
data/raw/{source}/{interface}/{date}.parquet
```

但主数据库仍建议用 PostgreSQL，便于后续做任务调度、服务接口、数据质量检查和前端查询。

## 2. 环境与依赖

### 2.1 Python 依赖

```bash
pip install tushare akshare baostock pandas sqlalchemy psycopg2-binary python-dotenv tenacity loguru
```

### 2.2 环境变量

Tushare Token 必须通过环境变量提供，不允许写进代码、配置文件或日志。

```bash
export TUSHARE_TOKEN="your_token"
export DATABASE_URL="postgresql+psycopg2://user:password@localhost:5432/ashare"
```

### 2.3 代码目录建议

```text
ashare_data/
  collectors/
    tushare_collector.py
    akshare_collector.py
    baostock_collector.py
  storage/
    db.py
    upsert.py
    raw_archive.py
  jobs/
    sync_p0_daily.py
    sync_p1_daily.py
    backfill_history.py
    quality_check.py
  config.py
  normalize.py
  cli.py
```

## 3. 数据接口清单

### 3.1 P0 必须采集数据

P0 是模型验证前必须稳定入库的数据。

| 数据 | 主源接口 | 备源接口 | 更新频率 | 入库表 |
|---|---|---|---|---|
| 股票基础信息 | Tushare `stock_basic` | AKShare `stock_info_a_code_name` | 每日或每周 | `dwd_stock_basic` |
| ST 股票列表 | Tushare `stock_st` | BaoStock K 线字段 `isST` | 每日 09:30 后 | `dwd_stock_st` |
| 交易日历 | Tushare `trade_cal` | AKShare `tool_trade_date_hist_sina` | 每年预拉 + 每日校验 | `dwd_trade_calendar` |
| A 股日线行情 | Tushare `daily` | AKShare `stock_zh_a_hist` / BaoStock `query_history_k_data_plus` | 每交易日 16:30 后 | `dwd_stock_daily` |
| 每日估值与流动性 | Tushare `daily_basic` | BaoStock K 线字段 `turn/peTTM/pbMRQ/psTTM` | 每交易日 17:00 后 | `dwd_daily_basic` |
| 复权因子 | Tushare `adj_factor` | AKShare `stock_zh_a_hist(adjust="qfq")` 仅校验 | 每交易日 09:30 后 + 盘后复查 | `dwd_adj_factor` |
| 涨跌停价格 | Tushare `stk_limit` | Tushare `limit_list_d` / AKShare 涨跌停池 | 每交易日 09:00 后 | `dwd_limit_price` |
| 停复牌 | Tushare `suspend_d` | 由当日行情缺失 + 公告辅助判断 | 每交易日 16:30 后 | `dwd_suspend` |
| 指数日线 | Tushare `index_daily` | AKShare `stock_zh_index_daily_*` | 每交易日 17:00 后 | `dwd_index_daily` |

### 3.2 P1 第二批采集数据

P1 用于提高模型质量和做风险过滤，建议在 P0 稳定后接入。

| 数据 | 主源接口 | 备源接口 | 更新频率 | 入库表 |
|---|---|---|---|---|
| 财务指标 | Tushare `fina_indicator` / `fina_indicator_vip` | AKShare `stock_financial_analysis_indicator` | 每日夜间增量 + 周末补全 | `dwd_financial_indicator` |
| 财报披露计划 | Tushare `disclosure_date` | AKShare `stock_report_disclosure` | 每日 | `dwd_disclosure_date` |
| 全量公告 | Tushare `anns_d` | AKShare `stock_zh_a_disclosure_report_cninfo` | 每日 20:00 后 | `dwd_announcement` |
| 股票回购 | Tushare `repurchase` | 公告标题规则提取 | 每日 | `dwd_repurchase` |
| 个股资金流 | Tushare `moneyflow` | AKShare `stock_individual_fund_flow` | 每交易日 18:00 后 | `dwd_moneyflow` |
| 沪深港通资金 | Tushare `moneyflow_hsgt` | AKShare 沪深港通相关接口 | 每交易日 20:00 后 | `dwd_hsgt_moneyflow` |
| 融资融券明细 | Tushare `margin_detail` | AKShare `stock_margin_detail_sse/szse` | 每交易日盘后 | `dwd_margin_detail` |
| 龙虎榜 | Tushare `top_list` / `top_inst` | AKShare `stock_lhb_detail_em` | 每交易日 18:00 后 | `dwd_top_list`, `dwd_top_inst` |
| 行业/概念板块 | AKShare `stock_board_industry_name_em`, `stock_board_industry_cons_em`, `stock_board_concept_name_em`, `stock_board_concept_cons_em` | Tushare 同花顺/东财板块接口，如 `moneyflow_ind_ths`, `moneyflow_ind_dc` | 每日 | `dwd_board`, `dwd_board_member`, `dwd_board_daily` |

## 4. 主源接口调用细节

以下是程序员可直接照着实现的接口说明。日期格式统一用 `YYYYMMDD`，入库前转为 `DATE`。

### 4.1 股票基础信息：`stock_basic`

用途：生成全市场股票池，过滤退市、暂停上市、北交所等。

官方接口：`pro.stock_basic`

建议调用：

```python
df = pro.stock_basic(
    exchange="",
    list_status="L",
    fields="ts_code,symbol,name,area,industry,market,exchange,list_date,delist_date,is_hs"
)
```

历史退市股票也要保存，用于避免幸存者偏差：

```python
df_delisted = pro.stock_basic(
    exchange="",
    list_status="D",
    fields="ts_code,symbol,name,area,industry,market,exchange,list_date,delist_date,is_hs"
)
```

字段映射：

| 源字段 | 目标字段 | 说明 |
|---|---|---|
| `ts_code` | `ts_code` | Tushare 标准代码，如 `000001.SZ` |
| `symbol` | `symbol` | 六位股票代码 |
| `name` | `name` | 股票名称 |
| `area` | `area` | 地域 |
| `industry` | `industry` | Tushare 行业 |
| `market` | `market` | 主板/创业板/科创板/北交所 |
| `exchange` | `exchange` | SSE/SZSE/BSE |
| `list_date` | `list_date` | 上市日期 |
| `delist_date` | `delist_date` | 退市日期 |
| `is_hs` | `is_hs` | 沪深港通标识 |

更新策略：

```text
每日 09:05 跑一次。
用 ts_code 做主键 upsert。
```

### 4.2 ST 股票列表：`stock_st`

用途：过滤 ST、*ST、风险警示板股票。

建议调用：

```python
df = pro.stock_st(
    trade_date="20260430",
    fields="ts_code,name,trade_date,type,type_name"
)
```

注意：

```text
Tushare stock_st 数据从 20160101 开始。
更早历史回测可用股票名称包含 ST/*ST 的方式粗略补充，但要标注 source='derived_name_rule'。
```

### 4.3 交易日历：`trade_cal`

用途：调度任务、判断交易日、寻找前一交易日。

建议调用：

```python
df = pro.trade_cal(
    exchange="",
    start_date="20100101",
    end_date="20261231",
    fields="exchange,cal_date,is_open,pretrade_date"
)
```

字段映射：

| 源字段 | 目标字段 |
|---|---|
| `exchange` | `exchange` |
| `cal_date` | `cal_date` |
| `is_open` | `is_open` |
| `pretrade_date` | `pretrade_date` |

更新策略：

```text
系统初始化时拉取 2010-01-01 到当前年份后一年的日历。
每天 09:00 校验未来 30 天是否存在。
```

### 4.4 日线行情：`daily`

用途：K 线、成交量、收益率、标签生成的核心数据。

建议增量调用方式，按交易日拉全市场：

```python
df = pro.daily(
    trade_date="20260430",
    fields="ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount"
)
```

历史回补方式：

```python
df = pro.daily(
    ts_code="000001.SZ",
    start_date="20100101",
    end_date="20260430",
    fields="ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount"
)
```

推荐策略：

```text
日常增量：按 trade_date 拉全市场。
历史初始化：按 ts_code 分股票拉，便于断点续传。
```

单位说明：

```text
vol: 手
amount: 千元
```

### 4.5 每日估值与流动性：`daily_basic`

用途：换手率、量比、市值、估值过滤。

建议调用：

```python
df = pro.daily_basic(
    trade_date="20260430",
    fields=(
        "ts_code,trade_date,turnover_rate,turnover_rate_f,volume_ratio,"
        "pe,pe_ttm,pb,ps,ps_ttm,dv_ratio,dv_ttm,"
        "total_share,float_share,free_share,total_mv,circ_mv"
    )
)
```

核心字段：

| 字段 | 说明 |
|---|---|
| `turnover_rate` | 换手率 |
| `turnover_rate_f` | 自由流通股换手率 |
| `volume_ratio` | 量比 |
| `pe_ttm` | 滚动市盈率 |
| `pb` | 市净率 |
| `total_mv` | 总市值，单位万元 |
| `circ_mv` | 流通市值，单位万元 |

### 4.6 复权因子：`adj_factor`

用途：计算前复权/后复权价格，避免除权除息造成收益率错误。

建议增量调用：

```python
df = pro.adj_factor(
    trade_date="20260430",
    fields="ts_code,trade_date,adj_factor"
)
```

历史回补：

```python
df = pro.adj_factor(
    ts_code="000001.SZ",
    start_date="20100101",
    end_date="20260430",
    fields="ts_code,trade_date,adj_factor"
)
```

前复权计算规则：

```text
qfq_close = close * adj_factor / latest_adj_factor
```

注意：

```text
latest_adj_factor 必须取研究时点可见的最新复权因子。
用于模型训练时，建议保存未复权价格和 adj_factor，在特征计算阶段动态生成前复权价格。
```

### 4.7 涨跌停价格：`stk_limit`

用途：回测中判断买不到、卖不出、涨跌停开板等 A 股交易约束。

建议调用：

```python
df = pro.stk_limit(
    trade_date="20260430",
    fields="trade_date,ts_code,pre_close,up_limit,down_limit"
)
```

更新策略：

```text
交易日 09:00 后先拉一次，用于盘前计划。
盘后再拉一次，保证入库完整。
```

### 4.8 停复牌：`suspend_d`

用途：过滤不可交易股票。

建议调用：

```python
df_suspend = pro.suspend_d(
    trade_date="20260430",
    suspend_type="S",
    fields="ts_code,trade_date,suspend_timing,suspend_type"
)

df_resume = pro.suspend_d(
    trade_date="20260430",
    suspend_type="R",
    fields="ts_code,trade_date,suspend_timing,suspend_type"
)
```

注意：

```text
如果某股票在 dwd_stock_basic 中是上市状态，但当日 dwd_stock_daily 无数据，需要结合 suspend_d 判断是否停牌。
不要把停牌日当成价格缺失直接删除。
```

### 4.9 指数日线：`index_daily`

用途：市场状态、指数趋势、相对强度。

第一版固定采集这些指数：

| 指数 | Tushare 代码 |
|---|---|
| 上证指数 | `000001.SH` |
| 深证成指 | `399001.SZ` |
| 创业板指 | `399006.SZ` |
| 科创 50 | `000688.SH` |
| 沪深 300 | `000300.SH` |
| 中证 500 | `000905.SH` |
| 中证 1000 | `000852.SH` |
| 中证全指 | `000985.SH` |

建议调用：

```python
df = pro.index_daily(
    ts_code="000300.SH",
    start_date="20200101",
    end_date="20260430",
    fields="ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount"
)
```

### 4.10 财务指标：`fina_indicator`

用途：基本面过滤，避免明显财务恶化股票。

建议调用：

```python
df = pro.fina_indicator(
    ts_code="600000.SH",
    start_date="20200101",
    end_date="20260430",
    fields=(
        "ts_code,ann_date,end_date,eps,roe,roe_dt,grossprofit_margin,"
        "netprofit_margin,profit_dedt,or_yoy,netprofit_yoy,"
        "debt_to_assets,ocfps"
    )
)
```

如果账号有权限，优先使用：

```python
df = pro.fina_indicator_vip(
    period="20260331",
    fields="ts_code,ann_date,end_date,roe,roe_dt,grossprofit_margin,netprofit_margin,or_yoy,netprofit_yoy,debt_to_assets,ocfps"
)
```

入库关键点：

```text
模型使用财务数据时，必须按 ann_date 判断可见性。
例如 2026-04-20 才公告的 2026Q1 财务数据，不能用于 2026-04-19 的训练样本。
```

### 4.11 公告：`anns_d`

用途：风险过滤和事件因子，比如减持、回购、解禁、业绩预告、退市风险。

建议调用：

```python
df = pro.anns_d(
    ann_date="20260430",
    fields="ann_date,ts_code,name,title,url,rec_time"
)
```

如果没有 Tushare 公告权限，使用 AKShare 巨潮公告接口：

```python
df = ak.stock_zh_a_disclosure_report_cninfo(
    symbol="000001",
    market="沪深京",
    category="",
    start_date="20260401",
    end_date="20260430"
)
```

公告事件分类规则第一版先用标题关键词：

| event_type | 标题关键词 |
|---|---|
| `reduce_holding` | 减持、拟减持、被动减持 |
| `repurchase` | 回购、股份回购 |
| `unlock` | 解禁、限售股上市流通 |
| `performance_warning` | 业绩预告、预亏、预减、亏损 |
| `risk_warning` | 风险提示、退市风险、其他风险警示 |
| `inquiry` | 问询函、监管函、关注函 |
| `major_contract` | 重大合同、中标、签订合同 |

### 4.12 股票回购：`repurchase`

用途：事件因子和风险/利好过滤。

建议调用：

```python
df = pro.repurchase(
    start_date="20260401",
    end_date="20260430",
    fields="ts_code,ann_date,end_date,proc,exp_date,vol,amount,high_limit,low_limit"
)
```

### 4.13 个股资金流：`moneyflow`

用途：大单/特大单净流入、资金行为辅助因子。

建议调用：

```python
df = pro.moneyflow(
    trade_date="20260430",
    fields=(
        "ts_code,trade_date,buy_sm_vol,buy_sm_amount,sell_sm_vol,sell_sm_amount,"
        "buy_md_vol,buy_md_amount,sell_md_vol,sell_md_amount,"
        "buy_lg_vol,buy_lg_amount,sell_lg_vol,sell_lg_amount,"
        "buy_elg_vol,buy_elg_amount,sell_elg_vol,sell_elg_amount,"
        "net_mf_vol,net_mf_amount"
    )
)
```

### 4.14 沪深港通资金：`moneyflow_hsgt`

用途：市场资金偏好，北向资金风险偏好。

建议调用：

```python
df = pro.moneyflow_hsgt(
    start_date="20260401",
    end_date="20260430",
    fields="trade_date,ggt_ss,ggt_sz,hgt,sgt,north_money,south_money"
)
```

### 4.15 融资融券：`margin_detail`

用途：融资余额变化、杠杆资金行为。

建议调用：

```python
df = pro.margin_detail(
    trade_date="20260430",
    fields="trade_date,ts_code,name,rzye,rqye,rzmre,rqyl,rzche,rqchl,rqmcl,rzrqye"
)
```

### 4.16 龙虎榜：`top_list` 和 `top_inst`

用途：短线情绪、机构席位、游资行为。

每日龙虎榜：

```python
df = pro.top_list(
    trade_date="20260430",
    fields=(
        "trade_date,ts_code,name,close,pct_change,turnover_rate,amount,"
        "l_sell,l_buy,l_amount,net_amount,net_rate,amount_rate,float_values,reason"
    )
)
```

机构明细：

```python
df = pro.top_inst(
    trade_date="20260430",
    fields="trade_date,ts_code,exalter,side,buy,buy_rate,sell,sell_rate,net_buy,reason"
)
```

## 5. AKShare 备源接口调用细节

AKShare 用于补充板块、巨潮公告，以及在 Tushare 接口缺权限时做兜底。

### 5.1 A 股历史行情

```python
df = ak.stock_zh_a_hist(
    symbol="000001",
    period="daily",
    start_date="20200101",
    end_date="20260430",
    adjust=""
)
```

字段通常包括：

```text
日期、股票代码、开盘、收盘、最高、最低、成交量、成交额、振幅、涨跌幅、涨跌额、换手率
```

映射到 `dwd_stock_daily` 时：

| AKShare 字段 | 目标字段 |
|---|---|
| `日期` | `trade_date` |
| `股票代码` | `symbol`，再转 `ts_code` |
| `开盘` | `open` |
| `收盘` | `close` |
| `最高` | `high` |
| `最低` | `low` |
| `成交量` | `vol` |
| `成交额` | `amount` |
| `涨跌幅` | `pct_chg` |
| `涨跌额` | `change` |

### 5.2 行业板块

行业板块列表：

```python
df = ak.stock_board_industry_name_em()
```

行业成分股：

```python
df = ak.stock_board_industry_cons_em(symbol="半导体")
```

概念板块列表：

```python
df = ak.stock_board_concept_name_em()
```

概念成分股：

```python
df = ak.stock_board_concept_cons_em(symbol="人工智能")
```

入库策略：

```text
板块列表写 dwd_board。
板块成分写 dwd_board_member。
每天全量刷新，保留 effective_date。
```

### 5.3 巨潮公告

```python
df = ak.stock_zh_a_disclosure_report_cninfo(
    symbol="000001",
    market="沪深京",
    category="风险提示",
    start_date="20260401",
    end_date="20260430"
)
```

可循环的 `category`：

```text
年报、半年报、一季报、三季报、业绩预告、权益分派、董事会、监事会、
股东大会、日常经营、公司治理、中介报告、首发、增发、股权激励、配股、
解禁、公司债、可转债、其他融资、股权变动、补充更正、澄清致歉、
风险提示、特别处理和退市、退市整理期
```

### 5.4 龙虎榜备源

```python
df = ak.stock_lhb_detail_em(date="20260430")
```

### 5.5 个股资金流备源

```python
df = ak.stock_individual_fund_flow(stock="000001", market="sz")
```

`market` 映射：

```text
股票代码 60/68 开头：sh
股票代码 00/30 开头：sz
股票代码 8/4 开头：bj
```

## 6. BaoStock 兜底接口调用细节

BaoStock 不需要 token，适合补历史 K 线和做数据校验。

登录：

```python
import baostock as bs

lg = bs.login()
```

历史 K 线：

```python
rs = bs.query_history_k_data_plus(
    "sh.600000",
    "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST",
    start_date="2020-01-01",
    end_date="2026-04-30",
    frequency="d",
    adjustflag="3"
)
```

代码映射：

```text
Tushare 600000.SH -> BaoStock sh.600000
Tushare 000001.SZ -> BaoStock sz.000001
```

登出：

```python
bs.logout()
```

## 7. 数据库表结构

### 7.1 股票基础信息

```sql
CREATE TABLE IF NOT EXISTS dwd_stock_basic (
  ts_code VARCHAR(16) PRIMARY KEY,
  symbol VARCHAR(8) NOT NULL,
  name VARCHAR(64) NOT NULL,
  area VARCHAR(64),
  industry VARCHAR(64),
  market VARCHAR(32),
  exchange VARCHAR(16),
  list_date DATE,
  delist_date DATE,
  is_hs VARCHAR(8),
  list_status VARCHAR(8) DEFAULT 'L',
  source VARCHAR(32) NOT NULL DEFAULT 'tushare',
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  updated_at TIMESTAMP NOT NULL DEFAULT now()
);
```

### 7.2 ST 股票列表

```sql
CREATE TABLE IF NOT EXISTS dwd_stock_st (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  name VARCHAR(64),
  st_type VARCHAR(32),
  type_name VARCHAR(64),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_stock_st_date ON dwd_stock_st(trade_date);
```

### 7.3 交易日历

```sql
CREATE TABLE IF NOT EXISTS dwd_trade_calendar (
  exchange VARCHAR(16) NOT NULL,
  cal_date DATE NOT NULL,
  is_open BOOLEAN NOT NULL,
  pretrade_date DATE,
  source VARCHAR(32) NOT NULL DEFAULT 'tushare',
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (exchange, cal_date)
);
```

### 7.4 股票日线

```sql
CREATE TABLE IF NOT EXISTS dwd_stock_daily (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  open NUMERIC(18,4),
  high NUMERIC(18,4),
  low NUMERIC(18,4),
  close NUMERIC(18,4),
  pre_close NUMERIC(18,4),
  change NUMERIC(18,4),
  pct_chg NUMERIC(18,6),
  vol NUMERIC(24,4),
  amount NUMERIC(24,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_stock_daily_date ON dwd_stock_daily(trade_date);
CREATE INDEX IF NOT EXISTS idx_stock_daily_code_date ON dwd_stock_daily(ts_code, trade_date DESC);
```

### 7.5 每日估值与流动性

```sql
CREATE TABLE IF NOT EXISTS dwd_daily_basic (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  turnover_rate NUMERIC(18,6),
  turnover_rate_f NUMERIC(18,6),
  volume_ratio NUMERIC(18,6),
  pe NUMERIC(18,6),
  pe_ttm NUMERIC(18,6),
  pb NUMERIC(18,6),
  ps NUMERIC(18,6),
  ps_ttm NUMERIC(18,6),
  dv_ratio NUMERIC(18,6),
  dv_ttm NUMERIC(18,6),
  total_share NUMERIC(24,4),
  float_share NUMERIC(24,4),
  free_share NUMERIC(24,4),
  total_mv NUMERIC(24,4),
  circ_mv NUMERIC(24,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_daily_basic_date ON dwd_daily_basic(trade_date);
```

### 7.6 复权因子

```sql
CREATE TABLE IF NOT EXISTS dwd_adj_factor (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  adj_factor NUMERIC(24,8) NOT NULL,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);
```

### 7.7 涨跌停价格

```sql
CREATE TABLE IF NOT EXISTS dwd_limit_price (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  pre_close NUMERIC(18,4),
  up_limit NUMERIC(18,4),
  down_limit NUMERIC(18,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_limit_price_date ON dwd_limit_price(trade_date);
```

### 7.8 停复牌

```sql
CREATE TABLE IF NOT EXISTS dwd_suspend (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  suspend_type VARCHAR(8) NOT NULL,
  suspend_timing VARCHAR(64),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date, suspend_type)
);
```

### 7.9 指数日线

```sql
CREATE TABLE IF NOT EXISTS dwd_index_daily (
  index_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  open NUMERIC(18,4),
  high NUMERIC(18,4),
  low NUMERIC(18,4),
  close NUMERIC(18,4),
  pre_close NUMERIC(18,4),
  change NUMERIC(18,4),
  pct_chg NUMERIC(18,6),
  vol NUMERIC(24,4),
  amount NUMERIC(24,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (index_code, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_index_daily_date ON dwd_index_daily(trade_date);
```

### 7.10 财务指标

```sql
CREATE TABLE IF NOT EXISTS dwd_financial_indicator (
  ts_code VARCHAR(16) NOT NULL,
  ann_date DATE NOT NULL,
  end_date DATE NOT NULL,
  eps NUMERIC(18,6),
  roe NUMERIC(18,6),
  roe_dt NUMERIC(18,6),
  grossprofit_margin NUMERIC(18,6),
  netprofit_margin NUMERIC(18,6),
  profit_dedt NUMERIC(24,4),
  or_yoy NUMERIC(18,6),
  netprofit_yoy NUMERIC(18,6),
  debt_to_assets NUMERIC(18,6),
  ocfps NUMERIC(18,6),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, end_date, ann_date)
);

CREATE INDEX IF NOT EXISTS idx_fin_indicator_ann_date ON dwd_financial_indicator(ann_date);
```

### 7.11 公告

```sql
CREATE TABLE IF NOT EXISTS dwd_announcement (
  id BIGSERIAL PRIMARY KEY,
  ts_code VARCHAR(16),
  symbol VARCHAR(8),
  name VARCHAR(64),
  ann_date DATE NOT NULL,
  rec_time TIMESTAMP,
  title TEXT NOT NULL,
  url TEXT,
  event_type VARCHAR(64),
  sentiment VARCHAR(16),
  risk_level SMALLINT,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  UNIQUE (ts_code, ann_date, title)
);

CREATE INDEX IF NOT EXISTS idx_announcement_code_date ON dwd_announcement(ts_code, ann_date);
CREATE INDEX IF NOT EXISTS idx_announcement_event_type ON dwd_announcement(event_type);
```

### 7.12 股票回购

```sql
CREATE TABLE IF NOT EXISTS dwd_repurchase (
  ts_code VARCHAR(16) NOT NULL,
  ann_date DATE NOT NULL,
  end_date DATE,
  proc VARCHAR(64),
  exp_date DATE,
  vol NUMERIC(24,4),
  amount NUMERIC(24,4),
  high_limit NUMERIC(18,4),
  low_limit NUMERIC(18,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, ann_date, proc)
);
```

### 7.13 个股资金流

```sql
CREATE TABLE IF NOT EXISTS dwd_moneyflow (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  buy_sm_vol NUMERIC(24,4),
  buy_sm_amount NUMERIC(24,4),
  sell_sm_vol NUMERIC(24,4),
  sell_sm_amount NUMERIC(24,4),
  buy_md_vol NUMERIC(24,4),
  buy_md_amount NUMERIC(24,4),
  sell_md_vol NUMERIC(24,4),
  sell_md_amount NUMERIC(24,4),
  buy_lg_vol NUMERIC(24,4),
  buy_lg_amount NUMERIC(24,4),
  sell_lg_vol NUMERIC(24,4),
  sell_lg_amount NUMERIC(24,4),
  buy_elg_vol NUMERIC(24,4),
  buy_elg_amount NUMERIC(24,4),
  sell_elg_vol NUMERIC(24,4),
  sell_elg_amount NUMERIC(24,4),
  net_mf_vol NUMERIC(24,4),
  net_mf_amount NUMERIC(24,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);
```

### 7.14 沪深港通资金

```sql
CREATE TABLE IF NOT EXISTS dwd_hsgt_moneyflow (
  trade_date DATE PRIMARY KEY,
  ggt_ss NUMERIC(24,4),
  ggt_sz NUMERIC(24,4),
  hgt NUMERIC(24,4),
  sgt NUMERIC(24,4),
  north_money NUMERIC(24,4),
  south_money NUMERIC(24,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now()
);
```

### 7.15 融资融券明细

```sql
CREATE TABLE IF NOT EXISTS dwd_margin_detail (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  name VARCHAR(64),
  rzye NUMERIC(24,4),
  rqye NUMERIC(24,4),
  rzmre NUMERIC(24,4),
  rqyl NUMERIC(24,4),
  rzche NUMERIC(24,4),
  rqchl NUMERIC(24,4),
  rqmcl NUMERIC(24,4),
  rzrqye NUMERIC(24,4),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);
```

### 7.16 龙虎榜

```sql
CREATE TABLE IF NOT EXISTS dwd_top_list (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  name VARCHAR(64),
  close NUMERIC(18,4),
  pct_change NUMERIC(18,6),
  turnover_rate NUMERIC(18,6),
  amount NUMERIC(24,4),
  l_sell NUMERIC(24,4),
  l_buy NUMERIC(24,4),
  l_amount NUMERIC(24,4),
  net_amount NUMERIC(24,4),
  net_rate NUMERIC(18,6),
  amount_rate NUMERIC(18,6),
  float_values NUMERIC(24,4),
  reason TEXT,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date, reason)
);

CREATE TABLE IF NOT EXISTS dwd_top_inst (
  id BIGSERIAL PRIMARY KEY,
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  exalter TEXT,
  side VARCHAR(8),
  buy NUMERIC(24,4),
  buy_rate NUMERIC(18,6),
  sell NUMERIC(24,4),
  sell_rate NUMERIC(18,6),
  net_buy NUMERIC(24,4),
  reason TEXT,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_top_inst_code_date ON dwd_top_inst(ts_code, trade_date);
```

### 7.17 板块与成分

```sql
CREATE TABLE IF NOT EXISTS dwd_board (
  board_code VARCHAR(32) NOT NULL,
  board_name VARCHAR(128) NOT NULL,
  board_type VARCHAR(32) NOT NULL,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (board_code, board_type, source)
);

CREATE TABLE IF NOT EXISTS dwd_board_member (
  board_code VARCHAR(32) NOT NULL,
  board_name VARCHAR(128) NOT NULL,
  board_type VARCHAR(32) NOT NULL,
  ts_code VARCHAR(16) NOT NULL,
  symbol VARCHAR(8),
  name VARCHAR(64),
  effective_date DATE NOT NULL,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (board_code, board_type, ts_code, effective_date, source)
);

CREATE TABLE IF NOT EXISTS dwd_board_daily (
  board_code VARCHAR(32) NOT NULL,
  board_name VARCHAR(128),
  board_type VARCHAR(32) NOT NULL,
  trade_date DATE NOT NULL,
  close NUMERIC(18,4),
  pct_chg NUMERIC(18,6),
  amount NUMERIC(24,4),
  turnover_rate NUMERIC(18,6),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (board_code, board_type, trade_date, source)
);
```

### 7.18 采集任务日志

```sql
CREATE TABLE IF NOT EXISTS ingestion_job_log (
  id BIGSERIAL PRIMARY KEY,
  job_name VARCHAR(128) NOT NULL,
  source VARCHAR(32) NOT NULL,
  interface_name VARCHAR(64) NOT NULL,
  trade_date DATE,
  started_at TIMESTAMP NOT NULL,
  finished_at TIMESTAMP,
  status VARCHAR(16) NOT NULL,
  row_count INT DEFAULT 0,
  error_message TEXT
);
```

### 7.19 数据质量日志

```sql
CREATE TABLE IF NOT EXISTS data_quality_log (
  id BIGSERIAL PRIMARY KEY,
  check_name VARCHAR(128) NOT NULL,
  check_date DATE NOT NULL,
  status VARCHAR(16) NOT NULL,
  error_count INT NOT NULL DEFAULT 0,
  detail JSONB,
  created_at TIMESTAMP NOT NULL DEFAULT now()
);
```

## 8. 入库规则

### 8.1 统一 upsert

所有 DWD 表都必须使用 upsert，保证任务重复执行不会插入重复数据。

PostgreSQL 模板：

```sql
INSERT INTO dwd_stock_daily (
  ts_code, trade_date, open, high, low, close, pre_close,
  change, pct_chg, vol, amount, source, fetched_at
) VALUES (...)
ON CONFLICT (ts_code, trade_date)
DO UPDATE SET
  open = EXCLUDED.open,
  high = EXCLUDED.high,
  low = EXCLUDED.low,
  close = EXCLUDED.close,
  pre_close = EXCLUDED.pre_close,
  change = EXCLUDED.change,
  pct_chg = EXCLUDED.pct_chg,
  vol = EXCLUDED.vol,
  amount = EXCLUDED.amount,
  source = EXCLUDED.source,
  fetched_at = EXCLUDED.fetched_at;
```

### 8.2 原始数据归档

每次成功调用接口后，建议同步保存原始响应：

```text
data/raw/tushare/daily/trade_date=20260430.parquet
data/raw/tushare/daily_basic/trade_date=20260430.parquet
data/raw/akshare/stock_zh_a_disclosure_report_cninfo/date=20260430.parquet
```

用途：

```text
1. 排查字段变更
2. 重新清洗入库
3. 对账
```

### 8.3 代码标准化

统一内部股票代码使用 Tushare 格式：

```text
000001.SZ
600000.SH
688001.SH
830799.BJ
```

转换规则：

```python
def to_ts_code(symbol: str) -> str:
    if symbol.startswith(("60", "68", "9")):
        return f"{symbol}.SH"
    if symbol.startswith(("00", "30", "20")):
        return f"{symbol}.SZ"
    if symbol.startswith(("8", "4")):
        return f"{symbol}.BJ"
    raise ValueError(f"unknown A-share symbol: {symbol}")
```

## 9. 调度设计

第一版用 cron 即可，后续再换 Airflow/Prefect。

### 9.1 每日任务

| 时间 | 任务 | 内容 |
|---|---|---|
| 09:00 | `sync_calendar` | 更新交易日历 |
| 09:05 | `sync_stock_basic` | 更新股票基础信息 |
| 09:20 | `sync_stock_st` | 更新 ST 股票 |
| 09:30 | `sync_limit_price` | 更新当日涨跌停价格 |
| 16:30 | `sync_stock_daily` | 拉取当日日线 |
| 16:45 | `sync_daily_basic` | 拉取估值与流动性 |
| 17:00 | `sync_adj_factor` | 拉取复权因子 |
| 17:10 | `sync_suspend` | 拉取停复牌 |
| 17:20 | `sync_index_daily` | 拉取指数行情 |
| 18:30 | `sync_moneyflow` | 拉取资金流 |
| 19:00 | `sync_margin_detail` | 拉取融资融券 |
| 19:30 | `sync_top_list` | 拉取龙虎榜 |
| 20:30 | `sync_announcement` | 拉取公告 |
| 21:00 | `sync_financial_indicator_incremental` | 拉取财务增量 |
| 22:00 | `run_quality_check` | 跑数据质量检查 |

### 9.2 周末任务

```text
1. 回补最近 30 个自然日所有接口。
2. 检查 P0 表缺失。
3. 刷新行业/概念板块成分。
4. 对比 Tushare 与 AKShare/BaoStock 的日线收盘价差异。
5. 输出数据质量报告。
```

## 10. 数据质量检查

必须实现以下检查：

| 检查名 | SQL/逻辑 | 严重级别 |
|---|---|---|
| 日线重复 | `ts_code + trade_date` 主键保证 | P0 |
| 日线价格合法 | `high >= low`, `open/close >= 0` | P0 |
| 成交量合法 | `vol >= 0`, `amount >= 0` | P0 |
| 交易日完整性 | 交易日全市场日线数量与股票池数量差异过大报警 | P0 |
| 停牌识别 | 股票池有但日线无数据，应存在停牌或上市/退市解释 | P0 |
| 复权因子缺失 | 有日线但无 `adj_factor` 报警 | P0 |
| 涨跌停缺失 | 有日线但无 `up_limit/down_limit` 报警 | P0 |
| 财务可见性 | `ann_date <= 使用日期` | P0 |
| 公告去重 | `ts_code + ann_date + title` 唯一 | P1 |

质量检查结果写入 `data_quality_log`。

## 11. 历史初始化顺序

建议先拉 2010 年至今，够覆盖大多数中短线模型。

顺序：

```text
1. trade_cal
2. stock_basic，包含 L/D/P 状态
3. stock_st
4. stock_daily
5. daily_basic
6. adj_factor
7. stk_limit
8. suspend_d
9. index_daily
10. fina_indicator
11. moneyflow
12. margin_detail
13. top_list/top_inst
14. announcements
15. board/member
```

历史拉取策略：

```text
P0 行情类：按股票分批拉，支持断点续传。
P0 每日类：也可以按交易日拉全市场。
P1 事件类：按日期增量拉。
财务类：按股票拉；如果有 vip 权限，按 period 拉全市场。
公告类：优先按 ann_date 拉全市场；如果没有权限，用 AKShare 按股票循环拉巨潮公告。
```

## 12. 断点续传

每个 job 成功后写 `ingestion_job_log`。

回补任务启动时：

```text
1. 查询该接口、该日期或该股票是否已有 SUCCESS。
2. 如果已有 SUCCESS 且 row_count > 0，默认跳过。
3. 如果 status=FAILED 或不存在，重新拉取。
4. 支持 --force 参数强制覆盖。
```

## 13. 错误处理

统一要求：

```text
1. 网络错误重试 3 次，指数退避。
2. API 限流时 sleep 60 秒后重试。
3. 字段缺失时保存 raw 数据并报警。
4. 单只股票失败不能中断全市场任务，应记录失败列表。
5. 失败任务写入 ingestion_job_log。
```

Python 建议使用 `tenacity`：

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=60))
def call_api():
    ...
```

## 14. 第一阶段验收标准

P0 验收：

```text
1. 能从 2010-01-01 回补至今。
2. 每个交易日自动更新 P0 数据。
3. P0 表主键无重复。
4. 任意抽样 20 只股票，日线 close 与 Tushare 返回一致。
5. 任意抽样 20 只股票，前复权价格能正确计算。
6. 数据质量检查每天生成日志。
7. 断点续传可用，重复执行不产生重复数据。
```

P1 验收：

```text
1. 财务数据按 ann_date 入库。
2. 公告能按标题分类出至少 7 类事件。
3. 资金流、两融、龙虎榜能按交易日增量入库。
4. 板块成分能每日刷新并保留 effective_date。
```

## 15. 程序员任务拆分

### 任务 1：数据库初始化

交付：

```text
1. PostgreSQL 数据库创建脚本。
2. 本文第 7 节所有 DDL。
3. SQLAlchemy 连接模块。
```

### 任务 2：Tushare P0 采集器

交付接口：

```python
sync_stock_basic()
sync_stock_st(trade_date)
sync_trade_calendar(start_date, end_date)
sync_stock_daily(trade_date=None, ts_code=None, start_date=None, end_date=None)
sync_daily_basic(trade_date)
sync_adj_factor(trade_date=None, ts_code=None, start_date=None, end_date=None)
sync_limit_price(trade_date)
sync_suspend(trade_date)
sync_index_daily(index_code, start_date, end_date)
```

### 任务 3：Tushare P1 采集器

交付接口：

```python
sync_financial_indicator(ts_code=None, period=None)
sync_announcement(ann_date)
sync_repurchase(start_date, end_date)
sync_moneyflow(trade_date)
sync_hsgt_moneyflow(start_date, end_date)
sync_margin_detail(trade_date)
sync_top_list(trade_date)
sync_top_inst(trade_date)
```

### 任务 4：AKShare 备源采集器

交付接口：

```python
sync_ak_stock_daily(symbol, start_date, end_date)
sync_ak_cninfo_announcement(symbol, start_date, end_date, category="")
sync_ak_board_list()
sync_ak_board_members()
sync_ak_lhb(date)
```

### 任务 5：入库与质量检查

交付：

```text
1. 通用 upsert。
2. raw parquet 归档。
3. data_quality_log 写入。
4. 每日质量报告。
```

### 任务 6：调度

交付：

```text
1. cron 示例。
2. 每日 P0/P1 job。
3. 周末回补 job。
4. 失败告警日志。
```

## 16. 参考文档

- Tushare `stock_basic` 股票基础信息：https://tushare.pro/document/2?doc_id=25
- Tushare `trade_cal` 交易日历：https://tushare.pro/document/2?doc_id=26
- Tushare `daily` A 股日线：https://tushare.pro/document/2?doc_id=27
- Tushare `adj_factor` 复权因子：https://tushare.pro/document/2?doc_id=28
- Tushare `daily_basic` 每日指标：https://tushare.pro/document/2?doc_id=32
- Tushare `stk_limit` 每日涨跌停价格：https://tushare.pro/document/2?doc_id=183
- Tushare `suspend_d` 每日停复牌：https://tushare.pro/document/2?doc_id=214
- Tushare `stock_st` ST 股票列表：https://tushare.pro/document/2?doc_id=397
- Tushare `index_daily` 指数日线：https://tushare.pro/document/2?doc_id=95
- Tushare `fina_indicator` 财务指标：https://tushare.pro/document/2?doc_id=79
- Tushare `anns_d` 上市公司公告：https://tushare.pro/document/2?doc_id=176
- Tushare `moneyflow` 个股资金流向：https://tushare.pro/document/2?doc_id=170
- Tushare `moneyflow_hsgt` 沪深港通资金流向：https://tushare.pro/document/2?doc_id=47
- Tushare `margin_detail` 融资融券明细：https://tushare.pro/document/2?doc_id=59
- Tushare `top_list` 龙虎榜每日明细：https://tushare.pro/document/2?doc_id=106
- Tushare `top_inst` 龙虎榜机构明细：https://tushare.pro/document/2?doc_id=107
- AKShare 股票数据文档：https://akshare.akfamily.xyz/data/stock/stock.html
- BaoStock PyPI：https://pypi.org/project/baostock/
