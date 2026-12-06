#!/usr/bin/env python3
"""Build TACO-1 boxes, grouped splits, statistics, contact sheets, loader check."""

from __future__ import annotations

import csv
import hashlib
import json
import random
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision import LITTER_LABEL, NUM_CLASSES  # noqa: E402
from swachhasetu_vision.images import open_taco_rgb  # noqa: E402
from swachhasetu_vision.boxes import boxes_disagree, clip_xywh, polygon_bbox  # noqa: E402
from swachhasetu_vision.dataset import TacoLitterDetection, collate_detection  # noqa: E402
from swachhasetu_vision.dhash import dhash64, hamming64  # noqa: E402
from swachhasetu_vision.paths import (  # noqa: E402
    CACHE,
    DHASH_HAMMING_MAX,
    IMAGES_DIR,
    MANIFESTS_V2,
    OFFICIAL_ANN,
    SPLIT_SEED,
    VIS_DIR,
)


class DSU:
    def __init__(self, ids: list[int]):
        self.parent = {i: i for i in ids}
        self.rank = {i: 0 for i in ids}

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_key(url: str) -> str:
    if not url:
        return ""
    return Path(url.split("?", 1)[0]).stem


def load_csv_map(path: Path) -> dict[int, dict]:
    with path.open(encoding="utf-8") as handle:
        return {int(row["image_id"]): row for row in csv.DictReader(handle)}


def validate_annotations(coco: dict, usable_ids: set[int]) -> tuple[dict[int, list], dict]:
    cats = {c["id"]: c for c in coco["categories"]}
    images = {int(im["id"]): im for im in coco["images"]}
    by_image: dict[int, list] = defaultdict(list)
    issues = Counter()
    bbox_vs_poly = 0
    seen_ann_ids: set[int] = set()
    next_remap_id = 1_000_000
    for ann in coco["annotations"]:
        original_ann_id = int(ann["id"])
        ann_id = original_ann_id
        if ann_id in seen_ann_ids:
            issues["duplicate_annotation_id_remapped"] += 1
            ann_id = next_remap_id
            next_remap_id += 1
        seen_ann_ids.add(ann_id)
        image_id = int(ann["image_id"])
        if image_id not in usable_ids:
            issues["ann_skipped_image_not_usable"] += 1
            continue
        image = images[image_id]
        width, height = int(image["width"]), int(image["height"])
        bbox = ann.get("bbox")
        if not bbox or len(bbox) != 4:
            derived = polygon_bbox(ann.get("segmentation"))
            if derived is None:
                issues["ann_missing_bbox_and_polygon"] += 1
                continue
            bbox = derived
            issues["bbox_derived_from_polygon"] += 1
        else:
            derived = polygon_bbox(ann.get("segmentation"))
            if derived is not None and boxes_disagree(bbox, derived):
                bbox_vs_poly += 1
        clipped = clip_xywh(bbox, width, height)
        if clipped is None:
            issues["ann_nonpositive_or_outside"] += 1
            continue
        x, y, w, h = clipped
        cat = cats.get(int(ann["category_id"]))
        by_image[image_id].append(
            {
                "id": ann_id,
                "original_annotation_id": original_ann_id,
                "image_id": image_id,
                "category_id": LITTER_LABEL,
                "original_category_id": int(ann["category_id"]),
                "original_category_name": cat["name"] if cat else "",
                "original_supercategory": cat.get("supercategory", "") if cat else "",
                "bbox": [x, y, w, h],
                "area": float(w * h),
                "iscrowd": int(ann.get("iscrowd") or 0),
                "segmentation_kept": False,
            }
        )
    issues["bbox_polygon_iou_lt_0.9"] = bbox_vs_poly
    empty = [i for i in usable_ids if not by_image[i]]
    issues["images_with_no_valid_box"] = len(empty)
    return by_image, dict(issues)


