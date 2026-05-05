#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
DATE_ARG="$(date +%Y%m%d)"
START_DATE="20100101"
END_DATE="$("$PYTHON_BIN" - <<'PY'
from datetime import date

today = date.today()
print(f"{today.year + 1}1231")
PY
)"
WITH_DAILY=0
DAILY_START_DATE=""
DAILY_END_DATE=""
SYMBOLS=""
LIMIT=""
SLEEP_SECONDS="0.2"

usage() {
  cat <<'MSG'
Usage:
  ./scripts/run_free_base_fill.sh [--date YYYYMMDD] [--start-date YYYYMMDD] [--end-date YYYYMMDD]
                                  [--with-daily --daily-start-date YYYYMMDD --daily-end-date YYYYMMDD]
                                  [--symbols 000001,600000] [--limit N] [--sleep-seconds N]

What it does:
  1. Initializes database tables.
  2. Fills trade calendar from AKShare.
  3. Fills current ST/risk-warning data from stock names and AKShare.
  4. Optionally fills stock_daily and turnover_rate from AKShare historical quotes.
MSG
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --date)
      DATE_ARG="${2:-}"
      shift 2
      ;;
    --start-date)
      START_DATE="${2:-}"
      shift 2
      ;;
    --end-date)
      END_DATE="${2:-}"
      shift 2
      ;;
    --with-daily)
      WITH_DAILY=1
      shift
      ;;
    --daily-start-date)
      DAILY_START_DATE="${2:-}"
      shift 2
      ;;
    --daily-end-date)
      DAILY_END_DATE="${2:-}"
      shift 2
      ;;
    --symbols)
      SYMBOLS="${2:-}"
      shift 2
      ;;
    --limit)
      LIMIT="${2:-}"
      shift 2
      ;;
    --sleep-seconds)
      SLEEP_SECONDS="${2:-}"
      shift 2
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

for value in "$DATE_ARG" "$START_DATE" "$END_DATE"; do
  if ! [[ "$value" =~ ^[0-9]{8}$ ]]; then
    echo "Date arguments must be YYYYMMDD, got: $value" >&2
    exit 2
  fi
done

if [ "$WITH_DAILY" -eq 1 ]; then
  if [ -z "$DAILY_START_DATE" ] || [ -z "$DAILY_END_DATE" ]; then
    echo "--daily-start-date and --daily-end-date are required with --with-daily." >&2
    exit 2
  fi
  for value in "$DAILY_START_DATE" "$DAILY_END_DATE"; do
    if ! [[ "$value" =~ ^[0-9]{8}$ ]]; then
      echo "Daily date arguments must be YYYYMMDD, got: $value" >&2
      exit 2
    fi
  done
fi

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
fi

if [ ! -f ".env" ]; then
  echo ".env not found. Run ./scripts/bootstrap.sh first, then edit DATABASE_URL." >&2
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

echo "Initializing database tables..."
python -m ashare_data init-db

echo "Filling free-source calendar and ST data..."
python -m ashare_data sync-free --task base --date "$DATE_ARG" --start-date "$START_DATE" --end-date "$END_DATE"

if [ "$WITH_DAILY" -eq 1 ]; then
  CMD=(python -m ashare_data sync-free --task daily --start-date "$DAILY_START_DATE" --end-date "$DAILY_END_DATE" --sleep-seconds "$SLEEP_SECONDS")
  if [ -n "$SYMBOLS" ]; then
    CMD+=(--symbols "$SYMBOLS")
  fi
  if [ -n "$LIMIT" ]; then
    CMD+=(--limit "$LIMIT")
  fi
  echo "Filling AKShare stock_daily and turnover_rate..."
  "${CMD[@]}"
fi

echo "Free-source base fill finished."
