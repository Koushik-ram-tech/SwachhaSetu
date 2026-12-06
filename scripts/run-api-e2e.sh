#!/bin/zsh
# Playwright / pytest browser stack only. Does not change application defaults.
# COMPLAINT_DAILY_LIMIT default in Settings and .env.example remains 20.
set -euo pipefail
cd "$(dirname "$0")/../backend"
export DETECTION_ENABLED=false
export COMPLAINT_DAILY_LIMIT="${COMPLAINT_DAILY_LIMIT:-1000}"
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
