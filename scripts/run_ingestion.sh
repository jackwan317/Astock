#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

DATE_ARG="$(date +%Y%m%d)"
WITH_P1=0
SKIP_BASE=0
ONLY_INIT_DB=0

usage() {
  cat <<'MSG'
Usage:
  ./scripts/run_ingestion.sh [--date YYYYMMDD] [--with-p1] [--skip-base] [--init-db-only]

Options:
  --date YYYYMMDD   Trading date to sync. Defaults to today.
  --with-p1         Also sync P1 event/fund-flow data after P0.
  --skip-base       Skip calendar and stock-basic refresh.
  --init-db-only    Only initialize database tables, then exit.
MSG
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --date)
      DATE_ARG="${2:-}"
      shift 2
      ;;
    --with-p1)
      WITH_P1=1
      shift
      ;;
    --skip-base)
      SKIP_BASE=1
      shift
      ;;
    --init-db-only)
      ONLY_INIT_DB=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 2
      ;;
  esac
done

if ! [[ "$DATE_ARG" =~ ^[0-9]{8}$ ]]; then
  echo "--date must be YYYYMMDD, got: $DATE_ARG" >&2
  exit 2
fi

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
fi

if [ ! -f ".env" ]; then
  echo ".env not found. Run ./scripts/bootstrap.sh first, then edit .env." >&2
  exit 2
fi

set -a
# shellcheck disable=SC1091
source ".env"
set +a

if [ -z "${DATABASE_URL:-}" ] || [[ "${DATABASE_URL:-}" == *"user:password"* ]]; then
  echo "DATABASE_URL is missing or still uses the placeholder in .env." >&2
  exit 2
fi

if [ -z "${TUSHARE_TOKEN:-}" ] || [ "${TUSHARE_TOKEN:-}" = "your_tushare_token" ]; then
  echo "TUSHARE_TOKEN is missing or still uses the placeholder in .env." >&2
  exit 2
fi

CALENDAR_END="$(python - <<'PY'
from datetime import date

today = date.today()
print(f"{today.year + 1}1231")
PY
)"

echo "Initializing database tables..."
python -m ashare_data init-db

if [ "$ONLY_INIT_DB" -eq 1 ]; then
  echo "Database initialized."
  exit 0
fi

if [ "$SKIP_BASE" -eq 0 ]; then
  echo "Syncing trade calendar..."
  python -m ashare_data sync-p0 --task calendar --start-date 20100101 --end-date "$CALENDAR_END"

  echo "Syncing stock basic..."
  python -m ashare_data sync-p0 --task stock-basic
fi

echo "Syncing P0 data for $DATE_ARG..."
python -m ashare_data sync-p0 --task all --date "$DATE_ARG"

if [ "$WITH_P1" -eq 1 ]; then
  echo "Syncing P1 data for $DATE_ARG..."
  python -m ashare_data sync-p1 --task all --date "$DATE_ARG"
fi

echo "Running quality checks for $DATE_ARG..."
python -m ashare_data quality-check --date "$DATE_ARG"

echo "Ingestion finished for $DATE_ARG."
