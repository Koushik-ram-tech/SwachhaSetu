from __future__ import annotations

import json
from pathlib import Path

import torch
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval


def greedy_prf(pred_boxes, pred_scores, gt_boxes, score_thr: float, iou_thr: float) -> dict:
    keep = pred_scores >= score_thr
    boxes = pred_boxes[keep]
    n_gt = int(gt_boxes.shape[0])
    n_pred = int(boxes.shape[0])
    if n_gt == 0 and n_pred == 0:
        return {"tp": 0, "fp": 0, "fn": 0}
    if n_gt == 0:
        return {"tp": 0, "fp": n_pred, "fn": 0}
    if n_pred == 0:
        return {"tp": 0, "fp": 0, "fn": n_gt}
    ious = _box_iou(boxes, gt_boxes)
    matched_gt = set()
    matched_pred = set()
    pairs = []
    for pi in range(n_pred):
        for gi in range(n_gt):
            pairs.append((float(ious[pi, gi]), pi, gi))
    pairs.sort(reverse=True)
    tp = 0
    for iou, pi, gi in pairs:
        if iou < iou_thr:
            break
        if pi in matched_pred or gi in matched_gt:
            continue
        matched_pred.add(pi)
        matched_gt.add(gi)
        tp += 1
    fp = n_pred - tp
    fn = n_gt - tp
    return {"tp": tp, "fp": fp, "fn": fn}


def _box_iou(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    area_a = (a[:, 2] - a[:, 0]).clamp(min=0) * (a[:, 3] - a[:, 1]).clamp(min=0)
    area_b = (b[:, 2] - b[:, 0]).clamp(min=0) * (b[:, 3] - b[:, 1]).clamp(min=0)
    lt = torch.max(a[:, None, :2], b[:, :2])
    rb = torch.min(a[:, None, 2:], b[:, 2:])
    wh = (rb - lt).clamp(min=0)
    inter = wh[:, :, 0] * wh[:, :, 1]
    return inter / (area_a[:, None] + area_b - inter + 1e-6)


def summarize_prf(counts: dict) -> dict:
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        **counts,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "n_gt": tp + fn,
        "n_pred": tp + fp,
    }


def coco_map(gt_json: Path, detections: list[dict]) -> dict:
    coco_gt = COCO(str(gt_json))
    if not detections:
        return {
            "map50_95": 0.0,
            "ap50": 0.0,
            "ap75": 0.0,
            "ar": 0.0,
            "ap_small": 0.0,
            "ap_medium": 0.0,
            "ap_large": 0.0,
            "n_eval_images": len(coco_gt.getImgIds()),
            "n_eval_instances": len(coco_gt.getAnnIds()),
            "empty_detections": True,
        }
    coco_dt = coco_gt.loadRes(detections)
    evaluator = COCOeval(coco_gt, coco_dt, iouType="bbox")
    evaluator.evaluate()
    evaluator.accumulate()
    evaluator.summarize()
    stats = evaluator.stats
    return {
        "map50_95": float(stats[0]),
        "ap50": float(stats[1]),
        "ap75": float(stats[2]),
        "ap_small": float(stats[3]),
        "ap_medium": float(stats[4]),
        "ap_large": float(stats[5]),
        "ar": float(stats[8]),
        "n_eval_images": len(coco_gt.getImgIds()),
        "n_eval_instances": len(coco_gt.getAnnIds()),
        "empty_detections": False,
    }


def xyxy_to_coco_det(image_id: int, boxes: torch.Tensor, scores: torch.Tensor, labels: torch.Tensor) -> list[dict]:
    rows = []
    for box, score, label in zip(boxes.tolist(), scores.tolist(), labels.tolist()):
        x1, y1, x2, y2 = box
        rows.append(
            {
                "image_id": int(image_id),
                "category_id": 1,
                "bbox": [x1, y1, max(0.0, x2 - x1), max(0.0, y2 - y1)],
                "score": float(score),
            }
        )
    return rows
