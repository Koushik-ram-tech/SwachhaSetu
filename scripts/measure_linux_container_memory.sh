#!/bin/sh
# Build the Linux ARM64 inference image and measure RSS inside a 2 GiB cgroup.
# Does not launch AWS. Uses a synthetic JPEG only.
set -eu
cd "$(dirname "$0")/.."
IMAGE="${IMAGE:-swachhasetu-api-inference:local}"
docker buildx build --platform linux/arm64 --load -t "$IMAGE" -f backend/Dockerfile.inference backend
docker run --rm --platform linux/arm64 --memory=2g --memory-swap=2g \
  -v "$PWD/data/cache/stage5/runs/baseline_resnet50/inference_only.pt:/weights/inference_only.pt:ro" \
  -v "$PWD/scripts/measure_hosting_memory.py:/measure.py:ro" \
  -e PYTHONPATH=/app \
  -e SWACHHASETU_ROOT=/app \
  -e DETECTION_CHECKPOINT=/weights/inference_only.pt \
  "$IMAGE" python /measure.py combined
