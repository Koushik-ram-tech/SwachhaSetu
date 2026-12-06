"""Process-level ResNet-50 FPN loader. Torch is optional. Never downloads weights."""

from __future__ import annotations

import hashlib
import io
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from PIL import Image, ImageFile, ImageOps, UnidentifiedImageError

from app.stage4.images import MAX_BYTES, MAX_EDGE, MIN_EDGE
from app.stage5.errors import DetectorError, DetectorUnavailable
from app.stage5.protocol import (
    ADVISORY_SCORE,
    COORDINATE_SPACE,
    EXPECTED_CHECKPOINT_SHA256,
    LITTER_LABEL,
    MAX_SIZE,
    MIN_SIZE,
    MODEL_NAME,
    MODEL_VERSION,
    NUM_CLASSES,
    UNCERTAIN_SCORE,
    score_band,
)

ImageFile.LOAD_TRUNCATED_IMAGES = False
Image.MAX_IMAGE_PIXELS = MAX_EDGE * MAX_EDGE

_LOCK = threading.BoundedSemaphore(1)
_STATE_LOCK = threading.Lock()
_LOADED: "ResNetDetector | None" = None
_OVERRIDE: "Detector | None" = None


@dataclass
class DetectionBox:
    score: float
    band: str
    xyxy_normalized: list[float]
    xyxy_oriented_px: list[float]


@dataclass
class DetectionResult:
    detections: list[DetectionBox]
    width: int
    height: int
    duration_ms: int
    model_name: str
    model_version: str
    checkpoint_sha256: str
    coordinate_space: str = COORDINATE_SPACE

    @property
    def advisory(self) -> list[DetectionBox]:
        return [item for item in self.detections if item.band == "advisory"]

    @property
    def uncertain(self) -> list[DetectionBox]:
        return [item for item in self.detections if item.band == "uncertain"]

    @property
    def suppressed_count(self) -> int:
        return sum(1 for item in self.detections if item.band == "suppressed")


class Detector(Protocol):
    def analyze(self, payload: bytes) -> DetectionResult:
        ...


def set_detector_override(detector: Detector | None) -> None:
    global _OVERRIDE
    _OVERRIDE = detector


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_oriented_rgb(payload: bytes) -> Image.Image:
    if len(payload) > MAX_BYTES:
        raise DetectorError("image_unreadable", "The photograph is larger than the configured limit.")
    if len(payload) < 32:
        raise DetectorError("image_unreadable", "The photograph is empty or too small.")
    try:
        image = Image.open(io.BytesIO(payload))
        image.load()
    except Image.DecompressionBombError as exc:
        raise DetectorError("image_unreadable", "The photograph exceeds the pixel limit.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise DetectorError("image_unreadable", "The photograph could not be decoded.") from exc
    oriented = ImageOps.exif_transpose(image) or image
    width, height = oriented.size
    if width < MIN_EDGE or height < MIN_EDGE or width > MAX_EDGE or height > MAX_EDGE:
        raise DetectorError("image_unreadable", "The photograph dimensions are outside the allowed range.")
    return oriented.convert("RGB")


def _to_tensor(image: Image.Image, torch: Any) -> Any:
    import numpy as np

    array = np.asarray(image)
    if array.ndim != 3:
        raise DetectorError("image_unreadable", "Expected an RGB photograph.")
    return torch.from_numpy(array.transpose(2, 0, 1).copy()).to(dtype=torch.float32).div_(255.0)


def _normalize_box(x1: float, y1: float, x2: float, y2: float, width: int, height: int) -> list[float]:
    def clip(value: float) -> float:
        return max(0.0, min(1.0, value))

    return [
        clip(x1 / width),
        clip(y1 / height),
        clip(x2 / width),
        clip(y2 / height),
    ]


def _build_uninitialized_model(torch: Any) -> Any:
    from torchvision.models.detection import fasterrcnn_resnet50_fpn
    from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

    model = fasterrcnn_resnet50_fpn(weights=None, weights_backbone=None)
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, NUM_CLASSES)
    model.transform.min_size = (MIN_SIZE,)
    model.transform.max_size = MAX_SIZE
    return model


