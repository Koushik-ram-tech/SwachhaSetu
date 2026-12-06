#!/bin/zsh
# Detection-disabled API. Uses backend/.venv (no PyTorch).
set -euo pipefail
cd "$(dirname "$0")/../backend"
export DETECTION_ENABLED=false
# Default complaint cap remains Settings/complaint_daily_limit=20. Playwright uses scripts/run-api-e2e.sh.
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