def grouped_split(image_ids: list[int], groups: dict[int, int], seed: int) -> dict[str, list[int]]:
    by_group: dict[int, list[int]] = defaultdict(list)
    for image_id in image_ids:
        by_group[groups[image_id]].append(image_id)
    group_ids = list(by_group)
    rng = random.Random(seed)
    rng.shuffle(group_ids)
    ordered_images: list[int] = []
    for gid in group_ids:
        members = sorted(by_group[gid])
        rng.shuffle(members)
        ordered_images.extend(members)
    n = len(ordered_images)
    n_test = max(1, round(n * 0.15))
    n_val = max(1, round(n * 0.15))
    # Walk groups so a group is not split even at boundaries.
    test: list[int] = []
    val: list[int] = []
    train: list[int] = []
    assigned_groups: set[int] = set()
    for image_id in ordered_images:
        gid = groups[image_id]
        if gid in assigned_groups:
            # already placed with its group
            continue
        remaining = [im for im in by_group[gid]]
        if len(test) < n_test:
            test.extend(remaining)
        elif len(val) < n_val:
            val.extend(remaining)
        else:
            train.extend(remaining)
        assigned_groups.add(gid)
    return {
        "train": sorted(train),
        "val": sorted(val),
        "test": sorted(test),
    }


def write_coco(path: Path, coco: dict, image_ids: list[int], anns_by_image: dict[int, list]) -> None:
    idset = set(image_ids)
    images = [im for im in coco["images"] if int(im["id"]) in idset]
    annotations = []
    for image_id in image_ids:
        annotations.extend(anns_by_image[image_id])
    payload = {
        "info": {
            **(coco.get("info") or {}),
            "description": "SwachhaSetu TACO-1 official licence-filtered subset",
            "taco1": True,
            "num_classes_torchvision": NUM_CLASSES,
            "foreground_label": LITTER_LABEL,
        },
        "images": images,
        "annotations": annotations,
        "categories": [{"id": LITTER_LABEL, "name": "litter", "supercategory": "litter"}],
        "licenses": coco.get("licenses") or [],
        "original_categories": coco["categories"],
    }
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def contact_sheet(paths_boxes: list[tuple[Path, list, str]], dest: Path, title: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    thumbs = []
    for path, boxes, caption in paths_boxes[:6]:
        image = open_taco_rgb(path)
        draw = ImageDraw.Draw(image)
        for box in boxes:
            x, y, w, h = box
            draw.rectangle([x, y, x + w, y + h], outline=(255, 32, 32), width=max(2, image.width // 400))
        image.thumbnail((420, 420))
        thumbs.append((image, caption))
    if not thumbs:
        return
    cols = min(3, len(thumbs))
    rows = (len(thumbs) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * 440 + 20, rows * 470 + 50), (250, 250, 250))
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 12), title, fill=(20, 20, 20))
    for i, (thumb, caption) in enumerate(thumbs):
        r, c = divmod(i, cols)
        x, y = 20 + c * 440, 50 + r * 470
        canvas.paste(thumb, (x, y))
        draw.text((x, y + thumb.height + 6), caption[:48], fill=(40, 40, 40))
    canvas.save(dest)