class ResNetDetector:
    def __init__(self, checkpoint: Path, expected_sha256: str = EXPECTED_CHECKPOINT_SHA256, device: str = "cpu") -> None:
        self.checkpoint = checkpoint
        self.expected_sha256 = expected_sha256
        self.device_name = device
        self._model = None
        self._torch = None
        self._device = None
        self.checkpoint_sha256 = ""

    def ensure_loaded(self) -> None:
        if self._model is not None:
            return
        if not self.checkpoint.is_file():
            raise DetectorUnavailable("checkpoint_missing", "The configured detector checkpoint is not present.")
        digest = sha256_file(self.checkpoint)
        try:
            import torch
        except ImportError as exc:
            if digest != self.expected_sha256:
                raise DetectorUnavailable(
                    "checkpoint_hash_mismatch",
                    "The detector checkpoint hash does not match the locked Stage 5.6 identity.",
                ) from exc
            raise DetectorUnavailable("torch_unavailable", "PyTorch is not installed in this process.") from exc
        try:
            payload = torch.load(self.checkpoint, map_location="cpu", weights_only=True)
        except Exception:
            try:
                # Training checkpoint includes optimizer history. Load only from a trusted local path.
                payload = torch.load(self.checkpoint, map_location="cpu", weights_only=False)
            except Exception as exc:
                if digest != self.expected_sha256:
                    raise DetectorUnavailable(
                        "checkpoint_hash_mismatch",
                        "The detector checkpoint hash does not match the locked Stage 5.6 identity.",
                    ) from exc
                raise DetectorUnavailable("checkpoint_corrupt", "The detector checkpoint is not a recognized training artifact.") from exc
        if not isinstance(payload, dict) or "model" not in payload:
            raise DetectorUnavailable("checkpoint_corrupt", "The detector checkpoint is not a recognized training artifact.")
        kind = str(payload.get("kind") or "training")
        if kind == "inference_only":
            source = str(payload.get("source_checkpoint_sha256") or "")
            if source != self.expected_sha256:
                raise DetectorUnavailable(
                    "checkpoint_hash_mismatch",
                    "The inference artifact does not name the locked Stage 5.6 checkpoint.",
                )
            self.checkpoint_sha256 = source
        else:
            if digest != self.expected_sha256:
                raise DetectorUnavailable("checkpoint_hash_mismatch", "The detector checkpoint hash does not match the locked Stage 5.6 identity.")
            self.checkpoint_sha256 = digest
        cfg = payload.get("config") or {}
        if int(cfg.get("min_size", MIN_SIZE)) != MIN_SIZE or int(cfg.get("max_size", MAX_SIZE)) != MAX_SIZE:
            raise DetectorUnavailable("checkpoint_corrupt", "The detector checkpoint preprocessing does not match the locked protocol.")
        if str(cfg.get("architecture", MODEL_NAME)) != MODEL_NAME:
            raise DetectorUnavailable("checkpoint_corrupt", "The detector checkpoint architecture is not the selected ResNet-50 FPN.")
        device_name = self.device_name
        if device_name == "mps":
            if not torch.backends.mps.is_available():
                raise DetectorUnavailable("torch_unavailable", "Apple MPS was requested but is not available.")
            device = torch.device("mps")
        else:
            device = torch.device("cpu")
        model = _build_uninitialized_model(torch)
        try:
            model.load_state_dict(payload["model"])
        except Exception as exc:
            raise DetectorUnavailable("checkpoint_corrupt", "The detector checkpoint weights could not be loaded.") from exc
        model.to(device)
        model.eval()
        self._torch = torch
        self._device = device
        self._model = model

    def analyze(self, payload: bytes) -> DetectionResult:
        self.ensure_loaded()
        assert self._model is not None and self._torch is not None and self._device is not None
        image = decode_oriented_rgb(payload)
        tensor = _to_tensor(image, self._torch)
        acquired = _LOCK.acquire(timeout=1)
        if not acquired:
            raise DetectorError("inference_timeout", "Another detection is already running.")
        started = time.perf_counter()
        try:
            with self._torch.inference_mode():
                output = self._model([tensor.to(self._device)])[0]
            duration_ms = int((time.perf_counter() - started) * 1000)
        except Exception as exc:
            raise DetectorError("inference_failed", "Detector inference failed.") from exc
        finally:
            _LOCK.release()
        boxes = output["boxes"].detach().to("cpu").tolist()
        scores = output["scores"].detach().to("cpu").tolist()
        labels = output["labels"].detach().to("cpu").tolist()
        detections: list[DetectionBox] = []
        width, height = image.size
        for box, score, label in zip(boxes, scores, labels):
            if int(label) != LITTER_LABEL:
                continue
            x1, y1, x2, y2 = (float(box[0]), float(box[1]), float(box[2]), float(box[3]))
            detections.append(
                DetectionBox(
                    score=float(score),
                    band=score_band(float(score)),
                    xyxy_normalized=_normalize_box(x1, y1, x2, y2, width, height),
                    xyxy_oriented_px=[x1, y1, x2, y2],
                )
            )
        return DetectionResult(
            detections=detections,
            width=width,
            height=height,
            duration_ms=duration_ms,
            model_name=MODEL_NAME,
            model_version=MODEL_VERSION,
            checkpoint_sha256=self.checkpoint_sha256,
        )


def resolve_checkpoint(configured: str) -> Path:
    if configured:
        path = Path(configured)
        if path.is_file():
            return path
    root = Path(__file__).resolve().parents[3]
    return root / "data/cache/stage5/runs/baseline_resnet50/best.pt"


def get_detector(enabled: bool, checkpoint: str, device: str) -> Detector:
    if _OVERRIDE is not None:
        return _OVERRIDE
    if not enabled:
        raise DetectorUnavailable("detection_disabled", "Advisory detection is turned off.")
    global _LOADED
    with _STATE_LOCK:
        if _LOADED is None:
            _LOADED = ResNetDetector(resolve_checkpoint(checkpoint), EXPECTED_CHECKPOINT_SHA256, device)
        return _LOADED


def reset_loaded_detector() -> None:
    global _LOADED
    with _STATE_LOCK:
        _LOADED = None
