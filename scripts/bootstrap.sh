#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="${VENV_DIR:-.venv}"

"$PYTHON_BIN" - <<'PY'
import sys

if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ is required.")
PY

if [ ! -d "$VENV_DIR" ]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Please edit .env before running ingestion."
else
  echo ".env already exists. Keeping your current local settings."
fi

cat <<'MSG'

Bootstrap finished.

Next:
  1. Edit .env and fill TUSHARE_TOKEN and DATABASE_URL.
  2. Make sure PostgreSQL is running and the target database exists.
  3. Run:
     ./scripts/run_ingestion.sh --date YYYYMMDD

Example:
  ./scripts/run_ingestion.sh --date 20260430
MSG
