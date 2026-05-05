# A 股数据同步指南

本文档总结项目环境搭建、数据同步方法、数据验证方法，供后续参考。

---

## 一、环境准备

### 1.1 PostgreSQL 安装

```bash
brew install postgresql@17
brew services start postgresql@17
```

安装路径：`/opt/homebrew/opt/postgresql@17/bin/`

### 1.2 数据库初始化

```bash
# 以当前用户登录（trust 认证）
/opt/homebrew/opt/postgresql@17/bin/psql -U jackwan -d postgres

# 创建用户
CREATE USER root WITH PASSWORD '1qaz2WSX';

# 创建数据库
CREATE DATABASE ashare OWNER root;

# 授权
GRANT ALL PRIVILEGES ON DATABASE ashare TO root;
```

### 1.3 权限修复（如果表由其他用户创建）

```bash
/opt/homebrew/opt/postgresql@17/bin/psql -U jackwan -d ashare -c "
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO root;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO root;
ALTER TABLE dwd_stock_st OWNER TO root;
-- 对其他所有表重复 ALTER TABLE ... OWNER TO root;
"
```

### 1.4 初始化表结构

```bash
cd /Users/jackwan/dev/projects/Astock
source .venv/bin/activate
./scripts/run_ingestion.sh --init-db-only
```

或直接执行 SQL 文件：

```bash
/opt/homebrew/opt/postgresql@17/bin/psql -U root -d ashare -f sql/init_db.sql
```

---

## 二、项目初始化

```bash
cd /Users/jackwan/dev/projects/Astock
chmod +x scripts/bootstrap.sh scripts/run_ingestion.sh
./scripts/bootstrap.sh
```

编辑 `.env` 文件：

```bash
TUSHARE_TOKEN=your_tushare_token
DATABASE_URL=postgresql+psycopg2://root:1qaz2WSX@localhost:5432/ashare
RAW_DATA_DIR=/Volumes/外接硬盘/astock_raw_data
```

---

## 三、数据同步方法

### 3.1 Tushare（主力数据源）

需要 Tushare Pro 账号和 Token。

```bash
# 初始化数据库
python -m ashare_data init-db

# 同步股票基础信息
python -m ashare_data sync-p0 --task stock-basic

# 同步交易日历
python -m ashare_data sync-p0 --task calendar --start-date 20100101 --end-date 20271231

# 同步指定日期的 P0 数据（包含日线、涨跌停、复权因子等）
./scripts/run_ingestion.sh --date 20260430

# 一键采集（包含交易日历 + 股票基础 + P0）
./scripts/run_ingestion.sh --date 20260430
```

**注意**：部分接口需要 Tushare Pro 高权限（如 `trade_cal`、`stock_st`），免费账号可能无法访问。

### 3.2 AKShare（备用数据源）

适用场景：Tushare 接口无权限或需要补充数据。

```python
import akshare as ak

# 交易日历
cal = ak.tool_trade_date_hist_sina()
# 返回列：trade_date（格式：YYYY-MM-DD）

# 股票日线
df = ak.stock_zh_a_hist(symbol='000001', period='daily',
                          start_date='20260401', end_date='20260430', adjust='')
# 返回列：日期、开盘、收盘、最高、最低、成交量、成交额、涨跌幅等
```

**已知问题**：eastmoney 域名在中国大陆可能被墙，导致 `stock_zh_a_hist` 等接口超时失败。

### 3.3 BaoStock（备用数据源）

适用场景：网络受限无法访问 eastmoney 时。

```python
import baostock as bs

lg = bs.login()

rs = bs.query_history_k_data_plus(
    'sz.000001',  # BaoStock 格式
    'date,code,open,high,low,close,preclose,volume,amount,pctChg',
    start_date='2026-04-01',
    end_date='2026-04-30',
    frequency='d'
)

rows = []
while rs.next():
    rows.append(rs.get_row_data())
df = pd.DataFrame(rows, columns=rs.fields)

bs.logout()
```

**BaoStock 代码转换**：
- `sz.000001` → `000001.SZ`
- `sh.600519` → `600519.SH`

### 3.4 手动 Upsert 到数据库

```python
from sqlalchemy import create_engine, text
import pandas as pd

engine = create_engine('postgresql+psycopg2://root:1qaz2WSX@localhost:5432/ashare')

# 确保日期格式为 Python date 对象
df['trade_date'] = pd.to_datetime(df['date']).dt.date
df['open'] = pd.to_numeric(df['open'])
# ... 其他列同样转换

with engine.connect() as conn:
    for _, row in df.iterrows():
        sql = text('''
            INSERT INTO dwd_stock_daily
              (ts_code, trade_date, open, high, low, close, pre_close, change, pct_chg, vol, amount, source)
            VALUES
              (:ts_code, :trade_date, :open, :high, :low, :close, :pre_close, :change, :pct_chg, :vol, :amount, :source)
            ON CONFLICT (ts_code, trade_date) DO UPDATE SET
              open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close,
              pre_close = EXCLUDED.pre_close, pct_chg = EXCLUDED.pct_chg, vol = EXCLUDED.vol, amount = EXCLUDED.amount
        ''')
        conn.execute(sql, {
            'ts_code': row['ts_code'],
            'trade_date': row['trade_date'],
            'open': row['open'],
            'high': row['high'],
            'low': row['low'],
            'close': row['close'],
            'pre_close': row['pre_close'],
            'change': row['close'] - row['pre_close'],
            'pct_chg': row['pct_chg'],
            'vol': row['vol'],
            'amount': row['amount'],
            'source': 'baostock'
        })
    conn.commit()
```

---

## 四、数据验证方法

