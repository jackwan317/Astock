#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON_BIN:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
  else
    echo 'Python is not available. Install Python 3.10+ first.'
    exit 1
  fi
fi

if ! "$PYTHON_BIN" -c "import streamlit" >/dev/null 2>&1; then
  echo "Streamlit is not installed for $PYTHON_BIN. Run: $PYTHON_BIN -m pip install -e '.[ui]'"
  exit 1
fi

export STREAMLIT_BROWSER_GATHER_USAGE_STATS="${STREAMLIT_BROWSER_GATHER_USAGE_STATS:-false}"

exec "$PYTHON_BIN" -m streamlit run ashare_data/ui/app.py "$@"
