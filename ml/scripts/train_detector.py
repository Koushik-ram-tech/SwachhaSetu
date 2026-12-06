#!/usr/bin/env python3
"""Config-driven Faster R-CNN training for TACO-1 v2. Does not touch the test set.

Default config is the Stage 5.4 MobileNetV3-Large FPN run. Pass
ml/configs/baseline_resnet50.json only if intentionally reproducing ResNet-50;
that completed experiment lives under data/cache/stage5/runs/baseline_resnet50/
and must not be overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import shutil
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.dataset import TacoLitterDetection, collate_detection  # noqa: E402
from swachhasetu_vision.detectors import build_detector, hub_weight_path, parameter_report  # noqa: E402
from swachhasetu_vision.metrics import coco_map, greedy_prf, summarize_prf, xyxy_to_coco_det  # noqa: E402
from swachhasetu_vision.transforms import EvalTransform, TrainTransform  # noqa: E402

STOP = False
DEFAULT_CONFIG = ROOT / "ml" / "configs" / "lightweight_mobilenet_v3_large_fpn.json"
PROTECTED_OUTPUT = "data/cache/stage5/runs/baseline_resnet50"


def handle_stop(signum, frame):  # noqa: ARG001
    global STOP
    STOP = True
    print(f"received signal {signum}; will save latest after this step", flush=True)


def seed_all(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pick_device(preferred: str) -> tuple[torch.device, str]:
    if preferred == "cpu":
        return torch.device("cpu"), "requested_cpu"
    if preferred == "mps":
        if torch.backends.mps.is_available():
            return torch.device("mps"), "requested_mps"
        return torch.device("cpu"), "requested_mps_unavailable_cpu_fallback"
    if torch.backends.mps.is_available():
        return torch.device("mps"), "auto_mps"
    return torch.device("cpu"), "auto_cpu"


def memory_note(device: torch.device) -> dict:
    note = {"device": str(device)}
    if device.type == "mps" and hasattr(torch, "mps"):
        try:
            note["mps_allocated_bytes"] = int(torch.mps.current_allocated_memory())
        except Exception as exc:  # noqa: BLE001
            note["mps_allocated_error"] = str(exc)
    return note


def train_one_epoch(model, loader, optimizer, device, max_batches=None) -> dict:
    model.train()
    loss_sum = 0.0
    n = 0
    t0 = time.perf_counter()
    for batch_i, (images, targets) in enumerate(loader, start=1):
        if STOP:
            break
        images = [image.to(device) for image in images]
        targets = [
            {k: (v.to(device) if torch.is_tensor(v) else v) for k, v in t.items() if k != "file_name"}
            for t in targets
        ]
        losses = model(images, targets)
        total = sum(losses.values())
        if not torch.isfinite(total):
            raise RuntimeError(f"non-finite loss { {k: float(v) for k, v in losses.items()} }")
        optimizer.zero_grad(set_to_none=True)
        total.backward()
        optimizer.step()
        loss_sum += float(total.detach().cpu())
        n += 1
        if max_batches and batch_i >= max_batches:
            break
    return {
        "mean_loss": loss_sum / n if n else None,
        "batches": n,
        "seconds": time.perf_counter() - t0,
    }


@torch.inference_mode()
def evaluate(model, loader, gt_json: Path, device, score_thr: float, iou_thr: float) -> dict:
    model.eval()
    detections = []
    prf = {"tp": 0, "fp": 0, "fn": 0}
    t0 = time.perf_counter()
    for images, targets in loader:
        images_dev = [image.to(device) for image in images]
        outputs = model(images_dev)
        for output, target in zip(outputs, targets):
            boxes = output["boxes"].detach().cpu()
            scores = output["scores"].detach().cpu()
            labels = output["labels"].detach().cpu()
            image_id = int(target["image_id"].item())
            detections.extend(xyxy_to_coco_det(image_id, boxes, scores, labels))
            part = greedy_prf(boxes, scores, target["boxes"], score_thr, iou_thr)
            prf["tp"] += part["tp"]
            prf["fp"] += part["fp"]
            prf["fn"] += part["fn"]
    maps = coco_map(gt_json, detections)
    maps["prf"] = summarize_prf(prf)
    maps["prf"]["score_threshold"] = score_thr
    maps["prf"]["iou_threshold"] = iou_thr
    maps["seconds"] = time.perf_counter() - t0
    maps["n_raw_detections"] = len(detections)
    return maps


def save_ckpt(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    torch.save(payload, tmp)
    os.replace(tmp, path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "mps"])
    parser.add_argument("--mode", default="full", choices=["smoke", "pilot", "full", "resume"])
    parser.add_argument("--resume", type=Path, default=None)
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    seed_all(int(cfg["seed"]))
    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    out = ROOT / cfg["output_dir"]
    if PROTECTED_OUTPUT in str(out):
        print("refusing to write into the completed ResNet-50 run directory", file=sys.stderr)
        return 2
    if args.mode == "smoke":
        out = out / "smoke"
    elif args.mode == "pilot":
        out = out / "pilot"
    out.mkdir(parents=True, exist_ok=True)

    manifest = ROOT / cfg["manifest_dir"]
    image_root = ROOT / cfg["image_root"]
    train_json = manifest / "taco1_train.json"
    val_json = manifest / "taco1_val.json"
    if not train_json.is_file() or not val_json.is_file():
        print("missing v2 manifests", file=sys.stderr)
        return 1

    device, device_reason = pick_device(args.device)
    print(f"device={device} reason={device_reason} architecture={cfg['architecture']}", flush=True)

    train_ds = TacoLitterDetection(train_json, image_root, transforms=TrainTransform(cfg["train_flip_p"]))
    val_ds = TacoLitterDetection(val_json, image_root, transforms=EvalTransform())
    train_loader = DataLoader(
        train_ds,
        batch_size=int(cfg["batch_size"]),
        shuffle=True,
        num_workers=int(cfg["num_workers"]),
        collate_fn=collate_detection,
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=1,
        shuffle=False,
        num_workers=0,
        collate_fn=collate_detection,
    )

    def construct():
        return build_detector(
            cfg["architecture"], int(cfg["num_classes"]), int(cfg["min_size"]), int(cfg["max_size"])
        )

    try:
        model, weight_meta = construct()
        model.to(device)
    except Exception as exc:  # noqa: BLE001
        if device.type != "cpu":
            print(f"build/move failed on {device}: {exc}; falling back to CPU", flush=True)
            device, device_reason = torch.device("cpu"), f"fallback_after_error:{type(exc).__name__}"
            model, weight_meta = construct()
            model.to(device)
        else:
            raise

    local = hub_weight_path(weight_meta.get("hub_globs", []))
    weight_meta["local_checksum"] = None
    if local:
        weight_meta["local_file"] = str(local)
        weight_meta["local_checksum"] = sha256_file(local)
    weight_meta["parameter_report"] = parameter_report(model)

    optimizer = torch.optim.SGD(
        [p for p in model.parameters() if p.requires_grad],
        lr=float(cfg["lr"]),
        momentum=float(cfg["momentum"]),
        weight_decay=float(cfg["weight_decay"]),
    )
    scheduler = torch.optim.lr_scheduler.MultiStepLR(
        optimizer, milestones=cfg["lr_step_epochs"], gamma=float(cfg["lr_gamma"])
    )

    start_epoch = 1
    best_map = -1.0
    best_epoch = None
    history = []
    if args.resume and args.resume.is_file():
        ckpt = torch.load(args.resume, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["model"])
        optimizer.load_state_dict(ckpt["optimizer"])
        scheduler.load_state_dict(ckpt["scheduler"])
        start_epoch = int(ckpt["epoch"]) + 1
        best_map = float(ckpt.get("best_map", -1))
        best_epoch = ckpt.get("best_epoch")
        history = ckpt.get("history", [])
        print(f"resumed {args.resume} next_epoch={start_epoch}", flush=True)

    run_meta = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "device": str(device),
        "device_reason": device_reason,
        "python": sys.version,
        "torch": torch.__version__,
        "platform": platform.platform(),
        "config": cfg,
        "weight_meta": weight_meta,
        "train_json_sha256": sha256_file(train_json),
        "val_json_sha256": sha256_file(val_json),
        "n_train": len(train_ds),
        "n_val": len(val_ds),
        "test_set_used": False,
        "free_gib": shutil.disk_usage(out).free / (1024**3),
        "baseline_run_untouched": True,
    }
    (out / "run_meta.json").write_text(json.dumps(run_meta, indent=2) + "\n", encoding="utf-8")

    if args.mode == "smoke":
        before = [p.detach().cpu().clone() for p in model.parameters() if p.requires_grad]
        stats = train_one_epoch(model, train_loader, optimizer, device, max_batches=4)
        after = [p.detach().cpu().clone() for p in model.parameters() if p.requires_grad]
        changed = any(not torch.equal(a, b) for a, b in zip(before, after))
        val = evaluate(model, val_loader, val_json, device, cfg["score_threshold_for_prf"], cfg["iou_threshold_for_prf"])
        report = {"train": stats, "params_updated": changed, "val": val, "memory": memory_note(device)}
        (out / "smoke.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2)[:4000], flush=True)
        return 0 if stats["mean_loss"] is not None and changed else 1

    max_epochs = 1 if args.mode == "pilot" else int(cfg["max_epochs"])
    patience = int(cfg["early_stopping_patience"])
    idle = 0
    log_path = out / "metrics.jsonl"

    for epoch in range(start_epoch, max_epochs + 1):
        if STOP:
            break
        if shutil.disk_usage(out).free / (1024**3) < 15:
            print("disk floor reached; stopping", flush=True)
            break
        print(f"epoch {epoch}/{max_epochs} start", flush=True)
        train_stats = train_one_epoch(model, train_loader, optimizer, device)
        try:
            val_stats = evaluate(
                model, val_loader, val_json, device, cfg["score_threshold_for_prf"], cfg["iou_threshold_for_prf"]
            )
        except Exception as exc:  # noqa: BLE001
            if device.type == "mps":
                print(f"val failed on MPS ({exc}); retry CPU", flush=True)
                device = torch.device("cpu")
                device_reason = f"val_fallback_cpu:{type(exc).__name__}"
                model.to(device)
                val_stats = evaluate(
                    model, val_loader, val_json, device, cfg["score_threshold_for_prf"], cfg["iou_threshold_for_prf"]
                )
            else:
                raise
        scheduler.step()
        row = {
            "epoch": epoch,
            "train": train_stats,
            "val": val_stats,
            "lr": optimizer.param_groups[0]["lr"],
            "memory": memory_note(device),
            "utc": datetime.now(timezone.utc).isoformat(),
        }
        history.append(row)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        print(
            f"epoch {epoch} loss={train_stats['mean_loss']:.4f} "
            f"map50_95={val_stats['map50_95']:.4f} ap50={val_stats['ap50']:.4f} "
            f"sec_train={train_stats['seconds']:.1f}",
            flush=True,
        )
        payload = {
            "epoch": epoch,
            "model": model.state_dict(),
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(),
            "best_map": best_map,
            "best_epoch": best_epoch,
            "history": history,
            "config": cfg,
            "device_reason": device_reason,
        }
        latest = out / "latest.pt"
        save_ckpt(latest, payload)
        map_now = float(val_stats["map50_95"])
        if map_now > best_map:
            best_map = map_now
            best_epoch = epoch
            idle = 0
            save_ckpt(out / "best.pt", payload)
            print(f"new best map50_95={best_map:.4f} epoch={epoch}", flush=True)
        else:
            idle += 1
            if args.mode == "full" and idle >= patience:
                print(f"early stop patience={patience} best_epoch={best_epoch}", flush=True)
                break

    (out / "history.json").write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        if history:
            epochs = [r["epoch"] for r in history]
            plt.figure()
            plt.plot(epochs, [r["train"]["mean_loss"] for r in history], label="train_loss")
            plt.xlabel("epoch")
            plt.ylabel("loss")
            plt.legend()
            plt.savefig(out / "curve_loss.png")
            plt.close()
            plt.figure()
            plt.plot(epochs, [r["val"]["map50_95"] for r in history], label="map50_95")
            plt.plot(epochs, [r["val"]["ap50"] for r in history], label="ap50")
            plt.xlabel("epoch")
            plt.legend()
            plt.savefig(out / "curve_ap.png")
            plt.close()
    except Exception as exc:  # noqa: BLE001
        print("curve plot skipped", exc, flush=True)

    rel_config = args.config if args.config.is_absolute() else args.config
    try:
        rel_config = Path(args.config).resolve().relative_to(ROOT)
    except ValueError:
        rel_config = args.config
    resume_cmd = (
        "ml/.venv/bin/python ml/scripts/train_detector.py "
        f"--config {rel_config} --mode resume --resume {out / 'latest.pt'}"
    )
    summary = {
        "mode": args.mode,
        "completed_epochs": [r["epoch"] for r in history],
        "best_epoch": best_epoch,
        "best_map50_95": best_map,
        "device": str(device),
        "device_reason": device_reason,
        "latest": str(out / "latest.pt") if (out / "latest.pt").exists() else None,
        "best": str(out / "best.pt") if (out / "best.pt").exists() else None,
        "interrupted": STOP,
        "resume_command": resume_cmd,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