### 4.1 基础查询

```bash
# 连接数据库
/opt/homebrew/opt/postgresql@17/bin/psql -U root -d ashare

# 查看所有表
\dt

# 查看表的记录数
SELECT COUNT(*) FROM dwd_stock_basic;

# 检查空值
SELECT COUNT(*) FROM dwd_stock_basic WHERE industry IS NULL;
```

### 4.2 验证股票基础数据

```sql
-- 总数
SELECT COUNT(*) AS total_stocks FROM dwd_stock_basic;

-- 按上市状态分组
SELECT list_status, COUNT(*) FROM dwd_stock_basic GROUP BY list_status;

-- 空 industry 详情（正常情况：退市股票无行业分类）
SELECT ts_code, name, industry, market FROM dwd_stock_basic
WHERE industry IS NULL LIMIT 10;

-- 在交易股票空值检查
SELECT COUNT(*) FROM dwd_stock_basic
WHERE list_status = 'L' AND (industry IS NULL OR name IS NULL);
```

### 4.3 验证交易日历

```sql
-- 数据范围和交易日统计
SELECT
    exchange,
    MIN(cal_date) AS earliest,
    MAX(cal_date) AS latest,
    COUNT(*) AS total_days,
    COUNT(CASE WHEN is_open = true THEN 1 END) AS open_days
FROM dwd_trade_calendar
GROUP BY exchange;

-- 检查某只股票是否为交易日
SELECT * FROM dwd_trade_calendar
WHERE exchange = 'SSE' AND cal_date = '2026-04-30';
```

### 4.4 验证日线数据

```sql
-- 查看某只股票的日线
SELECT ts_code, trade_date, open, high, low, close, pct_chg, vol
FROM dwd_stock_daily
WHERE ts_code = '000001.SZ'
ORDER BY trade_date DESC LIMIT 10;

-- 按股票统计记录数
SELECT ts_code, COUNT(*) FROM dwd_stock_daily GROUP BY ts_code;

-- 检查价格异常
SELECT * FROM dwd_stock_daily
WHERE ts_code = '000001.SZ' AND (open <= 0 OR close <= 0);
```

### 4.5 数据质量检查脚本

```bash
# 运行项目自带的质量检查
python -m ashare_data quality-check --date 20260430
```

### 4.6 验证原始数据归档

```bash
# 检查外接硬盘归档目录
ls -lh /Volumes/外接硬盘/astock_raw_data/tushare/stock_basic/

# 查看 parquet 文件
python -c "
import pyarrow.parquet as pq
df = pq.read_table('/Volumes/外接硬盘/astock_raw_data/tushare/stock_basic/list_status=L-D-P.parquet').to_pandas()
print(f'行数: {len(df)}')
print(df.head())
"
```

---

## 五、常见问题排查

### 5.1 Tushare 接口权限不足

错误信息：`抱歉，您没有接口(xxx)访问权限`

解决：Tushare Pro 部分接口需要付费权限，换用 AKShare 或 BaoStock 作为替代。

### 5.2 eastmoney 连接失败

错误信息：`RemoteDisconnected('Remote end closed connection without response')`

原因：eastmoney 域名被墙或代理干扰。

解决：使用 BaoStock 替代，或检查系统代理设置。

### 5.3 代理导致网络失败

```bash
# 检查系统代理
networksetup -getwebproxy "Wi-Fi"
networksetup -getsecurewebproxy "Wi-Fi"

# 临时取消代理
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
```

### 5.4 表权限不足

错误信息：`must be owner of table xxx`

解决：执行 `ALTER TABLE xxx OWNER TO root;`

### 5.5 日期类型不匹配

错误信息：`column "trade_date" is of type date but expression is of type integer`

解决：确保 Python 传入的 `trade_date` 是 Python `date` 对象，而非整数或字符串。

---

## 六、数据库表结构速查

| 表名 | 说明 | 主键 |
|------|------|------|
| `dwd_stock_basic` | 股票基础信息 | ts_code |
| `dwd_trade_calendar` | 交易日历 | (exchange, cal_date) |
| `dwd_stock_daily` | 日线行情 | (ts_code, trade_date) |
| `dwd_daily_basic` | 每日指标 | (ts_code, trade_date) |
| `dwd_adj_factor` | 复权因子 | (ts_code, trade_date) |
| `dwd_limit_price` | 涨跌停价格 | (ts_code, trade_date) |
| `dwd_suspend` | 停牌信息 | (ts_code, trade_date, suspend_type) |
| `dwd_stock_st` | ST信息 | (ts_code, trade_date) |
| `dwd_index_daily` | 指数日线 | (index_code, trade_date) |
| `dwd_financial_indicator` | 财务指标 | (ts_code, end_date, ann_date) |
| `dwd_announcement` | 公告信息 | id |
| `dwd_repurchase` | 回购信息 | (ts_code, ann_date, proc) |
| `dwd_moneyflow` | 资金流向 | (ts_code, trade_date) |
| `dwd_hsgt_moneyflow` | 沪深港通资金流 | trade_date |
| `dwd_margin_detail` | 融资融券 | (ts_code, trade_date) |
| `dwd_top_list` | 龙虎榜 | (ts_code, trade_date, reason) |
| `dwd_top_inst` | 机构席位 | id |
| `dwd_board` | 概念板块 | (board_code, board_type, source) |
| `dwd_board_member` | 板块成分股 | (board_code, board_type, ts_code, effective_date, source) |
| `dwd_board_daily` | 板块日线 | (board_code, board_type, trade_date, source) |
| `ingestion_job_log` | 采集任务日志 | id |
| `data_quality_log` | 数据质量日志 | id |
