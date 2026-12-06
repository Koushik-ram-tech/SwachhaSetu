#!/usr/bin/env python3
"""CPU/MPS latency and size comparison on the TACO-1 v2 validation set. Test unused."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.dataset import TacoLitterDetection, collate_detection  # noqa: E402
from swachhasetu_vision.detectors import build_detector, parameter_report  # noqa: E402
from swachhasetu_vision.paths import IMAGES_DIR, MANIFESTS_V2  # noqa: E402
from swachhasetu_vision.transforms import EvalTransform  # noqa: E402


def load_model(ckpt_path: Path, device: torch.device):
    payload = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    cfg = payload["config"]
    model, _ = build_detector(cfg["architecture"], int(cfg["num_classes"]), int(cfg["min_size"]), int(cfg["max_size"]))
    model.load_state_dict(payload["model"])
    model.to(device)
    model.eval()
    return model, cfg, payload


def sync(device: torch.device) -> None:
    if device.type == "mps" and hasattr(torch, "mps"):
        torch.mps.synchronize()


def latency_ms(model, loader, device: torch.device, warmup: int, max_images: int | None) -> dict:
    times = []
    n = 0
    with torch.inference_mode():
        for images, _targets in loader:
            images_dev = [image.to(device) for image in images]
            if n < warmup:
                _ = model(images_dev)
                sync(device)
                n += 1
                continue
            sync(device)
            t0 = time.perf_counter()
            _ = model(images_dev)
            sync(device)
            times.append((time.perf_counter() - t0) * 1000.0)
            n += 1
            if max_images and (n - warmup) >= max_images:
                break
    times.sort()
    if not times:
        return {"n": 0}
    return {
        "n": len(times),
        "warmup": warmup,
        "median_ms": statistics.median(times),
        "p95_ms": times[max(0, int(round(0.95 * (len(times) - 1))))],
        "mean_ms": statistics.mean(times),
        "min_ms": times[0],
        "max_ms": times[-1],
    }


def state_dict_bytes(state) -> int:
    buf = Path("/tmp/swachhasetu_state_tmp.pt")
    torch.save(state, buf)
    size = buf.stat().st_size
    buf.unlink(missing_ok=True)
    return size


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resnet", type=Path, default=ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt")
    parser.add_argument(
        "--mobilenet",
        type=Path,
        default=ROOT / "data/cache/stage5/runs/lightweight_mobilenet_v3_large_fpn/best.pt",
    )
    parser.add_argument("--warmup", type=int, default=5)
    args = parser.parse_args()
    val_json = MANIFESTS_V2 / "taco1_val.json"
    ds = TacoLitterDetection(val_json, IMAGES_DIR, transforms=EvalTransform())
    loader = DataLoader(ds, batch_size=1, shuffle=False, num_workers=0, collate_fn=collate_detection)
    report = {"n_val": len(ds), "test_set_used": False, "warmup": args.warmup, "models": {}}
    for name, ckpt in (("resnet50_fpn", args.resnet), ("mobilenet_v3_large_fpn", args.mobilenet)):
        if not ckpt.is_file():
            report["models"][name] = {"error": f"missing {ckpt}"}
            continue
        cpu_model, cfg, payload = load_model(ckpt, torch.device("cpu"))
        params = parameter_report(cpu_model)
        infer_bytes = state_dict_bytes(cpu_model.state_dict())
        row = {
            "checkpoint": str(ckpt),
            "checkpoint_bytes": ckpt.stat().st_size,
            "inference_state_dict_bytes": infer_bytes,
            "architecture": cfg["architecture"],
            "selected_epoch_in_file": payload.get("epoch"),
            "best_epoch_field": payload.get("best_epoch"),
            **params,
            "latency": {},
        }
        row["latency"]["cpu"] = latency_ms(cpu_model, loader, torch.device("cpu"), args.warmup, None)
        del cpu_model
        if torch.backends.mps.is_available():
            mps_model, _, _ = load_model(ckpt, torch.device("mps"))
            if hasattr(torch, "mps"):
                try:
                    row["mps_allocated_bytes_after_load"] = int(torch.mps.current_allocated_memory())
                except Exception as exc:  # noqa: BLE001
                    row["mps_allocated_error"] = str(exc)
            row["latency"]["mps"] = latency_ms(mps_model, loader, torch.device("mps"), args.warmup, None)
            del mps_model
        report["models"][name] = row
    out = ROOT / "data/cache/stage5/runs/stage54_inference_comparison.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2)[:8000])
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