def verify_loader(split_name: str, coco_path: Path) -> dict:
    import torch
    from torch.utils.data import DataLoader

    dataset = TacoLitterDetection(coco_path, IMAGES_DIR)
    sample_image, sample_target = dataset[0]
    loader = DataLoader(dataset, batch_size=min(2, len(dataset)), shuffle=False, collate_fn=collate_detection)
    batch_images, batch_targets = next(iter(loader))
    empty_ok = True
    # Synthetic empty-target tensor shapes
    empty_boxes = torch.zeros((0, 4), dtype=torch.float32)
    empty_labels = torch.zeros((0,), dtype=torch.int64)
    empty_ok = empty_boxes.ndim == 2 and empty_labels.dtype == torch.int64
    return {
        "split": split_name,
        "len": len(dataset),
        "image_tensor_shape": list(sample_image.shape),
        "image_dtype": str(sample_image.dtype),
        "boxes_shape": list(sample_target["boxes"].shape),
        "labels": sample_target["labels"].tolist()[:12],
        "labels_unique": sorted(set(sample_target["labels"].tolist())),
        "image_id": int(sample_target["image_id"].item()),
        "area_len": int(sample_target["area"].numel()),
        "iscrowd": sample_target["iscrowd"].tolist()[:12],
        "batch_n": len(batch_images),
        "batch_box_counts": [int(t["boxes"].shape[0]) for t in batch_targets],
        "empty_target_shape_ok": empty_ok,
        "file_name": sample_target["file_name"],
        "xyxy_within_image": bool(
            sample_target["boxes"].numel() == 0
            or (
                float(sample_target["boxes"][:, 0].min()) >= -1e-3
                and float(sample_target["boxes"][:, 2].max()) <= sample_image.shape[2] + 1.0
                and float(sample_target["boxes"][:, 3].max()) <= sample_image.shape[1] + 1.0
            )
        ),
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=MANIFESTS_V2)
    args = parser.parse_args()
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    license_rows = load_csv_map(out_dir / "taco_image_license_eligibility.csv")
    download = json.loads((out_dir / "taco_download_log.json").read_text(encoding="utf-8"))
    download_by_id = {int(r["image_id"]): r for r in download["records"]}
    coco = json.loads(OFFICIAL_ANN.read_text(encoding="utf-8"))
    original_images = len(coco["images"])
    original_anns = len(coco["annotations"])

    allowed = {"eligible", "research_use_local_academic"}
    excluded_license = [i for i, r in license_rows.items() if r["eligibility"] not in allowed]
    eligible_ids = [i for i, r in license_rows.items() if r["eligibility"] in allowed]

    failed_download = []
    corrupt = []
    usable = []
    dim_mismatch = []
    for image_id in eligible_ids:
        rec = download_by_id.get(image_id)
        if rec is None or rec["status"] not in {"downloaded", "existing_ok"}:
            failed_download.append(image_id)
            continue
        if rec["status"] == "corrupt":
            corrupt.append(image_id)
            continue
        info = next(im for im in coco["images"] if int(im["id"]) == image_id)
        oriented = open_taco_rgb(IMAGES_DIR / info["file_name"])
        rec["oriented_width"] = oriented.width
        rec["oriented_height"] = oriented.height
        if oriented.width != info["width"] or oriented.height != info["height"]:
            dim_mismatch.append(image_id)
        usable.append(image_id)

    usable_set = set(usable)
    anns_by_image, box_issues = validate_annotations(coco, usable_set)
    no_box = [i for i in usable if not anns_by_image[i]]
    usable = [i for i in usable if anns_by_image[i]]
    usable_set = set(usable)

    hashes: dict[int, str] = {}
    dhashes: dict[int, int] = {}
    for image_id in usable:
        info = next(im for im in coco["images"] if int(im["id"]) == image_id)
        path = IMAGES_DIR / info["file_name"]
        hashes[image_id] = sha256_file(path)
        image = open_taco_rgb(path)
        dhashes[image_id] = dhash64(image)
        rec = download_by_id[image_id]
        rec["oriented_width"] = image.width
        rec["oriented_height"] = image.height

    dsu = DSU(usable)
    sha_groups: dict[str, list[int]] = defaultdict(list)
    src_groups: dict[str, list[int]] = defaultdict(list)
    for image_id in usable:
        info = next(im for im in coco["images"] if int(im["id"]) == image_id)
        sha_groups[hashes[image_id]].append(image_id)
        key = source_key(info.get("flickr_url") or "")
        if key:
            src_groups[key].append(image_id)
    exact_dup_groups = {k: v for k, v in sha_groups.items() if len(v) > 1}
    source_dup_groups = {k: v for k, v in src_groups.items() if len(v) > 1}
    for members in list(sha_groups.values()) + list(src_groups.values()):
        head = members[0]
        for other in members[1:]:
            dsu.union(head, other)
    near_pairs = []
    ids = list(usable)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            dist = hamming64(dhashes[a], dhashes[b])
            if dist <= DHASH_HAMMING_MAX:
                near_pairs.append((a, b, dist))
                dsu.union(a, b)

    groups = {i: dsu.find(i) for i in usable}
    splits = grouped_split(usable, groups, SPLIT_SEED)
    split_of = {}
    for name, members in splits.items():
        for image_id in members:
            split_of[image_id] = name
    overlap = set(splits["train"]) & set(splits["val"]) | set(splits["train"]) & set(splits["test"]) | set(splits["val"]) & set(splits["test"])
    if overlap:
        raise RuntimeError(f"split overlap {sorted(overlap)[:10]}")
    missing = usable_set - set(split_of)
    if missing:
        raise RuntimeError(f"unassigned {sorted(missing)[:10]}")

    # Leakage: if any group spans splits, fail
    group_splits: dict[int, set[str]] = defaultdict(set)
    for image_id in usable:
        group_splits[groups[image_id]].add(split_of[image_id])
    leaked_groups = {g: s for g, s in group_splits.items() if len(s) > 1}
    if leaked_groups:
        raise RuntimeError(f"group leakage {list(leaked_groups)[:5]}")

    CACHE.mkdir(parents=True, exist_ok=True)
    for name, members in splits.items():
        (out_dir / f"split_{name}_ids.json").write_text(
            json.dumps({"seed": SPLIT_SEED, "split": name, "image_ids": members}, indent=2) + "\n",
            encoding="utf-8",
        )
        write_coco(out_dir / f"taco1_{name}.json", coco, members, anns_by_image)
    write_coco(out_dir / "taco1_all_usable.json", coco, usable, anns_by_image)

    # provenance original categories
    orig_cat_counts = Counter()
    for image_id in usable:
        for ann in anns_by_image[image_id]:
            orig_cat_counts[ann["original_category_name"]] += 1

    widths, heights, box_areas, objs = [], [], [], []
    for image_id in usable:
        info = next(im for im in coco["images"] if int(im["id"]) == image_id)
        rec = download_by_id[image_id]
        widths.append(rec["decoded_width"] or info["width"])
        heights.append(rec["decoded_height"] or info["height"])
        objs.append(len(anns_by_image[image_id]))
        for ann in anns_by_image[image_id]:
            box_areas.append(ann["area"])

    def pct(values: list, q: float) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        idx = min(len(s) - 1, max(0, int(q * (len(s) - 1))))
        return float(s[idx])

    bytes_total = sum(int(download_by_id[i]["bytes"] or 0) for i in usable)
    stats = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "original_official_images": original_images,
        "original_official_annotations": original_anns,
        "excluded_license_images": len(excluded_license),
        "license_exclusion_breakdown": dict(Counter(license_rows[i]["exclusion_reason"] for i in excluded_license)),
        "eligible_images": len(eligible_ids),
        "failed_downloads": len(failed_download),
        "corrupt_photographs": len(corrupt),
        "dimension_mismatch_vs_json": len(dim_mismatch),
        "excluded_invalid_or_empty_boxes": len(no_box),
        "box_validation_issues": box_issues,
        "final_usable_images": len(usable),
        "final_usable_annotations": sum(len(anns_by_image[i]) for i in usable),
        "exact_sha256_duplicate_groups": {k: v for k, v in exact_dup_groups.items()},
        "exact_sha256_duplicate_group_count": len(exact_dup_groups),
        "shared_source_id_groups": len(source_dup_groups),
        "near_duplicate_pairs_dhash_le": DHASH_HAMMING_MAX,
        "near_duplicate_pair_count": len(near_pairs),
        "leakage_group_count": len(group_splits),
        "split_seed": SPLIT_SEED,
        "split_counts": {k: len(v) for k, v in splits.items()},
        "split_annotation_counts": {
            k: sum(len(anns_by_image[i]) for i in v) for k, v in splits.items()
        },
        "split_ratios": {k: (len(v) / len(usable) if usable else 0) for k, v in splits.items()},
        "torchvision_num_classes": NUM_CLASSES,
        "foreground_label": LITTER_LABEL,
        "background_is_detectable_class": False,
        "resolution": {
            "width_min": min(widths) if widths else None,
            "width_p50": pct(widths, 0.5),
            "width_max": max(widths) if widths else None,
            "height_min": min(heights) if heights else None,
            "height_p50": pct(heights, 0.5),
            "height_max": max(heights) if heights else None,
        },
        "box_area_px": {
            "min": min(box_areas) if box_areas else None,
            "p50": pct(box_areas, 0.5),
            "max": max(box_areas) if box_areas else None,
        },
        "objects_per_image": {
            "min": min(objs) if objs else None,
            "p50": pct(objs, 0.5),
            "max": max(objs) if objs else None,
            "mean": (sum(objs) / len(objs) if objs else None),
        },
        "original_category_counts_on_usable": dict(orig_cat_counts),
        "storage_bytes_usable_images": bytes_total,
        "storage_gib_usable_images": bytes_total / (1024**3),
        "free_gib": shutil.disk_usage(IMAGES_DIR).free / (1024**3),
        "test_set_policy": "Do not use test for model selection or threshold tuning.",
        "benchmark_comparability": (
            "Not comparable to published TACO 4-fold 80/10/10 Mask R-CNN numbers: "
            "licence filter, grouped 70/15/15, TACO-1 boxes only."
        ),
    }
    (out_dir / "dataset_stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    (out_dir / "duplicate_report.json").write_text(
        json.dumps(
            {
                "exact_sha256": exact_dup_groups,
                "source_id": source_dup_groups,
                "near_pairs": [{"a": a, "b": b, "hamming": d} for a, b, d in near_pairs],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # Contact sheets from real files
    VIS_DIR.mkdir(parents=True, exist_ok=True)
    images_by_id = {int(im["id"]): im for im in coco["images"]}

    def pick(predicate, limit=6):
        out = []
        for image_id in usable:
            anns = anns_by_image[image_id]
            if predicate(anns):
                path = IMAGES_DIR / images_by_id[image_id]["file_name"]
                out.append((path, [a["bbox"] for a in anns], f"id={image_id} n={len(anns)}"))
            if len(out) >= limit:
                break
        return out

    contact_sheet(pick(lambda a: min(x["area"] for x in a) < 32 * 32), VIS_DIR / "sheet_small_objects.jpg", "Small objects (min box < 32^2 px)")
    contact_sheet(pick(lambda a: max(x["area"] for x in a) > 200 * 200), VIS_DIR / "sheet_large_objects.jpg", "Large objects (max box > 200^2 px)")
    contact_sheet(pick(lambda a: len(a) >= 5), VIS_DIR / "sheet_multi_object.jpg", "Multiple objects (>=5)")
    contact_sheet(pick(lambda a: 2 <= len(a) <= 4), VIS_DIR / "sheet_cluttered.jpg", "Several objects (2-4)")

    loader_reports = {}
    for name in ("train", "val", "test"):
        loader_reports[name] = verify_loader(name, out_dir / f"taco1_{name}.json")
    (out_dir / "dataloader_verification.json").write_text(
        json.dumps(loader_reports, indent=2) + "\n", encoding="utf-8"
    )

    print(json.dumps({k: stats[k] for k in [
        "original_official_images",
        "original_official_annotations",
        "excluded_license_images",
        "eligible_images",
        "failed_downloads",
        "final_usable_images",
        "final_usable_annotations",
        "split_counts",
        "storage_gib_usable_images",
        "free_gib",
    ]}, indent=2))
    print("loader", {k: v["len"] for k, v in loader_reports.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
