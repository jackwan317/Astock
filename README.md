# A 股数据采集入库

本项目实现设计文档里的第一版数据底座：从 Tushare/AKShare/BaoStock 获取 A 股数据，归档原始响应，并用 upsert 写入本地 PostgreSQL。

## 环境变量从哪里获取

需要配置 3 个环境变量，放在项目根目录的 `.env` 文件里：

```bash
TUSHARE_TOKEN=your_tushare_token
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/ashare
RAW_DATA_DIR=data/raw
```

### TUSHARE_TOKEN

来源：Tushare Pro 账号。

获取方式：

1. 打开 Tushare token 文档：https://tushare.pro/document/1?doc_id=39
2. 登录 Tushare。
3. 进入右上角「个人中心」。
4. 点击「账号与 TOKEN」。
5. 复制 token，填入 `.env` 的 `TUSHARE_TOKEN`。

注意：token 是调取数据的凭证，不要提交到仓库，不要发到聊天窗口或日志里。

### DATABASE_URL

来源：你本机 PostgreSQL 数据库连接信息。

格式：

```bash
postgresql+psycopg2://数据库用户名:数据库密码@localhost:5432/数据库名
```

例如本地数据库名叫 `ashare`、用户名叫 `jackwan`：

```bash
DATABASE_URL=postgresql+psycopg2://jackwan:your_password@localhost:5432/ashare
```

如果你本机是无密码本地连接，也可以用：

```bash
DATABASE_URL=postgresql+psycopg2://jackwan@localhost:5432/ashare
```

PostgreSQL URI 的通用格式可以参考官方文档：https://www.postgresql.org/docs/18/libpq-connect.html

数据库本身需要先存在。可用下面命令创建：

```bash
createdb ashare
```

如果提示 `createdb: command not found`，说明 PostgreSQL 客户端还没安装或没加入 PATH。

### RAW_DATA_DIR

来源：你自己指定的本地目录，用于保存每次接口返回的原始 parquet 文件。

默认即可：

```bash
RAW_DATA_DIR=data/raw
```

## 一键初始化

```bash
chmod +x scripts/bootstrap.sh scripts/run_ingestion.sh
./scripts/bootstrap.sh
```

脚本会自动：

1. 创建 `.venv` 虚拟环境。
2. 安装项目依赖。
3. 如果没有 `.env`，从 `.env.example` 复制一份。

执行完后，编辑 `.env`，填入真实的 `TUSHARE_TOKEN` 和 `DATABASE_URL`。

## 一键采集

先确保 PostgreSQL 已启动，并且目标数据库已创建：

```bash
createdb ashare
```

如果数据库已经存在，跳过这一步。

采集某个交易日的 P0 数据：

```bash
./scripts/run_ingestion.sh --date 20260430
```

脚本会自动执行：

1. 初始化数据库表结构。
2. 同步交易日历。
3. 同步股票基础信息。
4. 同步指定日期的 P0 数据。
5. 运行质量检查。

如果还想同步 P1 数据：

```bash
./scripts/run_ingestion.sh --date 20260430 --with-p1
```

如果只是日常重复跑，想跳过交易日历和股票基础信息：

```bash
./scripts/run_ingestion.sh --date 20260430 --skip-base
```

如果只想初始化数据库表：

```bash
./scripts/run_ingestion.sh --init-db-only
```

## Tushare 权限不足时：用免费源先填基础数据

如果你的 Tushare Token 暂时没有 `trade_cal`、`stock_st` 等权限，可以先用 AKShare 和本地规则补基础数据。这个流程不需要 Tushare 高级权限，只需要 `.env` 里有可用的 `DATABASE_URL`。

一键补交易日历和当前 ST 标记：

```bash
./scripts/run_free_base_fill.sh --date 20260430
```

脚本会执行：

1. 初始化数据库表结构。
2. 用 AKShare `tool_trade_date_hist_sina` 写入 `dwd_trade_calendar`。
3. 用股票名称规则写入 `dwd_stock_st`。
4. 尝试用 AKShare `stock_zh_a_st_em` 补当前风险警示股票。

先小批量测试 AKShare 日线和换手率：

```bash
./scripts/run_free_base_fill.sh \
  --date 20260430 \
  --with-daily \
  --daily-start-date 20260401 \
  --daily-end-date 20260430 \
  --limit 20
```

确认正常后，回补全部股票的某个区间：

```bash
./scripts/run_free_base_fill.sh \
  --date 20260430 \
  --with-daily \
  --daily-start-date 20250101 \
  --daily-end-date 20260430
```

只回补指定股票：

```bash
./scripts/run_free_base_fill.sh \
  --date 20260430 \
  --with-daily \
  --daily-start-date 20200101 \
  --daily-end-date 20260430 \
  --symbols 000001,600519
```

对应的手动命令：

```bash
python -m ashare_data sync-free --task calendar --start-date 20100101 --end-date 20271231
python -m ashare_data sync-free --task st --date 20260430
python -m ashare_data sync-free --task daily --start-date 20260401 --end-date 20260430 --limit 20
```

注意：

- AKShare 交易日历只返回交易日，程序会自动生成自然日历并标记 `is_open`。
- AKShare 当前 ST 接口是当前快照，不适合当作严格历史 ST 标签；历史 ST 暂时用股票名称规则兜底。
- AKShare 日线会写入 `dwd_stock_daily`；`成交额` 会转换成 Tushare 兼容的「千元」单位。
- AKShare 日线中的 `换手率` 会同步写入 `dwd_daily_basic.turnover_rate`，但 `pe/pb/市值` 等字段仍需要后续用 Tushare 或 BaoStock 补充。

## 手动命令

如果你不想用脚本，也可以逐条执行。

初始化：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

填好 `.env` 后：

```bash
python -m ashare_data init-db
python -m ashare_data sync-p0 --task calendar --start-date 20100101 --end-date 20271231
python -m ashare_data sync-p0 --task stock-basic
python -m ashare_data sync-p0 --task all --date 20260430
python -m ashare_data quality-check --date 20260430
```

同步 P1：

```bash
python -m ashare_data sync-p1 --task all --date 20260430
```

按交易日回补 P0：

```bash
python -m ashare_data backfill-p0 --start-date 20200101 --end-date 20260430
```

按股票回补历史日线与复权因子：

```bash
python -m ashare_data backfill-stock --ts-codes 000001.SZ,600000.SH --start-date 20100101 --end-date 20260430
```

运行质量检查：

```bash
python -m ashare_data quality-check --date 20260430
```

## 目录

- `ashare_data/collectors/`：Tushare、AKShare、BaoStock 原始数据采集。
- `ashare_data/storage/`：数据库连接、upsert、raw parquet 归档。
- `ashare_data/jobs/`：P0/P1 同步、历史回补、质量检查。
- `sql/init_db.sql`：PostgreSQL 初始化 DDL。
- `data/raw/`：运行时生成的原始响应归档目录。

## 运行建议

先跑 `init-db`，再跑 `calendar` 和 `stock-basic`，最后按日期同步 P0/P1。Tushare token 和数据库连接只通过环境变量提供，不写入代码或日志。
