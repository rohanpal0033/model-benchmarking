#!/bin/bash
set -euo pipefail

if [ -x "/opt/homebrew/bin/python3.12" ]; then
  PYTHON="/opt/homebrew/bin/python3.12"
elif command -v python3.12 >/dev/null 2>&1; then
  PYTHON="$(command -v python3.12)"
else
  echo "Python 3.12 is required. Install it first (Homebrew: brew install python@3.12)." >&2
  exit 1
fi

PY_VERSION="$($PYTHON -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [ "$PY_VERSION" != "3.12" ]; then
  echo "Expected Python 3.12, found $PY_VERSION at $PYTHON" >&2
  exit 1
fi

if [ -x ".venv/bin/python" ]; then
  VENV_VERSION="$(.venv/bin/python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || true)"
  if [ "$VENV_VERSION" != "3.12" ]; then
    echo "Existing .venv uses Python ${VENV_VERSION:-unknown}; recreating with Python 3.12..."
    rm -rf .venv
  fi
fi

if [ ! -d ".venv" ]; then
  echo "Creating backend virtual environment with $PYTHON ..."
  "$PYTHON" -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

if [ ! -f .env ]; then cp .env.example .env; fi

python -c 'import sys; print("Backend Python:", sys.executable); print("Backend Python version:", sys.version.split()[0])'
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
