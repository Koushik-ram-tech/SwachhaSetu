from __future__ import annotations

from typing import Any


def polygon_bbox(segmentation: Any) -> list[float] | None:
    if not segmentation:
        return None
    xs: list[float] = []
    ys: list[float] = []
    if isinstance(segmentation, list) and segmentation and isinstance(segmentation[0], list):
        rings = segmentation
    elif isinstance(segmentation, list) and segmentation and isinstance(segmentation[0], (int, float)):
        rings = [segmentation]
    else:
        return None
    for ring in rings:
        if len(ring) < 6:
            continue
        xs.extend(float(ring[i]) for i in range(0, len(ring), 2))
        ys.extend(float(ring[i]) for i in range(1, len(ring), 2))
    if not xs:
        return None
    x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
    return [x1, y1, x2 - x1, y2 - y1]


def coco_xywh_to_xyxy(bbox: list[float]) -> list[float]:
    x, y, w, h = bbox
    return [x, y, x + w, y + h]


def clip_xywh(bbox: list[float], width: int, height: int) -> list[float] | None:
    x, y, w, h = (float(v) for v in bbox)
    x2, y2 = x + w, y + h
    x = max(0.0, min(x, float(width)))
    y = max(0.0, min(y, float(height)))
    x2 = max(0.0, min(x2, float(width)))
    y2 = max(0.0, min(y2, float(height)))
    w, h = x2 - x, y2 - y
    if w <= 1.0 or h <= 1.0:
        return None
    return [x, y, w, h]


def boxes_disagree(a: list[float], b: list[float], iou_min: float = 0.9) -> bool:
    ax1, ay1, ax2, ay2 = coco_xywh_to_xyxy(a)
    bx1, by1, bx2, by2 = coco_xywh_to_xyxy(b)
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    if union <= 0:
        return True
    return (inter / union) < iou_min
