#!/usr/bin/env python3
"""Parameter and freeze-layer report for ResNet-50 FPN and MobileNetV3-Large FPN."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.detectors import (  # noqa: E402
    MOBILENET_LARGE_FPN,
    RESNET50,
    build_detector,
    hub_weight_path,
    parameter_report,
)


def main() -> int:
    out = ROOT / "ml" / "manifests" / "v2" / "detector_parameter_report.json"
    rows = {}
    for key, arch in (("resnet50_fpn", RESNET50), ("mobilenet_v3_large_fpn", MOBILENET_LARGE_FPN)):
        model, meta = build_detector(arch, 2, 640, 1024)
        report = parameter_report(model)
        local = hub_weight_path(meta.get("hub_globs", []))
        rows[key] = {
            "architecture": arch,
            "weight_meta": {k: v for k, v in meta.items() if k != "hub_globs"},
            "local_coco_weights": str(local) if local else None,
            "input_min_size": 640,
            "input_max_size": 1024,
            **report,
        }
        del model
    out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "first_frozen" and kk != "first_trainable"} for k, v in rows.items()}, indent=2))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
