#!/usr/bin/env python3
"""Stage 5.5 validation-only comparative analysis. Never loads taco1_test.json."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from PIL import ImageDraw, ImageFont
from torch.utils.data import DataLoader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.dataset import TacoLitterDetection, collate_detection  # noqa: E402
from swachhasetu_vision.detectors import build_detector  # noqa: E402
from swachhasetu_vision.images import open_taco_rgb  # noqa: E402
from swachhasetu_vision.metrics import coco_map, greedy_prf, summarize_prf, xyxy_to_coco_det  # noqa: E402
from swachhasetu_vision.paths import IMAGES_DIR, MANIFESTS_V2  # noqa: E402
from swachhasetu_vision.split_guard import command_line_forbids_test, ensure_not_test_manifest  # noqa: E402
from swachhasetu_vision.transforms import EvalTransform  # noqa: E402

OUT = ROOT / "data/cache/stage5/runs/stage55"
MANIFEST_OUT = MANIFESTS_V2 / "stage55_val_analysis.json"
TEST_NAME = "taco1_test.json"
IOU = 0.5
THRESHOLDS = [round(x, 2) for x in np.arange(0.10, 0.91, 0.05)]
COCO_SMALL = 32.0 * 32.0
COCO_MEDIUM = 96.0 * 96.0
MIN_SIZE = 640
MAX_SIZE = 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_no_test_loaded(val_json: Path) -> None:
    command_line_forbids_test(sys.argv)
    ensure_not_test_manifest(val_json, role="stage55_validation")


def resize_scale(width: int, height: int, min_size: int = MIN_SIZE, max_size: int = MAX_SIZE) -> float:
    short = float(min(width, height))
    long = float(max(width, height))
    scale = min_size / short
    if long * scale > max_size:
        scale = max_size / long
    return float(scale)


def coco_size_bin(area: float) -> str:
    if area < COCO_SMALL:
        return "small"
    if area < COCO_MEDIUM:
        return "medium"
    return "large"


def box_iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=np.float64)
    area_a = np.clip(a[:, 2] - a[:, 0], 0, None) * np.clip(a[:, 3] - a[:, 1], 0, None)
    area_b = np.clip(b[:, 2] - b[:, 0], 0, None) * np.clip(b[:, 3] - b[:, 1], 0, None)
    lt = np.maximum(a[:, None, :2], b[:, :2])
    rb = np.minimum(a[:, None, 2:], b[:, 2:])
    wh = np.clip(rb - lt, 0, None)
    inter = wh[:, :, 0] * wh[:, :, 1]
    return inter / (area_a[:, None] + area_b - inter + 1e-6)


def greedy_match(pred_boxes: np.ndarray, pred_scores: np.ndarray, gt_boxes: np.ndarray, thr: float, iou_thr: float):
    keep = pred_scores >= thr
    boxes = pred_boxes[keep]
    scores = pred_scores[keep]
    keep_idx = np.where(keep)[0]
    n_gt = len(gt_boxes)
    n_pred = len(boxes)
    matched_gt: set[int] = set()
    matched_pred: set[int] = set()
    pairs = []
    if n_gt and n_pred:
        ious = box_iou_matrix(boxes, gt_boxes)
        for pi in range(n_pred):
            for gi in range(n_gt):
                pairs.append((float(ious[pi, gi]), pi, gi))
        pairs.sort(reverse=True)
        for iou, pi, gi in pairs:
            if iou < iou_thr:
                break
            if pi in matched_pred or gi in matched_gt:
                continue
            matched_pred.add(pi)
            matched_gt.add(gi)
    fp_local = []
    fp_bg = []
    if n_pred and n_gt:
        ious = box_iou_matrix(boxes, gt_boxes)
        max_iou = ious.max(axis=1)
    elif n_pred:
        max_iou = np.zeros(n_pred)
    else:
        max_iou = np.array([])
    for pi in range(n_pred):
        if pi in matched_pred:
            continue
        if n_gt and max_iou[pi] >= 0.10:
            fp_local.append(int(keep_idx[pi]))
        else:
            fp_bg.append(int(keep_idx[pi]))
    return {
        "tp": len(matched_pred),
        "fp": n_pred - len(matched_pred),
        "fn": n_gt - len(matched_gt),
        "n_pred": n_pred,
        "n_gt": n_gt,
        "matched_gt": sorted(matched_gt),
        "unmatched_gt": [i for i in range(n_gt) if i not in matched_gt],
        "fp_background_orig": fp_bg,
        "fp_localization_orig": fp_local,
        "kept_scores": scores.tolist(),
    }


def load_model(ckpt_path: Path, device: torch.device):
    payload = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    cfg = payload["config"]
    model, _ = build_detector(cfg["architecture"], int(cfg["num_classes"]), int(cfg["min_size"]), int(cfg["max_size"]))
    model.load_state_dict(payload["model"])
    model.to(device)
    model.eval()
    return model, cfg, payload


def collect_detections(name: str, ckpt: Path, ds, device: torch.device) -> dict:
    model, cfg, payload = load_model(ckpt, device)
    images_out = []
    coco_dets = []
    with torch.inference_mode():
        for image, target in DataLoader(ds, batch_size=1, shuffle=False, collate_fn=collate_detection):
            out = model([image[0].to(device)])[0]
            boxes = out["boxes"].detach().cpu().numpy()
            scores = out["scores"].detach().cpu().numpy()
            labels = out["labels"].detach().cpu().numpy()
            gt = target[0]["boxes"].numpy()
            image_id = int(target[0]["image_id"].item())
            info = ds.images[image_id]
            width, height = int(info["width"]), int(info["height"])
            scale = resize_scale(width, height, int(cfg["min_size"]), int(cfg["max_size"]))
            gt_areas = []
            for box in gt:
                gt_areas.append(float(max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])))
            row = {
                "image_id": image_id,
                "file_name": info["file_name"],
                "width": width,
                "height": height,
                "resize_scale": scale,
                "n_gt": int(len(gt)),
                "gt_boxes": gt.tolist(),
                "gt_areas": gt_areas,
                "pred_boxes": boxes.tolist(),
                "pred_scores": scores.tolist(),
            }
            images_out.append(row)
            coco_dets.extend(
                xyxy_to_coco_det(
                    image_id,
                    torch.tensor(boxes) if len(boxes) else torch.zeros((0, 4)),
                    torch.tensor(scores) if len(scores) else torch.zeros((0,)),
                    torch.tensor(labels) if len(labels) else torch.zeros((0,), dtype=torch.int64),
                )
            )
    del model
    return {
        "name": name,
        "checkpoint": str(ckpt),
        "architecture": cfg["architecture"],
        "min_size": cfg["min_size"],
        "max_size": cfg["max_size"],
        "ckpt_epoch_field": payload.get("epoch"),
        "images": images_out,
        "coco_dets": coco_dets,
    }


def prf_from_match(m: dict) -> dict:
    return summarize_prf({"tp": m["tp"], "fp": m["fp"], "fn": m["fn"]})


def analyze_model(dump: dict, val_json: Path) -> dict:
    maps = coco_map(val_json, dump["coco_dets"])
    images = dump["images"]
    at05 = {"tp": 0, "fp": 0, "fn": 0}
    size_fn = defaultdict(int)
    size_gt = defaultdict(int)
    size_tp = defaultdict(int)
    scaled_fn = defaultdict(int)
    scaled_gt = defaultdict(int)
    crowded = {"n_images": 0, "tp": 0, "fp": 0, "fn": 0, "n_gt": 0}
    sparse = {"n_images": 0, "tp": 0, "fp": 0, "fn": 0, "n_gt": 0}
    fp_bg = 0
    fp_loc = 0
    tp_scores = []
    fp_scores = []
    fn_examples = []
    per_image = []
    for row in images:
        gt = np.array(row["gt_boxes"], dtype=np.float32).reshape(-1, 4)
        pred_b = np.array(row["pred_boxes"], dtype=np.float32).reshape(-1, 4)
        pred_s = np.array(row["pred_scores"], dtype=np.float32)
        match = greedy_match(pred_b, pred_s, gt, 0.5, IOU)
        at05["tp"] += match["tp"]
        at05["fp"] += match["fp"]
        at05["fn"] += match["fn"]
        fp_bg += len(match["fp_background_orig"])
        fp_loc += len(match["fp_localization_orig"])
        keep = pred_s >= 0.5
        kept_scores = pred_s[keep]
        # reconstruct tp/fp scores
        boxes = pred_b[keep]
        n_pred = len(boxes)
        matched_pred: set[int] = set()
        if len(gt) and n_pred:
            ious = box_iou_matrix(boxes, gt)
            pairs = [(float(ious[pi, gi]), pi, gi) for pi in range(n_pred) for gi in range(len(gt))]
            pairs.sort(reverse=True)
            used_g = set()
            for iou, pi, gi in pairs:
                if iou < IOU:
                    break
                if pi in matched_pred or gi in used_g:
                    continue
                matched_pred.add(pi)
                used_g.add(gi)
        for pi, score in enumerate(kept_scores.tolist()):
            if pi in matched_pred:
                tp_scores.append(score)
            else:
                fp_scores.append(score)
        scale = row["resize_scale"]
        for gi, area in enumerate(row["gt_areas"]):
            orig_bin = coco_size_bin(area)
            scaled_area = area * (scale**2)
            scaled_bin = coco_size_bin(scaled_area)
            size_gt[orig_bin] += 1
            scaled_gt[scaled_bin] += 1
            hit = gi in match["matched_gt"]
            if hit:
                size_tp[orig_bin] += 1
            else:
                size_fn[orig_bin] += 1
                scaled_fn[scaled_bin] += 1
                if orig_bin == "small" or scaled_bin == "small":
                    fn_examples.append(
                        {
                            "image_id": row["image_id"],
                            "gt_index": gi,
                            "area": area,
                            "scaled_area": scaled_area,
                            "orig_bin": orig_bin,
                            "scaled_bin": scaled_bin,
                            "scale": scale,
                            "wh": [row["width"], row["height"]],
                        }
                    )
        bucket = crowded if row["n_gt"] >= 8 else sparse
        bucket["n_images"] += 1
        bucket["tp"] += match["tp"]
        bucket["fp"] += match["fp"]
        bucket["fn"] += match["fn"]
        bucket["n_gt"] += row["n_gt"]
        per_image.append(
            {
                "image_id": row["image_id"],
                "n_gt": row["n_gt"],
                "tp": match["tp"],
                "fp": match["fp"],
                "fn": match["fn"],
                "fp_background": len(match["fp_background_orig"]),
                "fp_localization": len(match["fp_localization_orig"]),
            }
        )
    thresholds = []
    for thr in THRESHOLDS:
        counts = {"tp": 0, "fp": 0, "fn": 0}
        for row in images:
            gt = np.array(row["gt_boxes"], dtype=np.float32).reshape(-1, 4)
            pred_b = np.array(row["pred_boxes"], dtype=np.float32).reshape(-1, 4)
            pred_s = np.array(row["pred_scores"], dtype=np.float32)
            m = greedy_prf(torch.tensor(pred_b), torch.tensor(pred_s), torch.tensor(gt), thr, IOU)
            counts["tp"] += m["tp"]
            counts["fp"] += m["fp"]
            counts["fn"] += m["fn"]
        thresholds.append({"threshold": thr, **summarize_prf(counts)})
    # score-sorted PR (IoU 0.5 greedy, global)
    all_preds = []
    gt_counts = {}
    for row in images:
        gt_counts[row["image_id"]] = row["n_gt"]
        for box, score in zip(row["pred_boxes"], row["pred_scores"]):
            all_preds.append((score, row["image_id"], box))
    all_preds.sort(reverse=True)
    used = {i: set() for i in gt_counts}
    tp_run = fp_run = 0
    n_gt = sum(gt_counts.values())
    curve = []
    by_image_gt = {row["image_id"]: np.array(row["gt_boxes"], dtype=np.float32).reshape(-1, 4) for row in images}
    for score, image_id, box in all_preds:
        gt = by_image_gt[image_id]
        pb = np.array([box], dtype=np.float32)
        if len(gt) == 0:
            fp_run += 1
        else:
            ious = box_iou_matrix(pb, gt)[0]
            order = np.argsort(-ious)
            matched = False
            for gi in order:
                if ious[gi] < IOU:
                    break
                if gi in used[image_id]:
                    continue
                used[image_id].add(int(gi))
                tp_run += 1
                matched = True
                break
            if not matched:
                fp_run += 1
        prec = tp_run / (tp_run + fp_run) if (tp_run + fp_run) else 0.0
        rec = tp_run / n_gt if n_gt else 0.0
        curve.append({"score": score, "precision": prec, "recall": rec, "tp": tp_run, "fp": fp_run})
    def score_stats(xs):
        if not xs:
            return {"n": 0}
        arr = np.array(xs)
        return {
            "n": int(len(arr)),
            "mean": float(arr.mean()),
            "median": float(np.median(arr)),
            "p10": float(np.quantile(arr, 0.10)),
            "p90": float(np.quantile(arr, 0.90)),
        }

    def recall_by(gt, tp):
        out = {}
        for k in ("small", "medium", "large"):
            g = gt.get(k, 0)
            t = tp.get(k, 0)
            out[k] = {"n_gt": g, "tp": t, "fn": g - t, "recall": (t / g) if g else None}
        return out

    return {
        "coco": maps,
        "prf_0_5": {**summarize_prf(at05), "score_threshold": 0.5, "iou_threshold": IOU},
        "fp_background_0_5": fp_bg,
        "fp_localization_0_5": fp_loc,
        "size_original_coco_bins_0_5": recall_by(size_gt, size_tp),
        "fn_by_original_bin": dict(size_fn),
        "size_after_model_resize_bins_fn": {
            k: {"n_gt": scaled_gt[k], "fn": scaled_fn[k], "recall": ((scaled_gt[k] - scaled_fn[k]) / scaled_gt[k]) if scaled_gt[k] else None}
            for k in ("small", "medium", "large")
        },
        "crowded_ge_8_gt": {**crowded, **summarize_prf({k: crowded[k] for k in ("tp", "fp", "fn")})},
        "sparse_lt_8_gt": {**sparse, **summarize_prf({k: sparse[k] for k in ("tp", "fp", "fn")})},
        "tp_scores_0_5": score_stats(tp_scores),
        "fp_scores_0_5": score_stats(fp_scores),
        "thresholds": thresholds,
        "pr_curve_points": len(curve),
        "pr_curve_sample": curve[:: max(1, len(curve) // 40)] if curve else [],
        "pr_curve_full": curve,
        "small_or_scaled_small_fn_examples": fn_examples[:40],
        "n_small_or_scaled_small_fn": len(fn_examples),
        "per_image": per_image,
    }


def draw_panel(path: Path, gt, pred_a, pred_b, labels) -> "object":
    image = open_taco_rgb(path)
    canvas = ImageDraw.Draw(image)
    w = max(2, image.width // 400)
    for box in gt:
        canvas.rectangle(box, outline=(0, 180, 0), width=w)
    for box, score in pred_a:
        canvas.rectangle(box, outline=(220, 30, 30), width=w)
        canvas.text((box[0], max(0, box[1] - 14)), f"R {score:.2f}", fill=(220, 30, 30))
    for box, score in pred_b:
        canvas.rectangle(box, outline=(30, 90, 220), width=w)
        canvas.text((box[0], max(0, box[1] + 4)), f"M {score:.2f}", fill=(30, 90, 220))
    image.thumbnail((1100, 1100))
    return image


def preds_at(row, thr=0.5):
    return [(b, s) for b, s in zip(row["pred_boxes"], row["pred_scores"]) if s >= thr]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    val_json = MANIFESTS_V2 / "taco1_val.json"
    try:
        assert_no_test_loaded(val_json)
    except Exception as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    train_json = MANIFESTS_V2 / "taco1_train.json"
    resnet_ckpt = ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt"
    mobile_ckpt = ROOT / "data/cache/stage5/runs/lightweight_mobilenet_v3_large_fpn/best.pt"
    verify = {
        "train_json_sha256": sha256_file(train_json),
        "val_json_sha256": sha256_file(val_json),
        "resnet_best_sha256": sha256_file(resnet_ckpt),
        "mobilenet_best_sha256": sha256_file(mobile_ckpt),
        "expected_train": "5ad441a71c901fa0ee38593942c7825c85ff7d7c51d90bf18e78ac2f5133aa2c",
        "expected_val": "bac704809df2261450531c691f19229d214a338b4c94108dccc146108546ea69",
        "expected_resnet_best": "89b5bc450462b90d0b26fe975c184c8f22eeeceacf14c3ae9eaae4c4f91b4f83",
        "expected_mobilenet_best": "bf92438cf381c615b12963957fa2d25ba912d32a6a720de2a679ee62588f7339",
        "test_json_opened": False,
    }
    verify["train_match"] = verify["train_json_sha256"] == verify["expected_train"]
    verify["val_match"] = verify["val_json_sha256"] == verify["expected_val"]
    verify["resnet_match"] = verify["resnet_best_sha256"] == verify["expected_resnet_best"]
    verify["mobilenet_match"] = verify["mobilenet_best_sha256"] == verify["expected_mobilenet_best"]
    if not all([verify["train_match"], verify["val_match"], verify["resnet_match"], verify["mobilenet_match"]]):
        print("verification failed", json.dumps(verify, indent=2), file=sys.stderr)
        return 1
    ds = TacoLitterDetection(val_json, IMAGES_DIR, transforms=EvalTransform())
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    print(f"device={device} n_val={len(ds)}", flush=True)
    dumps = {}
    for name, ckpt in (("resnet50_fpn", resnet_ckpt), ("mobilenet_v3_large_fpn", mobile_ckpt)):
        print("collecting", name, flush=True)
        dumps[name] = collect_detections(name, ckpt, ds, device)
    analyses = {}
    for name, dump in dumps.items():
        print("analyzing", name, flush=True)
        analyses[name] = analyze_model(dump, val_json)
    # GT size distribution
    gt_areas = []
    scaled_areas = []
    scales = []
    n_gt_hist = []
    for row in dumps["resnet50_fpn"]["images"]:
        n_gt_hist.append(row["n_gt"])
        scales.append(row["resize_scale"])
        for area in row["gt_areas"]:
            gt_areas.append(area)
            scaled_areas.append(area * (row["resize_scale"] ** 2))
    size_dist = {
        "n_images": 225,
        "n_gt": len(gt_areas),
        "objects_per_image": {
            "min": int(min(n_gt_hist)),
            "median": float(np.median(n_gt_hist)),
            "max": int(max(n_gt_hist)),
            "ge8": int(sum(1 for n in n_gt_hist if n >= 8)),
        },
        "original_area": {
            "min": float(min(gt_areas)),
            "p50": float(np.median(gt_areas)),
            "p90": float(np.quantile(gt_areas, 0.9)),
            "max": float(max(gt_areas)),
            "n_small": int(sum(a < COCO_SMALL for a in gt_areas)),
            "n_medium": int(sum(COCO_SMALL <= a < COCO_MEDIUM for a in gt_areas)),
            "n_large": int(sum(a >= COCO_MEDIUM for a in gt_areas)),
        },
        "after_640_1024_resize_area": {
            "min": float(min(scaled_areas)),
            "p50": float(np.median(scaled_areas)),
            "p90": float(np.quantile(scaled_areas, 0.9)),
            "max": float(max(scaled_areas)),
            "n_small": int(sum(a < COCO_SMALL for a in scaled_areas)),
            "n_medium": int(sum(COCO_SMALL <= a < COCO_MEDIUM for a in scaled_areas)),
            "n_large": int(sum(a >= COCO_MEDIUM for a in scaled_areas)),
        },
        "resize_scale": {"min": float(min(scales)), "median": float(np.median(scales)), "max": float(max(scales))},
        "coco_small_threshold_px2": COCO_SMALL,
        "coco_medium_threshold_px2": COCO_MEDIUM,
        "note": "COCO bins use original annotation area. After GeneralizedRCNN-style min 640 / max 1024 resize, many originally medium/large boxes become COCO-small in network pixels. That is a measured geometric fact, not a claim about why AP_small is low.",
    }
    # overlays
    by_id = {name: {row["image_id"]: row for row in dump["images"]} for name, dump in dumps.items()}
    r_pi = {p["image_id"]: p for p in analyses["resnet50_fpn"]["per_image"]}
    m_pi = {p["image_id"]: p for p in analyses["mobilenet_v3_large_fpn"]["per_image"]}
    ids = sorted(by_id["resnet50_fpn"])
    picks = {
        "first": ids[0],
        "middle": ids[len(ids) // 2],
        "last": ids[-1],
        "fewest": min(ids, key=lambda i: by_id["resnet50_fpn"][i]["n_gt"]),
        "most": max(ids, key=lambda i: by_id["resnet50_fpn"][i]["n_gt"]),
        "resnet_more_tp": max(ids, key=lambda i: r_pi[i]["tp"] - m_pi[i]["tp"]),
        "mobile_more_tp": max(ids, key=lambda i: m_pi[i]["tp"] - r_pi[i]["tp"]),
        "both_miss": max(
            [i for i in ids if r_pi[i]["fn"] and m_pi[i]["fn"]],
            key=lambda i: r_pi[i]["fn"] + m_pi[i]["fn"],
        ),
        "resnet_fp_bg": max(ids, key=lambda i: r_pi[i]["fp_background"]),
    }
    overlay_dir = OUT / "overlays"
    overlay_dir.mkdir(parents=True, exist_ok=True)
    overlay_meta = {}
    for name, image_id in picks.items():
        rr = by_id["resnet50_fpn"][image_id]
        mm = by_id["mobilenet_v3_large_fpn"][image_id]
        panel = draw_panel(IMAGES_DIR / rr["file_name"], rr["gt_boxes"], preds_at(rr), preds_at(mm), None)
        dest = overlay_dir / f"{name}_{image_id}.jpg"
        panel.save(dest)
        overlay_meta[name] = {
            "image_id": image_id,
            "file_name": rr["file_name"],
            "n_gt": rr["n_gt"],
            "resnet": r_pi[image_id],
            "mobilenet": m_pi[image_id],
        }
    # plots
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.figure(figsize=(7, 5))
        for name, color in (("resnet50_fpn", "tab:red"), ("mobilenet_v3_large_fpn", "tab:blue")):
            thr = analyses[name]["thresholds"]
            plt.plot([t["recall"] for t in thr], [t["precision"] for t in thr], marker="o", color=color, label=name)
        plt.xlabel("recall (greedy IoU 0.5)")
        plt.ylabel("precision")
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(OUT / "pr_operating_points.png", dpi=120)
        plt.close()
        plt.figure(figsize=(7, 5))
        for name, color in (("resnet50_fpn", "tab:red"), ("mobilenet_v3_large_fpn", "tab:blue")):
            curve = analyses[name]["pr_curve_full"]
            plt.plot([p["recall"] for p in curve], [p["precision"] for p in curve], color=color, label=name, linewidth=1.5)
        plt.xlabel("recall")
        plt.ylabel("precision")
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(OUT / "pr_curve_score_sorted.png", dpi=120)
        plt.close()
        plt.figure(figsize=(7, 4))
        for name, color in (("resnet50_fpn", "tab:red"), ("mobilenet_v3_large_fpn", "tab:blue")):
            thr = analyses[name]["thresholds"]
            plt.plot([t["threshold"] for t in thr], [t["f1"] for t in thr], marker="o", color=color, label=name)
        plt.xlabel("score threshold")
        plt.ylabel("F1")
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(OUT / "f1_vs_threshold.png", dpi=120)
        plt.close()
        plt.figure(figsize=(7, 4))
        plt.hist(np.log10(np.array(gt_areas) + 1e-6), bins=30, alpha=0.5, label="original area")
        plt.hist(np.log10(np.array(scaled_areas) + 1e-6), bins=30, alpha=0.5, label="after 640/1024 scale")
        plt.axvline(np.log10(COCO_SMALL), color="k", linestyle="--", label="COCO small")
        plt.xlabel("log10 box area px^2")
        plt.legend()
        plt.tight_layout()
        plt.savefig(OUT / "gt_area_hist.png", dpi=120)
        plt.close()
    except Exception as exc:  # noqa: BLE001
        print("plot skipped", exc, flush=True)

    published = {
        "resnet50_fpn": {"map50_95": 0.4021, "ap50": 0.6033, "ap75": 0.4436, "ap_small": 0.0111, "ap_medium": 0.1477, "ap_large": 0.4971, "precision": 0.491, "recall": 0.637, "f1": 0.555, "tp": 389, "fp": 403, "fn": 222},
        "mobilenet_v3_large_fpn": {"map50_95": 0.3247, "ap50": 0.5014, "ap75": 0.3468, "ap_small": 0.0005, "ap_medium": 0.0274, "ap_large": 0.4375, "precision": 0.698, "recall": 0.468, "f1": 0.560, "tp": 286, "fp": 124, "fn": 325},
    }
    recomputed = {}
    for name in analyses:
        coco = analyses[name]["coco"]
        prf = analyses[name]["prf_0_5"]
        pub = published[name]
        recomputed[name] = {
            "map50_95": coco["map50_95"],
            "ap50": coco["ap50"],
            "ap75": coco["ap75"],
            "ap_small": coco["ap_small"],
            "ap_medium": coco["ap_medium"],
            "ap_large": coco["ap_large"],
            "prf": prf,
            "delta_map50_95_vs_published": coco["map50_95"] - pub["map50_95"],
            "delta_tp_vs_published": prf["tp"] - pub["tp"],
        }
    slim = {}
    for name, analysis in analyses.items():
        slim[name] = {k: v for k, v in analysis.items() if k not in {"pr_curve_full", "per_image"}}
        slim[name]["per_image_summary"] = {
            "n": len(analysis["per_image"]),
            "images_with_fn": sum(1 for p in analysis["per_image"] if p["fn"] > 0),
            "images_with_fp": sum(1 for p in analysis["per_image"] if p["fp"] > 0),
            "images_perfect_fn0_fp0": sum(1 for p in analysis["per_image"] if p["fn"] == 0 and p["fp"] == 0),
        }
    report = {
        "test_set_used": False,
        "iou_for_prf": IOU,
        "device_for_dump": str(device),
        "verify": verify,
        "input_min_size": MIN_SIZE,
        "input_max_size": MAX_SIZE,
        "published_stage53_54": published,
        "recomputed_on_val": recomputed,
        "gt_size_distribution": size_dist,
        "models": slim,
        "overlays": overlay_meta,
        "latency_from_stage54_same_val_photos": json.loads(
            (MANIFESTS_V2 / "stage54_inference_comparison.json").read_text()
        )["models"],
    }
    (OUT / "analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    # smaller manifest copy without huge nested dumps
    MANIFEST_OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"verify": verify, "recomputed": {k: {"map": v["map50_95"], "prf": v["prf"]} for k, v in recomputed.items()}, "overlays": overlay_meta}, indent=2)[:8000])
    print("wrote", OUT, MANIFEST_OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
