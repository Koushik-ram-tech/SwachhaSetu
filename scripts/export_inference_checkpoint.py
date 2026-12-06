#!/usr/bin/env python3
"""Copy trained ResNet-50 parameters into an inference-only artifact. Does not retrain."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt"
DEST = ROOT / "data/cache/stage5/runs/baseline_resnet50/inference_only.pt"
EXPECTED = "89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83"
MODEL_NAME = "torchvision.models.detection.fasterrcnn_resnet50_fpn"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    site = ROOT / "ml/.venv/lib/python3.11/site-packages"
    if site.is_dir() and str(site) not in sys.path:
        sys.path.insert(0, str(site))
    import torch

    if not SOURCE.is_file():
        print("missing training checkpoint", file=sys.stderr)
        return 1
    source_hash = sha256_file(SOURCE)
    if source_hash != EXPECTED:
        print(f"refusing to export: source hash {source_hash} != {EXPECTED}", file=sys.stderr)
        return 1
    try:
        payload = torch.load(SOURCE, map_location="cpu", weights_only=True)
    except Exception:
        payload = torch.load(SOURCE, map_location="cpu", weights_only=False)
    if not isinstance(payload, dict) or "model" not in payload:
        print("unrecognized checkpoint", file=sys.stderr)
        return 1
    artifact = {
        "kind": "inference_only",
        "model": payload["model"],
        "config": payload.get("config") or {},
        "source_checkpoint_sha256": source_hash,
        "architecture": MODEL_NAME,
        "optimizer_excluded": True,
    }
    DEST.parent.mkdir(parents=True, exist_ok=True)
    torch.save(artifact, DEST)
    print(DEST)
    print(f"bytes={DEST.stat().st_size}")
    print(f"sha256={sha256_file(DEST)}")
    print(f"source_sha256={source_hash}")
    print(f"source_bytes={SOURCE.stat().st_size}")
    print(f"keys_dropped={[key for key in payload.keys() if key != 'model' and key != 'config']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
