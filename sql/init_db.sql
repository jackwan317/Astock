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

CREATE TABLE IF NOT EXISTS dwd_trade_calendar (
  exchange VARCHAR(16) NOT NULL,
  cal_date DATE NOT NULL,
  is_open BOOLEAN NOT NULL,
  pretrade_date DATE,
  source VARCHAR(32) NOT NULL DEFAULT 'tushare',
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (exchange, cal_date)
);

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

CREATE TABLE IF NOT EXISTS dwd_adj_factor (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  adj_factor NUMERIC(24,8) NOT NULL,
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date)
);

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

CREATE TABLE IF NOT EXISTS dwd_suspend (
  ts_code VARCHAR(16) NOT NULL,
  trade_date DATE NOT NULL,
  suspend_type VARCHAR(8) NOT NULL,
  suspend_timing VARCHAR(64),
  source VARCHAR(32) NOT NULL,
  fetched_at TIMESTAMP NOT NULL DEFAULT now(),
  PRIMARY KEY (ts_code, trade_date, suspend_type)
);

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
CREATE UNIQUE INDEX IF NOT EXISTS uq_top_inst_natural
  ON dwd_top_inst(ts_code, trade_date, exalter, side, reason);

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

CREATE INDEX IF NOT EXISTS idx_ingestion_job_lookup
  ON ingestion_job_log(job_name, source, interface_name, trade_date, status);

CREATE TABLE IF NOT EXISTS data_quality_log (
  id BIGSERIAL PRIMARY KEY,
  check_name VARCHAR(128) NOT NULL,
  check_date DATE NOT NULL,
  status VARCHAR(16) NOT NULL,
  error_count INT NOT NULL DEFAULT 0,
  detail JSONB,
  created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_data_quality_log_date
  ON data_quality_log(check_date, check_name);
