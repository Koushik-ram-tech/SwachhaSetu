"""Locked Stage 5.6 operating point. Thresholds are not configurable at runtime."""

from __future__ import annotations

ADVISORY_SCORE = 0.50
UNCERTAIN_SCORE = 0.25
MIN_SIZE = 640
MAX_SIZE = 1024
NUM_CLASSES = 2
LITTER_LABEL = 1
MODEL_NAME = "torchvision.models.detection.fasterrcnn_resnet50_fpn"
MODEL_VERSION = "taco1-v2-epoch-7"
EXPECTED_CHECKPOINT_SHA256 = "89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83"
DEFAULT_CHECKPOINT = "data/cache/stage5/runs/baseline_resnet50/best.pt"
COORDINATE_SPACE = "oriented_normalized_xyxy"
MOBILENET_NOT_A_RUNTIME_FALLBACK = True


def score_band(score: float) -> str:
    if score >= ADVISORY_SCORE:
        return "advisory"
    if score >= UNCERTAIN_SCORE:
        return "uncertain"
    return "suppressed"
