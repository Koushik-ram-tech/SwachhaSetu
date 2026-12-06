#!/usr/bin/env python3
"""Compare advisory boxes from best.pt and inference_only.pt on a synthetic JPEG. No TACO test set."""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRAINING = ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt"
INFERENCE = ROOT / "data/cache/stage5/runs/baseline_resnet50/inference_only.pt"
EXPECTED_SOURCE = "89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83"
EXPECTED_INFERENCE = "e866b79b97750d1e149ac844c8c14f75c693446d55098a741f11fee7b55d0731"
OUT = ROOT / "docs/stage83_inference_equivalence.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def boxes(result) -> list[list[float]]:
    rows = []
    for box in result.detections:
        rows.append([round(v, 6) for v in box.xyxy_normalized] + [round(box.score, 6)])
    return sorted(rows)


def main() -> int:
    site = ROOT / "ml/.venv/lib/python3.11/site-packages"
    if site.is_dir():
        sys.path.insert(0, str(site))
    sys.path.insert(0, str(ROOT / "backend"))
    from PIL import Image

    from app.stage5.detector import ResNetDetector
    from app.stage5.protocol import EXPECTED_CHECKPOINT_SHA256

    source_hash = sha256_file(TRAINING)
    inference_hash = sha256_file(INFERENCE)
    if source_hash != EXPECTED_SOURCE or source_hash != EXPECTED_CHECKPOINT_SHA256:
        print("training checkpoint hash mismatch", file=sys.stderr)
        return 1
    if inference_hash != EXPECTED_INFERENCE:
        print("inference artifact hash mismatch", file=sys.stderr)
        return 1
    image = Image.new("RGB", (640, 480), (40, 80, 50))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80)
    payload = buffer.getvalue()
    original = ResNetDetector(TRAINING, EXPECTED_SOURCE, device="cpu").analyze(payload)
    stripped = ResNetDetector(INFERENCE, EXPECTED_SOURCE, device="cpu").analyze(payload)
    original_boxes = boxes(original)
    stripped_boxes = boxes(stripped)
    payload_out = {
        "fixture": "synthetic_640x480_jpeg_not_taco_test",
        "source_checkpoint_sha256": source_hash,
        "inference_artifact_sha256": inference_hash,
        "source_reported_sha256": original.checkpoint_sha256,
        "inference_reported_sha256": stripped.checkpoint_sha256,
        "original_box_count": len(original_boxes),
        "inference_box_count": len(stripped_boxes),
        "boxes_equal": original_boxes == stripped_boxes,
        "original_ms": original.duration_ms,
        "inference_ms": stripped.duration_ms,
    }
    OUT.write_text(json.dumps(payload_out, indent=2) + "\n")
    print(json.dumps(payload_out, indent=2))
    return 0 if payload_out["boxes_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
