#!/bin/zsh
# Detection-enabled API. One interpreter must provide FastAPI + torch.
# backend/.venv does not include PyTorch. Install API deps into ml/.venv once:
#   ml/.venv/bin/pip install -r backend/requirements.txt
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
export DETECTION_ENABLED=true
export DETECTION_DEVICE="${DETECTION_DEVICE:-cpu}"
export DETECTION_CHECKPOINT="${DETECTION_CHECKPOINT:-$ROOT/data/cache/stage5/runs/baseline_resnet50/best.pt}"
export PYTHONPATH="$ROOT/backend"
exec "$ROOT/ml/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000
