from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from fastapi import HTTPException

from app.settings import Settings, get_settings
from app.stage4.storage import StorageUnavailable, download_photograph
from app.stage5.detector import get_detector
from app.stage5.errors import DetectorError, DetectorUnavailable
from app.stage5.jobs import (
    claim_job,
    finish_completed,
    finish_failed,
    finish_unavailable,
    load_current_image,
    recover_interrupted_jobs,
)

_STOP = threading.Event()
_THREAD: threading.Thread | None = None


def process_one_job(settings: Settings | None = None, detector=None) -> bool:
    settings = settings or get_settings()
    job = claim_job(settings.detection_worker_id)
    if not job:
        return False
    image = load_current_image(str(job["complaint_image_id"]))
    if image is None:
        finish_failed(job, "image_unreadable", "The complaint photograph is not stored.")
        return True
    if image["sha256"] != job["image_sha256"]:
        finish_failed(job, "stale_image", "The photograph changed before analysis started.")
        return True
    try:
        body = download_photograph(settings, image["storage_path"])
    except StorageUnavailable:
        finish_unavailable(job, "storage_unavailable", "Photograph storage is not configured.")
        return True
    except HTTPException:
        finish_failed(job, "image_unreadable", "The photograph could not be read.")
        return True
    except Exception:
        finish_failed(job, "image_unreadable", "The photograph could not be read.")
        return True
    try:
        active = detector or get_detector(settings.detection_enabled, settings.detection_checkpoint, settings.detection_device)
    except DetectorUnavailable as exc:
        finish_unavailable(job, exc.error_class, exc.message)
        return True
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(active.analyze, body)
            result = future.result(timeout=settings.detection_timeout_seconds)
        finish_completed(job, result, image["sha256"])
    except FutureTimeout:
        finish_failed(job, "inference_timeout", "Detector inference exceeded the time limit.")
    except DetectorUnavailable as exc:
        finish_unavailable(job, exc.error_class, exc.message)
    except DetectorError as exc:
        finish_failed(job, exc.error_class, exc.message)
    except Exception:
        finish_failed(job, "inference_failed", "Detector inference failed.")
    return True


def _loop() -> None:
    settings = get_settings()
    recover_interrupted_jobs(settings.detection_timeout_seconds)
    while not _STOP.is_set():
        try:
            worked = process_one_job(settings)
        except Exception:
            worked = False
        if not worked:
            _STOP.wait(settings.detection_poll_seconds)


def start_worker() -> None:
    global _THREAD
    settings = get_settings()
    if not settings.detection_enabled:
        return
    if _THREAD and _THREAD.is_alive():
        return
    _STOP.clear()
    _THREAD = threading.Thread(target=_loop, name="swachhasetu-detection", daemon=True)
    _THREAD.start()


def stop_worker() -> None:
    _STOP.set()


def drain(max_jobs: int = 8, detector=None) -> int:
    n = 0
    for _ in range(max_jobs):
        if not process_one_job(detector=detector):
            break
        n += 1
    return n
