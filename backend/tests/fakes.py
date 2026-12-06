from __future__ import annotations

import time

from app.stage5.detector import DetectionBox, DetectionResult, decode_oriented_rgb
from app.stage5.errors import DetectorError, DetectorUnavailable
from app.stage5.protocol import COORDINATE_SPACE, EXPECTED_CHECKPOINT_SHA256, MODEL_NAME, MODEL_VERSION, score_band


class FakeDetector:
    def __init__(
        self,
        boxes: list[tuple[list[float], float]] | None = None,
        delay: float = 0.0,
        error: Exception | None = None,
    ) -> None:
        self.boxes = boxes or []
        self.delay = delay
        self.error = error

    def analyze(self, payload: bytes) -> DetectionResult:
        if self.delay:
            time.sleep(self.delay)
        if self.error:
            raise self.error
        image = decode_oriented_rgb(payload)
        detections = []
        for xyxy, score in self.boxes:
            detections.append(
                DetectionBox(
                    score=score,
                    band=score_band(score),
                    xyxy_normalized=xyxy,
                    xyxy_oriented_px=[v * image.size[i % 2] for i, v in enumerate(xyxy)],
                )
            )
        return DetectionResult(
            detections=detections,
            width=image.size[0],
            height=image.size[1],
            duration_ms=1,
            model_name=MODEL_NAME,
            model_version=MODEL_VERSION,
            checkpoint_sha256=EXPECTED_CHECKPOINT_SHA256,
            coordinate_space=COORDINATE_SPACE,
        )


class FailingLoadDetector(FakeDetector):
    def analyze(self, payload: bytes) -> DetectionResult:
        raise DetectorUnavailable("checkpoint_corrupt", "The detector checkpoint could not be loaded.")


class TimeoutDetector(FakeDetector):
    def analyze(self, payload: bytes) -> DetectionResult:
        time.sleep(self.delay or 2.0)
        return super().analyze(payload)
