#!/usr/bin/env python3
"""Audit official TACO photograph licences. Does not download images."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.license_policy import classify_image_license  # noqa: E402
from swachhasetu_vision.paths import (  # noqa: E402
    MANIFESTS_V2,
    OFFICIAL_ANN,
    UNOFFICIAL_ANN,
    UPSTREAM,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if not OFFICIAL_ANN.is_file():
        print(f"missing official annotations: {OFFICIAL_ANN}", file=sys.stderr)
        return 1
    coco = json.loads(OFFICIAL_ANN.read_text(encoding="utf-8"))
    commit = (UPSTREAM / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    if commit.startswith("ref:"):
        ref = commit.split(" ", 1)[1].strip()
        commit = (UPSTREAM / ".git" / ref).read_text(encoding="utf-8").strip()

    source = {
        "source_url": "https://github.com/pedropro/TACO",
        "paper": "https://arxiv.org/abs/2003.06975",
        "citation": (
            "Pedro F. Proença and Pedro Simões, "
            "TACO: Trash Annotations in Context for Litter Detection, "
            "arXiv:2003.06975, 2020."
        ),
        "repository_revision": commit,
        "annotation_relpath": "data/annotations.json",
        "annotation_sha256": sha256_file(OFFICIAL_ANN),
        "annotation_bytes": OFFICIAL_ANN.stat().st_size,
        "download_date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "toolkit_license": "MIT (TACO repository LICENSE; code only)",
        "annotation_license": "CC BY 4.0 as stated on tacodataset.org for annotations",
        "unofficial_annotations_used": False,
        "unofficial_present": UNOFFICIAL_ANN.is_file(),
        "unofficial_sha256": sha256_file(UNOFFICIAL_ANN) if UNOFFICIAL_ANN.is_file() else None,
        "image_count_official": len(coco["images"]),
        "annotation_count_official": len(coco["annotations"]),
        "category_count_official": len(coco["categories"]),
        "licenses_table_length": len(coco.get("licenses") or []),
        "policy": (
            "Stage 5.3 research-use: official reviewed images may be used for local "
            "non-commercial academic training. Original JSON license strings are preserved "
            "and are not rewritten as CC BY 4.0. Basis: Zenodo v1.0 CC BY 4.0 "
            "10.5281/zenodo.3587843, paper free-copyright statement, TACO T&C. "
            "Photos, checkpoints, and public deployment are not authorized by this decision."
        ),
        "zenodo": {
            "doi": "10.5281/zenodo.3587843",
            "version": "v1.0",
            "license_id": "cc-by-4.0",
            "file": "TACO.zip",
            "bytes": 2719810615,
            "md5": "e9149407d883e21a8d224feef8210920",
            "purpose": "train and evaluate object detection algorithms",
            "archive_downloaded_here": False,
            "reason_archive_not_fetched": (
                "Reuse GitHub official annotations plus per-image host URLs to avoid a "
                "second 2.7 GiB copy while keeping the 15 GiB free-disk floor. Zenodo is "
                "the licence publication of record."
            ),
        },
        "fair_dealing_note": (
            "Indian Copyright Act s.52(1)(a)(i) fair dealing for research is supporting "
            "context for local academic use. It is not treated as a blanket exemption."
        ),
    }

    rows = []
    decisions = Counter()
    for image in coco["images"]:
        classified = classify_image_license(image.get("license"))
        decisions[classified["eligibility"]] += 1
        rows.append(
            {
                "image_id": image["id"],
                "source_url": image.get("flickr_url") or "",
                "file_name": image.get("file_name") or "",
                "license_identifier": classified["license_identifier"],
                "license_description": classified["license_description"],
                "required_attribution": classified["required_attribution"],
                "eligibility": classified["eligibility"],
                "exclusion_reason": classified["exclusion_reason"],
                "research_use_basis": classified.get("research_use_basis", ""),
                "redistribution_of_photos": classified.get("redistribution_of_photos", ""),
                "public_model_deployment": classified.get("public_model_deployment", ""),
                "commercial_use": classified.get("commercial_use", ""),
                "width": image.get("width"),
                "height": image.get("height"),
            }
        )

    MANIFESTS_V2.mkdir(parents=True, exist_ok=True)
    csv_path = MANIFESTS_V2 / "taco_image_license_eligibility.csv"
    fieldnames = [
        "image_id",
        "source_url",
        "file_name",
        "license_identifier",
        "license_description",
        "required_attribution",
        "eligibility",
        "exclusion_reason",
        "research_use_basis",
        "redistribution_of_photos",
        "public_model_deployment",
        "commercial_use",
        "width",
        "height",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    source["eligibility_counts"] = dict(decisions)
    source["eligible_image_ids"] = [
        r["image_id"]
        for r in rows
        if r["eligibility"] in {"eligible", "research_use_local_academic"}
    ]
    (MANIFESTS_V2 / "taco_source.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: source[k] for k in source if k != "eligible_image_ids"}, indent=2))
    print(f"wrote {csv_path} rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
