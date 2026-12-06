from __future__ import annotations

import random

import numpy as np
import torch
from PIL import Image


def to_tensor(image: Image.Image) -> torch.Tensor:
    array = np.asarray(image)
    if array.ndim != 3:
        raise ValueError("expected RGB image")
    return torch.from_numpy(np.ascontiguousarray(array.transpose(2, 0, 1))).to(dtype=torch.float32).div_(255.0)


class TrainTransform:
    def __init__(self, flip_p: float = 0.5):
        self.flip_p = flip_p

    def __call__(self, image: Image.Image, target: dict) -> tuple[torch.Tensor, dict]:
        width, height = image.size
        if random.random() < self.flip_p:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            boxes = target["boxes"].clone()
            if boxes.numel():
                x1 = boxes[:, 0].clone()
                x2 = boxes[:, 2].clone()
                boxes[:, 0] = width - x2
                boxes[:, 2] = width - x1
                target["boxes"] = boxes
        return to_tensor(image), target


class EvalTransform:
    def __call__(self, image: Image.Image, target: dict) -> tuple[torch.Tensor, dict]:
        return to_tensor(image), target
