from __future__ import annotations

import json
from pathlib import Path

import torch
from torch.utils.data import Dataset

from . import LITTER_LABEL
from .images import open_taco_rgb


def collate_detection(batch: list[tuple[torch.Tensor, dict]]) -> tuple[list[torch.Tensor], list[dict]]:
    images = [item[0] for item in batch]
    targets = [item[1] for item in batch]
    return images, targets


class TacoLitterDetection(Dataset):
    """Torchvision Faster R-CNN targets. labels are 1=litter. Background is class 0 and is not a labelled box."""

    def __init__(self, coco_path: Path, image_root: Path, transforms=None):
        self.image_root = Path(image_root)
        self.transforms = transforms
        with open(coco_path, encoding="utf-8") as handle:
            coco = json.load(handle)
        self.images = {int(im["id"]): im for im in coco["images"]}
        self.ids = sorted(self.images)
        anns_by_image: dict[int, list] = {i: [] for i in self.ids}
        for ann in coco["annotations"]:
            anns_by_image[int(ann["image_id"])].append(ann)
        self.anns_by_image = anns_by_image

    def __len__(self) -> int:
        return len(self.ids)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, dict]:
        image_id = self.ids[index]
        info = self.images[image_id]
        path = self.image_root / info["file_name"]
        image = open_taco_rgb(path)
        boxes = []
        labels = []
        areas = []
        crowds = []
        for ann in self.anns_by_image[image_id]:
            x, y, w, h = ann["bbox"]
            boxes.append([x, y, x + w, y + h])
            labels.append(int(ann.get("category_id", LITTER_LABEL)))
            areas.append(float(ann.get("area", w * h)))
            crowds.append(int(ann.get("iscrowd", 0)))
        if boxes:
            box_tensor = torch.tensor(boxes, dtype=torch.float32)
            label_tensor = torch.tensor(labels, dtype=torch.int64)
            area_tensor = torch.tensor(areas, dtype=torch.float32)
            crowd_tensor = torch.tensor(crowds, dtype=torch.int64)
        else:
            box_tensor = torch.zeros((0, 4), dtype=torch.float32)
            label_tensor = torch.zeros((0,), dtype=torch.int64)
            area_tensor = torch.zeros((0,), dtype=torch.float32)
            crowd_tensor = torch.zeros((0,), dtype=torch.int64)
        target = {
            "boxes": box_tensor,
            "labels": label_tensor,
            "image_id": torch.tensor([image_id], dtype=torch.int64),
            "area": area_tensor,
            "iscrowd": crowd_tensor,
            "file_name": info["file_name"],
        }
        if self.transforms is not None:
            image, target = self.transforms(image, target)
        else:
            image = torch.from_numpy(
                (__import__("numpy").array(image).transpose(2, 0, 1))
            ).to(dtype=torch.float32).div_(255.0)
        return image, target
