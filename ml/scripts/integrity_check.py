#!/usr/bin/env python3
"""Stage 5.3 pre-training dataset integrity check. Does not fit a model."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.images import open_taco_rgb  # noqa: E402
from swachhasetu_vision.paths import IMAGES_DIR, MANIFESTS, OFFICIAL_ANN, VIS_DIR  # noqa: E402

OVERLAY_DIR = VIS_DIR / "integrity_overlays"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def draw_boxes(path: Path, boxes: list, dest: Path, caption: str) -> None:
    image = open_taco_rgb(path)
    draw = ImageDraw.Draw(image)
    for box in boxes:
        x, y, w, h = box
        draw.rectangle([x, y, x + w, y + h], outline=(255, 24, 24), width=max(3, image.width // 350))
    image.thumbnail((900, 900))
    dest.parent.mkdir(parents=True, exist_ok=True)
    banner = Image.new("RGB", (image.width, image.height + 36), (245, 245, 245))
    banner.paste(image, (0, 36))
    ImageDraw.Draw(banner).text((8, 8), caption[:90], fill=(20, 20, 20))
    banner.save(dest)


def main() -> int:
    official = json.loads(OFFICIAL_ANN.read_text(encoding="utf-8"))
    official_images = {int(im["id"]): im for im in official["images"]}
    splits = {}
    for name in ("train", "val", "test"):
        splits[name] = set(json.loads((MANIFESTS / f"split_{name}_ids.json").read_text())["image_ids"])
    overlap = {
        "train_val": sorted(splits["train"] & splits["val"]),
        "train_test": sorted(splits["train"] & splits["test"]),
        "val_test": sorted(splits["val"] & splits["test"]),
    }
    prepared = json.loads((MANIFESTS / "taco1_all_usable.json").read_text(encoding="utf-8"))
    ann_ids = [int(a["id"]) for a in prepared["annotations"]]
    orig_ann_ids = [int(a.get("original_annotation_id", a["id"])) for a in prepared["annotations"]]
    id_counts = Counter(ann_ids)
    dup_prepared = [i for i, n in id_counts.items() if n > 1]

    official_ann_id_counts = Counter(int(a["id"]) for a in official["annotations"])
    official_collisions = []
    for ann_id, n in official_ann_id_counts.items():
        if n > 1:
            rows = [a for a in official["annotations"] if int(a["id"]) == ann_id]
            official_collisions.append(
                {
                    "annotation_id": ann_id,
                    "count": n,
                    "image_ids": [int(a["image_id"]) for a in rows],
                    "bboxes": [a["bbox"] for a in rows],
                    "category_ids": [int(a["category_id"]) for a in rows],
                    "interpretation": (
                        "Same JSON annotation id on different image_ids and different boxes: "
                        "source identifier collision, not two copies of one object."
                    ),
                }
            )

    exif_swaps = []
    alignment_ok = 0
    alignment_fail = []
    for image in prepared["images"]:
        image_id = int(image["id"])
        path = IMAGES_DIR / image["file_name"]
        raw = Image.open(path)
        raw_size = raw.size
        oriented = ImageOps.exif_transpose(raw)
        oriented_size = oriented.size
        json_size = (int(image["width"]), int(image["height"]))
        if raw_size != json_size and oriented_size == json_size:
            exif_swaps.append(image_id)
        boxes = [a["bbox"] for a in prepared["annotations"] if int(a["image_id"]) == image_id]
        fails = []
        for x, y, w, h in boxes:
            if x < -1 or y < -1 or x + w > json_size[0] + 1 or y + h > json_size[1] + 1:
                fails.append([x, y, w, h])
        if fails:
            alignment_fail.append({"image_id": image_id, "boxes": fails, "size": json_size})
        else:
            alignment_ok += 1

    # overlays: first 4 EXIF-corrected usable images plus 2 multi-object
    OVERLAY_DIR.mkdir(parents=True, exist_ok=True)
    overlays = []
    by_image_anns = defaultdict(list)
    for ann in prepared["annotations"]:
        by_image_anns[int(ann["image_id"])].append(ann)
    for image_id in exif_swaps[:4]:
        info = official_images[image_id]
        dest = OVERLAY_DIR / f"exif_{image_id}.jpg"
        draw_boxes(
            IMAGES_DIR / info["file_name"],
            [a["bbox"] for a in by_image_anns[image_id]],
            dest,
            f"EXIF transpose image_id={image_id} n={len(by_image_anns[image_id])}",
        )
        overlays.append(str(dest.relative_to(ROOT)))
    multi = sorted(by_image_anns, key=lambda i: -len(by_image_anns[i]))[:2]
    for image_id in multi:
        info = official_images[image_id]
        dest = OVERLAY_DIR / f"multi_{image_id}.jpg"
        draw_boxes(
            IMAGES_DIR / info["file_name"],
            [a["bbox"] for a in by_image_anns[image_id]],
            dest,
            f"multi-object image_id={image_id} n={len(by_image_anns[image_id])}",
        )
        overlays.append(str(dest.relative_to(ROOT)))

    freeze = {}
    for path in sorted(MANIFESTS.glob("*")):
        if path.is_file() and path.suffix in {".json", ".csv"}:
            freeze[path.name] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}

    report = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "split_overlap": overlap,
        "split_counts": {k: len(v) for k, v in splits.items()},
        "prepared_annotation_ids_unique": len(dup_prepared) == 0,
        "prepared_duplicate_ids": dup_prepared,
        "prepared_original_annotation_id_unique": len(orig_ann_ids) == len(set(orig_ann_ids)),
        "official_annotation_id_collisions": official_collisions,
        "exif_orientation_swaps_in_usable_set": len(exif_swaps),
        "exif_swap_image_ids_sample": exif_swaps[:12],
        "images_with_boxes_inside_oriented_frame": alignment_ok,
        "images_with_boxes_outside_frame": alignment_fail[:10],
        "overlay_paths_gitignored": overlays,
        "overlay_note": "Visual check only; photographs not committed.",
        "manifest_freeze": freeze,
        "official_annotations_sha256": sha256_file(OFFICIAL_ANN),
    }
    (MANIFESTS / "stage53_integrity_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    freeze["stage53_integrity_report.json"] = {
        "sha256": sha256_file(MANIFESTS / "stage53_integrity_report.json"),
        "bytes": (MANIFESTS / "stage53_integrity_report.json").stat().st_size,
        "note": "hashed after write of this report excluding self-update of freeze map",
    }
    (MANIFESTS / "stage53_manifest_freeze.json").write_text(
        json.dumps(
            {
                "utc": report["utc"],
                "policy": "Frozen before Stage 5.3 training. Training did not start.",
                "files": {k: v for k, v in freeze.items() if k != "stage53_integrity_report.json"},
                "official_annotations_sha256": report["official_annotations_sha256"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({k: report[k] for k in report if k not in {"manifest_freeze", "overlay_paths_gitignored"}}, indent=2))
    print("overlays", overlays)
    ok = (
        not any(overlap.values())
        and len(dup_prepared) == 0
        and not alignment_fail
        and report["exif_orientation_swaps_in_usable_set"] >= 0
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
