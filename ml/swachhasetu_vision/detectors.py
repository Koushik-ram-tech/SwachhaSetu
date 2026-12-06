"""Faster R-CNN builders used by Stage 5.3 and 5.4. Does not load TACO test images."""

from __future__ import annotations

from pathlib import Path

from torchvision.models.detection import (
    FasterRCNN_MobileNet_V3_Large_FPN_Weights,
    FasterRCNN_ResNet50_FPN_Weights,
    fasterrcnn_mobilenet_v3_large_fpn,
    fasterrcnn_resnet50_fpn,
)
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

RESNET50 = "torchvision.models.detection.fasterrcnn_resnet50_fpn"
MOBILENET_LARGE_FPN = "torchvision.models.detection.fasterrcnn_mobilenet_v3_large_fpn"


def build_detector(architecture: str, num_classes: int, min_size: int, max_size: int):
    if architecture == RESNET50:
        weights = FasterRCNN_ResNet50_FPN_Weights.COCO_V1
        model = fasterrcnn_resnet50_fpn(weights=weights)
        weight_meta = {
            "enum": "FasterRCNN_ResNet50_FPN_Weights.COCO_V1",
            "url": weights.url,
            "box_map_coco_val2017": 37.0,
            "library_license": "torchvision BSD-3-Clause; pretrained weight terms per torchvision notice",
            "trainable_backbone_layers_default": 3,
            "not_used": "fasterrcnn_mobilenet_v3_large_320_fpn",
        }
        hub_globs = ["*fasterrcnn_resnet50_fpn*.pth"]
    elif architecture == MOBILENET_LARGE_FPN:
        weights = FasterRCNN_MobileNet_V3_Large_FPN_Weights.COCO_V1
        model = fasterrcnn_mobilenet_v3_large_fpn(weights=weights)
        weight_meta = {
            "enum": "FasterRCNN_MobileNet_V3_Large_FPN_Weights.COCO_V1",
            "url": weights.url,
            "box_map_coco_val2017": 32.8,
            "library_license": "torchvision BSD-3-Clause; pretrained weight terms per torchvision notice",
            "trainable_backbone_layers_default": 3,
            "not_used": "fasterrcnn_mobilenet_v3_large_320_fpn",
        }
        hub_globs = ["*fasterrcnn_mobilenet_v3_large_fpn*.pth"]
    else:
        raise ValueError(f"unsupported architecture {architecture}")

    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, num_classes)
    model.transform.min_size = (min_size,)
    model.transform.max_size = max_size
    weight_meta["hub_globs"] = hub_globs
    return model, weight_meta


def parameter_report(model) -> dict:
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    frozen_names = [n for n, p in model.named_parameters() if not p.requires_grad]
    trainable_names = [n for n, p in model.named_parameters() if p.requires_grad]
    prefixes = {}
    for name, param in model.named_parameters():
        top = name.split(".")[0]
        bucket = prefixes.setdefault(top, {"total": 0, "trainable": 0, "frozen": 0})
        n = param.numel()
        bucket["total"] += n
        if param.requires_grad:
            bucket["trainable"] += n
        else:
            bucket["frozen"] += n
    backbone_trainable_children = []
    backbone_frozen_children = []
    body = getattr(getattr(model, "backbone", None), "body", None)
    if body is not None:
        for child_name, child in body.named_children():
            params = list(child.parameters())
            if not params:
                continue
            if any(p.requires_grad for p in params):
                backbone_trainable_children.append(child_name)
            else:
                backbone_frozen_children.append(child_name)
    return {
        "total_parameters": int(total),
        "trainable_parameters": int(trainable),
        "frozen_parameters": int(total - trainable),
        "frozen_parameter_count_tensors": len(frozen_names),
        "trainable_parameter_count_tensors": len(trainable_names),
        "module_prefixes": prefixes,
        "backbone_body_frozen_children": backbone_frozen_children,
        "backbone_body_trainable_children": backbone_trainable_children,
        "first_frozen": frozen_names[:8],
        "first_trainable": trainable_names[:8],
    }


def hub_weight_path(globs: list[str]) -> Path | None:
    hub = Path.home() / ".cache" / "torch" / "hub" / "checkpoints"
    if not hub.is_dir():
        return None
    for pattern in globs:
        found = sorted(hub.glob(pattern))
        if found:
            return found[0]
    return None
