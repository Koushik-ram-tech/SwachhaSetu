#!/usr/bin/env python3
"""Verify the isolated ML venv. Does not download COCO/ImageNet weights."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))
OUT = ROOT / "ml" / "manifests" / "environment_verification.json"


def main() -> int:
    import numpy
    import PIL
    import torch
    import torchvision
    from torchvision.models.detection import (
        fasterrcnn_mobilenet_v3_large_fpn,
        fasterrcnn_resnet50_fpn,
    )
    from torchvision.ops import nms, roi_align

    report: dict = {
        "python": sys.version,
        "executable": sys.executable,
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "pillow": PIL.__version__,
        "numpy": numpy.__version__,
        "cuda_available": bool(torch.cuda.is_available()),
        "mps_built": bool(torch.backends.mps.is_built()),
        "mps_available": bool(torch.backends.mps.is_available()),
        "notes": [
            "CUDA packages were not installed.",
            "weights=None and weights_backbone=None: no pretrained download.",
            "MPS availability is not by itself a full training-pipeline guarantee.",
        ],
        "ops": {},
    }

    def run_ops(device_name: str) -> dict:
        device = torch.device(device_name)
        boxes = torch.tensor(
            [[0.0, 0.0, 10.0, 10.0], [1.0, 1.0, 11.0, 11.0], [50.0, 50.0, 60.0, 60.0]],
            device=device,
        )
        scores = torch.tensor([0.9, 0.8, 0.7], device=device)
        keep = nms(boxes, scores, 0.5)
        feat = torch.rand(1, 16, 32, 32, device=device)
        rois = torch.tensor([[0.0, 2.0, 2.0, 10.0, 10.0]], device=device)
        aligned = roi_align(feat, rois, output_size=7)
        return {
            "nms_keep": keep.detach().cpu().tolist(),
            "roi_align_shape": list(aligned.shape),
            "ok": True,
        }

    def frcnn(ctor, device_name: str) -> dict:
        device = torch.device(device_name)
        model = ctor(weights=None, weights_backbone=None, num_classes=2)
        model.to(device)
        model.train()
        image = torch.rand(3, 240, 240, device=device)
        target = {
            "boxes": torch.tensor([[20.0, 20.0, 80.0, 80.0]], device=device),
            "labels": torch.tensor([1], dtype=torch.int64, device=device),
        }
        losses = model([image], [target])
        total = sum(losses.values())
        total.backward()
        return {
            "ok": True,
            "loss_sum": float(total.detach().cpu()),
            "loss_keys": sorted(losses),
        }

    for device in ["cpu"] + (["mps"] if report["mps_available"] else []):
        try:
            report["ops"][f"nms_roi_{device}"] = run_ops(device)
        except Exception as exc:  # noqa: BLE001 — record the real operator failure
            report["ops"][f"nms_roi_{device}"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        for name, ctor in [
            ("fasterrcnn_resnet50_fpn", fasterrcnn_resnet50_fpn),
            ("fasterrcnn_mobilenet_v3_large_fpn", fasterrcnn_mobilenet_v3_large_fpn),
        ]:
            key = f"{name}_{device}"
            try:
                report["ops"][key] = frcnn(ctor, device)
            except Exception as exc:  # noqa: BLE001
                report["ops"][key] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    failed = [k for k, v in report["ops"].items() if not v.get("ok")]
    if failed:
        print("FAILED:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
