#!/usr/bin/env python3
"""Download licence-eligible official TACO photographs only."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image, ImageOps, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.paths import IMAGES_DIR, MANIFESTS, MANIFESTS_V2, MIN_FREE_GIB  # noqa: E402

TIMEOUT = (20, 120)
RETRIES = 3
USER_AGENT = "SwachhaSetu-academic-research/0.1 (Stage 5.2 TACO acquisition)"


def free_gib(path: Path) -> float:
    path.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(path)
    return usage.free / (1024**3)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_image(path: Path) -> tuple[bool, str, int | None, int | None]:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            image.load()
            oriented = ImageOps.exif_transpose(image)
            return True, "ok", oriented.width, oriented.height
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        return False, str(exc), None, None


def download_one(url: str, dest: Path) -> tuple[bool, str, int]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    last_error = "unknown"
    for attempt in range(1, RETRIES + 1):
        try:
            with requests.get(
                url,
                timeout=TIMEOUT,
                stream=True,
                headers={"User-Agent": USER_AGENT},
            ) as response:
                if response.status_code != 200:
                    last_error = f"HTTP {response.status_code}"
                    time.sleep(min(2 ** attempt, 8))
                    continue
                with part.open("wb") as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 64):
                        if chunk:
                            handle.write(chunk)
                os.replace(part, dest)
                return True, "downloaded", dest.stat().st_size
        except requests.RequestException as exc:
            last_error = str(exc)
            time.sleep(min(2 ** attempt, 8))
        finally:
            if part.exists():
                part.unlink(missing_ok=True)
    return False, last_error, 0


def main() -> int:
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    csv_path = MANIFESTS_V2 / "taco_image_license_eligibility.csv"
    if not csv_path.is_file():
        print("run license_audit.py first", file=sys.stderr)
        return 1
    allowed = {"eligible", "research_use_local_academic"}
    eligible = []
    with csv_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["eligibility"] in allowed:
                eligible.append(row)

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    start_free = free_gib(IMAGES_DIR)
    records = []
    skipped_existing = 0
    downloaded = 0
    failed = 0
    stopped = False
    stop_reason = ""

    print(f"eligible={len(eligible)} free_gib={start_free:.2f} min_free={MIN_FREE_GIB}")
    if start_free < MIN_FREE_GIB:
        print("refusing to download: already below free-disk floor", file=sys.stderr)
        return 1

    for index, row in enumerate(eligible, start=1):
        free_now = free_gib(IMAGES_DIR)
        if free_now < MIN_FREE_GIB:
            stopped = True
            stop_reason = f"free disk {free_now:.2f} GiB below floor {MIN_FREE_GIB}"
            print(stop_reason, file=sys.stderr)
            break
        dest = IMAGES_DIR / row["file_name"]
        status = {
            "image_id": int(row["image_id"]),
            "file_name": row["file_name"],
            "source_url": row["source_url"],
            "sha256": "",
            "bytes": 0,
            "decoded_width": None,
            "decoded_height": None,
            "status": "",
            "detail": "",
        }
        if dest.is_file() and dest.stat().st_size > 0:
            ok, detail, width, height = verify_image(dest)
            status["bytes"] = dest.stat().st_size
            status["sha256"] = sha256_file(dest)
            status["decoded_width"] = width
            status["decoded_height"] = height
            if ok:
                skipped_existing += 1
                status["status"] = "existing_ok"
                status["detail"] = "already present"
            else:
                failed += 1
                dest.unlink(missing_ok=True)
                status["status"] = "existing_corrupt_removed"
                status["detail"] = detail
            records.append(status)
            if status["status"] == "existing_ok":
                continue
        ok, detail, nbytes = download_one(row["source_url"], dest)
        if not ok:
            failed += 1
            status["status"] = "failed"
            status["detail"] = detail
            records.append(status)
            print(f"FAIL {row['file_name']}: {detail}")
            continue
        ok_img, detail_img, width, height = verify_image(dest)
        status["bytes"] = nbytes
        status["sha256"] = sha256_file(dest)
        status["decoded_width"] = width
        status["decoded_height"] = height
        if not ok_img:
            failed += 1
            dest.unlink(missing_ok=True)
            status["status"] = "corrupt"
            status["detail"] = detail_img
            records.append(status)
            print(f"CORRUPT {row['file_name']}: {detail_img}")
            continue
        downloaded += 1
        status["status"] = "downloaded"
        status["detail"] = "ok"
        records.append(status)
        if index % 10 == 0 or index == len(eligible):
            print(f"progress {index}/{len(eligible)} downloaded={downloaded} existing={skipped_existing} failed={failed} free={free_gib(IMAGES_DIR):.2f}GiB")

    summary = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "eligible": len(eligible),
        "downloaded": downloaded,
        "existing_ok": skipped_existing,
        "failed": failed,
        "stopped_for_disk": stopped,
        "stop_reason": stop_reason,
        "free_gib_start": start_free,
        "free_gib_end": free_gib(IMAGES_DIR),
        "image_root": str(IMAGES_DIR),
        "min_free_gib": MIN_FREE_GIB,
    }
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    MANIFESTS_V2.mkdir(parents=True, exist_ok=True)
    (MANIFESTS_V2 / "taco_download_log.json").write_text(
        json.dumps({"summary": summary, "records": records}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 0 if failed == 0 and not stopped else 1


if __name__ == "__main__":
    raise SystemExit(main())
