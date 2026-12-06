#!/usr/bin/env python3
"""Measure RSS for OR-Tools planning and ResNet-50 CPU inference. Synthetic JPEG only."""

from __future__ import annotations

import gc
import io
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("SWACHHASETU_ROOT") or Path(__file__).resolve().parents[1])
OUT = ROOT / "docs/stage8_memory_measurement.json"


def rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if platform.system() == "Darwin":
        return int(usage)
    return int(usage) * 1024


def snapshot(label: str, extra: dict | None = None) -> dict:
    row = {"label": label, "rss_bytes": rss_bytes(), "rss_mib": round(rss_bytes() / (1024 * 1024), 1)}
    if extra:
        row.update(extra)
    return row


def measure_planning() -> dict:
    sys.path.insert(0, str(ROOT / "backend"))
    points = [snapshot("import_start")]
    from app.stage3.examples import base_problem
    from app.stage3.solve import solve

    gc.collect()
    points.append(snapshot("after_solver_import"))
    started = time.perf_counter()
    result = solve(base_problem(), time_limit_s=5.0)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    points.append(
        snapshot(
            "after_hand_checked_solve",
            {
                "solver_status": result.solver_status,
                "validator_outcome": result.validator_outcome,
                "elapsed_ms": elapsed_ms,
            },
        )
    )
    return {"process": "planning", "python": sys.executable, "points": points, "peak_rss_mib": max(p["rss_mib"] for p in points)}


def measure_detection() -> dict:
    site = ROOT / "ml/.venv/lib/python3.11/site-packages"
    if site.is_dir():
        sys.path.insert(0, str(site))
    sys.path.insert(0, str(ROOT / "backend"))
    points = [snapshot("import_start")]
    from PIL import Image

    from app.stage5.detector import ResNetDetector
    from app.stage5.protocol import EXPECTED_CHECKPOINT_SHA256

    configured = os.environ.get("DETECTION_CHECKPOINT", "").strip()
    inference = ROOT / "data/cache/stage5/runs/baseline_resnet50/inference_only.pt"
    training = ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt"
    checkpoint = Path(configured) if configured else (inference if inference.is_file() else training)
    image = Image.new("RGB", (640, 480), (40, 80, 50))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80)
    payload = buffer.getvalue()
    gc.collect()
    points.append(snapshot("after_detector_import", {"checkpoint": str(checkpoint)}))
    detector = ResNetDetector(checkpoint, EXPECTED_CHECKPOINT_SHA256, device="cpu")
    detector.ensure_loaded()
    points.append(snapshot("after_model_load"))
    started = time.perf_counter()
    result = detector.analyze(payload)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    points.append(
        snapshot(
            "after_cpu_inference",
            {
                "elapsed_ms": elapsed_ms,
                "box_count": len(result.detections),
                "width": result.width,
                "height": result.height,
                "advisory_not_weight": True,
            },
        )
    )
    return {
        "process": "detection",
        "python": sys.executable,
        "checkpoint": str(checkpoint),
        "points": points,
        "peak_rss_mib": max(p["rss_mib"] for p in points),
    }


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode == "planning":
        print(json.dumps(measure_planning(), indent=2))
        return 0
    if mode == "detection":
        print(json.dumps(measure_detection(), indent=2))
        return 0
    if mode == "combined":
        planning = measure_planning()
        detection = measure_detection()
        payload = {
            "process": "combined_same_process",
            "python": sys.executable,
            "planning": planning,
            "detection": detection,
            "peak_rss_mib": max(planning["peak_rss_mib"], detection["peak_rss_mib"]),
        }
        print(json.dumps(payload, indent=2))
        return 0

    backend_py = ROOT / "backend/.venv/bin/python"
    ml_py = ROOT / "ml/.venv/bin/python"
    script = str(Path(__file__))
    planning = json.loads(subprocess.check_output([str(backend_py), script, "planning"], cwd=ROOT, text=True))
    detection = json.loads(subprocess.check_output([str(ml_py), script, "detection"], cwd=ROOT, text=True))
    combined_peak = round(planning["peak_rss_mib"] + detection["peak_rss_mib"], 1)
    payload = {
        "measured_at": time.strftime("%Y-%m-%d"),
        "host": platform.platform(),
        "note": "Planning and detection were measured in separate processes. Combined peak is the sum of the two peaks, which overestimates a single process that already shares the interpreter.",
        "planning": planning,
        "detection": detection,
        "sum_of_peaks_mib": combined_peak,
        "recommended_ram_gib_floor": 4 if combined_peak > 1800 else 2,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    os.chdir(ROOT)
    raise SystemExit(main())
