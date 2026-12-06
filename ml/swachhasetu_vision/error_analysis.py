"""Shared greedy matching and size bins for Stage 5.5 and 5.6."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from .dataset import collate_detection
from .detectors import build_detector
from .metrics import coco_map, greedy_prf, summarize_prf, xyxy_to_coco_det

COCO_SMALL = 32.0 * 32.0
COCO_MEDIUM = 96.0 * 96.0
IOU_PRF = 0.5
FP_BG_IOU = 0.10
CROWDED_MIN_GT = 8
PRIMARY_SCORE = 0.50
SECONDARY_SCORES = (0.25, 0.75)
UNCERTAIN_LOW = 0.25


def resize_scale(width: int, height: int, min_size: int = 640, max_size: int = 1024) -> float:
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
    if n_gt and n_pred:
        ious = box_iou_matrix(boxes, gt_boxes)
        pairs = [(float(ious[pi, gi]), pi, gi) for pi in range(n_pred) for gi in range(n_gt)]
        pairs.sort(reverse=True)
        for iou, pi, gi in pairs:
            if iou < iou_thr:
                break
            if pi in matched_pred or gi in matched_gt:
                continue
            matched_pred.add(pi)
            matched_gt.add(gi)
    if n_pred and n_gt:
        ious = box_iou_matrix(boxes, gt_boxes)
        max_iou = ious.max(axis=1)
    elif n_pred:
        max_iou = np.zeros(n_pred)
    else:
        max_iou = np.array([])
    fp_local = []
    fp_bg = []
    for pi in range(n_pred):
        if pi in matched_pred:
            continue
        if n_gt and max_iou[pi] >= FP_BG_IOU:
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


def band_for_score(score: float) -> str:
    if score >= PRIMARY_SCORE:
        return "advisory"
    if score >= UNCERTAIN_LOW:
        return "uncertain"
    return "suppressed"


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
            gt_areas = [
                float(max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])) for box in gt
            ]
            images_out.append(
                {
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
            )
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


def _recall_by(gt, tp):
    out = {}
    for key in ("small", "medium", "large"):
        g = gt.get(key, 0)
        t = tp.get(key, 0)
        out[key] = {"n_gt": g, "tp": t, "fn": g - t, "recall": (t / g) if g else None}
    return out


def analyze_model(dump: dict, gt_json: Path, prf_thresholds: tuple[float, ...] = (0.25, 0.50, 0.75)) -> dict:
    maps = coco_map(gt_json, dump["coco_dets"])
    images = dump["images"]
    at_primary = {"tp": 0, "fp": 0, "fn": 0}
    size_fn = defaultdict(int)
    size_gt = defaultdict(int)
    size_tp = defaultdict(int)
    scaled_fn = defaultdict(int)
    scaled_gt = defaultdict(int)
    crowded = {"n_images": 0, "tp": 0, "fp": 0, "fn": 0, "n_gt": 0}
    sparse = {"n_images": 0, "tp": 0, "fp": 0, "fn": 0, "n_gt": 0}
    fp_bg = 0
    fp_loc = 0
    n_images_no_pred_raw = 0
    n_images_no_advisory = 0
    band_counts = {"advisory": 0, "uncertain": 0, "suppressed": 0}
    per_image = []
    for row in images:
        gt = np.array(row["gt_boxes"], dtype=np.float32).reshape(-1, 4)
        pred_b = np.array(row["pred_boxes"], dtype=np.float32).reshape(-1, 4)
        pred_s = np.array(row["pred_scores"], dtype=np.float32)
        if len(pred_s) == 0:
            n_images_no_pred_raw += 1
        if not any(s >= PRIMARY_SCORE for s in pred_s.tolist()):
            n_images_no_advisory += 1
        for score in pred_s.tolist():
            band_counts[band_for_score(float(score))] += 1
        match = greedy_match(pred_b, pred_s, gt, PRIMARY_SCORE, IOU_PRF)
        at_primary["tp"] += match["tp"]
        at_primary["fp"] += match["fp"]
        at_primary["fn"] += match["fn"]
        fp_bg += len(match["fp_background_orig"])
        fp_loc += len(match["fp_localization_orig"])
        scale = row["resize_scale"]
        for gi, area in enumerate(row["gt_areas"]):
            orig_bin = coco_size_bin(area)
            scaled_bin = coco_size_bin(area * (scale**2))
            size_gt[orig_bin] += 1
            scaled_gt[scaled_bin] += 1
            if gi in match["matched_gt"]:
                size_tp[orig_bin] += 1
            else:
                size_fn[orig_bin] += 1
                scaled_fn[scaled_bin] += 1
        bucket = crowded if row["n_gt"] >= CROWDED_MIN_GT else sparse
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
                "n_raw_pred": int(len(pred_s)),
                "n_advisory": int(sum(s >= PRIMARY_SCORE for s in pred_s.tolist())),
            }
        )
    thresholds = []
    for thr in prf_thresholds:
        counts = {"tp": 0, "fp": 0, "fn": 0}
        for row in images:
            gt = np.array(row["gt_boxes"], dtype=np.float32).reshape(-1, 4)
            pred_b = np.array(row["pred_boxes"], dtype=np.float32).reshape(-1, 4)
            pred_s = np.array(row["pred_scores"], dtype=np.float32)
            part = greedy_prf(torch.tensor(pred_b), torch.tensor(pred_s), torch.tensor(gt), thr, IOU_PRF)
            counts["tp"] += part["tp"]
            counts["fp"] += part["fp"]
            counts["fn"] += part["fn"]
        thresholds.append({"threshold": thr, **summarize_prf(counts)})
    return {
        "coco": maps,
        "prf_primary_0_5": {**summarize_prf(at_primary), "score_threshold": PRIMARY_SCORE, "iou_threshold": IOU_PRF},
        "prf_predeclared_thresholds": thresholds,
        "fp_background_0_5": fp_bg,
        "fp_localization_0_5": fp_loc,
        "size_original_bbox_area_bins_0_5": _recall_by(size_gt, size_tp),
        "fn_by_original_bin": dict(size_fn),
        "size_after_model_resize_bins": {
            k: {
                "n_gt": scaled_gt[k],
                "fn": scaled_fn[k],
                "recall": ((scaled_gt[k] - scaled_fn[k]) / scaled_gt[k]) if scaled_gt[k] else None,
            }
            for k in ("small", "medium", "large")
        },
        "crowded_ge_8_gt": {**crowded, **summarize_prf({k: crowded[k] for k in ("tp", "fp", "fn")})},
        "sparse_lt_8_gt": {**sparse, **summarize_prf({k: sparse[k] for k in ("tp", "fp", "fn")})},
        "score_bands": band_counts,
        "n_images_no_raw_detections": n_images_no_pred_raw,
        "n_images_no_advisory_detections": n_images_no_advisory,
        "per_image": per_image,
        "area_definition": (
            "size bins use axis-aligned bounding-box width*height after EXIF transpose, "
            "not COCO segmentation area fields"
        ),
    }
