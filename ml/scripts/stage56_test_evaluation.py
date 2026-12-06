#!/usr/bin/env python3
"""Stage 5.6 frozen TACO-1 v2 test evaluation. One pass per model. No threshold search."""

from __future__ import annotations

import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

import torch
from PIL import ImageDraw
from torch.utils.data import DataLoader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.dataset import TacoLitterDetection, collate_detection  # noqa: E402
from swachhasetu_vision.error_analysis import (  # noqa: E402
    PRIMARY_SCORE,
    analyze_model,
    collect_detections,
    load_model,
)
from swachhasetu_vision.images import open_taco_rgb  # noqa: E402
from swachhasetu_vision.paths import IMAGES_DIR, MANIFESTS_V2  # noqa: E402
from swachhasetu_vision.split_guard import SplitGuardError, abort_if_cross_split_near_duplicates, ensure_test_manifest  # noqa: E402
from swachhasetu_vision.transforms import EvalTransform  # noqa: E402

PROTOCOL = MANIFESTS_V2 / "stage56_test_protocol.json"
PROTOCOL_HASH = MANIFESTS_V2 / "stage56_test_protocol.sha256"
RESULTS = MANIFESTS_V2 / "stage56_test_results.json"
OUT = ROOT / "data/cache/stage5/runs/stage56"
VAL_ANALYSIS = MANIFESTS_V2 / "stage55_val_analysis.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def abort(message: str) -> int:
    print("ABORT before inference:", message, file=sys.stderr)
    return 2


def load_ids(path: Path) -> list[int]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [int(i) for i in payload["image_ids"]]


def jpeg_sha256(path: Path) -> str:
    return sha256_file(path)


def verify_protocol() -> tuple[dict, str] | int:
    if not PROTOCOL.is_file() or not PROTOCOL_HASH.is_file():
        return abort("protocol or protocol hash missing; lock protocol first")
    digest = sha256_file(PROTOCOL)
    expected = PROTOCOL_HASH.read_text(encoding="utf-8").strip().split()[0]
    if digest != expected:
        return abort(f"protocol hash mismatch {digest} != {expected}")
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    if protocol.get("post_test_threshold_tuning_forbidden") is not True:
        return abort("protocol must forbid post-test tuning")
    return protocol, digest


def verify_artifacts(protocol: dict) -> dict | int:
    checks = {}
    for key, spec in (("primary_detector", protocol["primary_detector"]), ("comparative_detector", protocol["comparative_detector"])):
        path = ROOT / spec["checkpoint"]
        digest = sha256_file(path)
        checks[key] = {"path": str(path), "sha256": digest, "match": digest == spec["sha256"]}
        if digest != spec["sha256"]:
            return abort(f"{key} checkpoint hash changed")
    for split in ("train", "val"):
        spec = protocol["dataset"][split]
        coco = ROOT / spec["file"]
        ids = ROOT / spec["split_ids_file"]
        coco_sha = sha256_file(coco)
        ids_sha = sha256_file(ids)
        payload = json.loads(coco.read_text(encoding="utf-8"))
        n_im, n_ann = len(payload["images"]), len(payload["annotations"])
        ok = (
            coco_sha == spec["sha256"]
            and ids_sha == spec["split_ids_sha256"]
            and n_im == spec["expected_images"]
            and n_ann == spec["expected_boxes"]
        )
        checks[split] = {"coco_sha256": coco_sha, "ids_sha256": ids_sha, "n_images": n_im, "n_anns": n_ann, "match": ok}
        if not ok:
            return abort(f"{split} identity mismatch")
    stats_path = ROOT / "ml/manifests/v2/dataset_stats.json"
    stats_sha = sha256_file(stats_path)
    if stats_sha != protocol["dataset"]["test"]["dataset_stats_sha256"]:
        return abort("dataset_stats.json changed")
    checks["dataset_stats_sha256"] = stats_sha
    return checks


def verify_test_and_leakage(protocol: dict) -> dict | int:
    test_path = ensure_test_manifest(ROOT / protocol["dataset"]["test"]["file"])
    test_ids_path = ROOT / protocol["dataset"]["test"]["split_ids_file"]
    if sha256_file(test_ids_path) != protocol["dataset"]["test"]["split_ids_sha256"]:
        return abort("split_test_ids.json hash mismatch")
    locked_ids = set(load_ids(test_ids_path))
    coco = json.loads(test_path.read_text(encoding="utf-8"))
    images = coco["images"]
    anns = coco["annotations"]
    coco_ids = {int(im["id"]) for im in images}
    n_im, n_ann = len(images), len(anns)
    expected_im = protocol["dataset"]["test"]["expected_images"]
    expected_ann = protocol["dataset"]["test"]["expected_boxes"]
    if n_im != expected_im or n_ann != expected_ann:
        return abort(f"test size {n_im}/{n_ann} != {expected_im}/{expected_ann}")
    if coco_ids != locked_ids:
        return abort("taco1_test.json image ids do not match split_test_ids.json")
    train_ids = set(load_ids(ROOT / protocol["dataset"]["train"]["split_ids_file"]))
    val_ids = set(load_ids(ROOT / protocol["dataset"]["val"]["split_ids_file"]))
    overlap = {
        "train_val": sorted(train_ids & val_ids),
        "train_test": sorted(train_ids & coco_ids),
        "val_test": sorted(val_ids & coco_ids),
    }
    if any(overlap.values()):
        return abort(f"image id overlap { {k: v for k, v in overlap.items() if v} }")
    # file names and content hashes
    def files_for(coco_path: Path) -> dict[int, dict]:
        payload = json.loads(coco_path.read_text(encoding="utf-8"))
        return {int(im["id"]): im for im in payload["images"]}

    train_im = files_for(ROOT / protocol["dataset"]["train"]["file"])
    val_im = files_for(ROOT / protocol["dataset"]["val"]["file"])
    test_im = {int(im["id"]): im for im in images}

    def names(mapping):
        return {im["file_name"] for im in mapping.values()}

    name_overlap = {
        "train_test": sorted(names(train_im) & names(test_im)),
        "val_test": sorted(names(val_im) & names(test_im)),
        "train_val": sorted(names(train_im) & names(val_im)),
    }
    if any(name_overlap.values()):
        return abort(f"file_name overlap { {k: v for k, v in name_overlap.items() if v} }")

    def content_hashes(mapping):
        out = {}
        for image_id, im in mapping.items():
            path = IMAGES_DIR / im["file_name"]
            if not path.is_file():
                raise FileNotFoundError(path)
            out[image_id] = jpeg_sha256(path)
        return out

    train_h = content_hashes(train_im)
    val_h = content_hashes(val_im)
    test_h = content_hashes(test_im)
    train_set, val_set, test_set = set(train_h.values()), set(val_h.values()), set(test_h.values())
    hash_overlap = {
        "train_test": len(train_set & test_set),
        "val_test": len(val_set & test_set),
        "train_val": len(train_set & val_set),
    }
    if any(hash_overlap.values()):
        return abort(f"jpeg sha256 overlap {hash_overlap}")

    dup = json.loads((MANIFESTS_V2 / "duplicate_report.json").read_text(encoding="utf-8"))
    split_of = {}
    for image_id in train_ids:
        split_of[image_id] = "train"
    for image_id in val_ids:
        split_of[image_id] = "val"
    for image_id in coco_ids:
        split_of[image_id] = "test"
    try:
        leaking_pairs = abort_if_cross_split_near_duplicates(dup.get("near_pairs", []), split_of)
    except SplitGuardError as exc:
        return abort(str(exc))
    bbox_vs_seg = []
    for ann in anns[:]:
        x, y, w, h = ann["bbox"]
        bbox_area = float(w * h)
        seg_area = float(ann.get("area", bbox_area))
        bbox_vs_seg.append(abs(bbox_area - seg_area))
    return {
        "test_coco_sha256": sha256_file(test_path),
        "n_images": n_im,
        "n_annotations": n_ann,
        "image_id_overlap": overlap,
        "file_name_overlap": name_overlap,
        "jpeg_sha256_overlap_counts": hash_overlap,
        "near_dup_pairs_crossing_splits": leaking_pairs,
        "bbox_minus_seg_area_abs": {
            "n": len(bbox_vs_seg),
            "mean": float(sum(bbox_vs_seg) / len(bbox_vs_seg)) if bbox_vs_seg else 0.0,
            "max": float(max(bbox_vs_seg) if bbox_vs_seg else 0.0),
            "n_gt_1px": int(sum(1 for v in bbox_vs_seg if v > 1.0)),
        },
        "size_bins_use": "bbox_width_times_height_not_segmentation_area",
        "exact_sha256_dups_in_prepare": dup.get("exact_sha256", {}),
    }


def cpu_latency(ckpt: Path, ds) -> dict:
    device = torch.device("cpu")
    model, cfg, _ = load_model(ckpt, device)
    loader = DataLoader(ds, batch_size=1, shuffle=False, num_workers=0, collate_fn=collate_detection)
    warmup = 5
    times = []
    n = 0
    with torch.inference_mode():
        for images, _targets in loader:
            batch = [images[0].to(device)]
            if n < warmup:
                _ = model(batch)
                n += 1
                continue
            t0 = time.perf_counter()
            _ = model(batch)
            times.append((time.perf_counter() - t0) * 1000.0)
            n += 1
    del model
    times.sort()
    if not times:
        return {"n": 0}
    return {
        "n": len(times),
        "warmup": warmup,
        "device": "cpu",
        "timed_interval": "model_forward_after_evaltransform_tensor_not_jpeg_decode",
        "median_ms": statistics.median(times),
        "p95_ms": times[max(0, int(round(0.95 * (len(times) - 1))))],
        "mean_ms": statistics.mean(times),
        "min_size": cfg["min_size"],
        "max_size": cfg["max_size"],
        "batch_size": 1,
    }


def draw_overlay(path: Path, gt, pred, dest: Path) -> None:
    image = open_taco_rgb(path)
    canvas = ImageDraw.Draw(image)
    w = max(2, image.width // 400)
    for box in gt:
        canvas.rectangle(box, outline=(0, 180, 0), width=w)
    for box, score in pred:
        canvas.rectangle(box, outline=(220, 30, 30), width=w)
        canvas.text((box[0], max(0, box[1] - 14)), f"{score:.2f}", fill=(220, 30, 30))
    image.thumbnail((1000, 1000))
    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest)


def picks_from_per_image(rows: list[dict], dump_images: list[dict]) -> dict:
    by_id = {r["image_id"]: r for r in rows}
    n_gt = {im["image_id"]: im["n_gt"] for im in dump_images}
    ids = list(by_id)
    return {
        "first": ids[0],
        "last": ids[-1],
        "most_gt": max(ids, key=lambda i: n_gt[i]),
        "success": max((i for i in ids if by_id[i]["fn"] == 0 and by_id[i]["tp"] > 0), default=ids[0], key=lambda i: by_id[i]["tp"]),
        "missed": max(ids, key=lambda i: by_id[i]["fn"]),
        "false_positives": max(ids, key=lambda i: by_id[i]["fp"]),
    }


def slim_analysis(analysis: dict) -> dict:
    return {k: v for k, v in analysis.items() if k != "per_image"}


def pp_delta(test: float, val: float) -> float:
    return (test - val) * 100.0


def main() -> int:
    locked = verify_protocol()
    if isinstance(locked, int):
        return locked
    protocol, protocol_sha = locked
    pre = verify_artifacts(protocol)
    if isinstance(pre, int):
        return pre
    leak = verify_test_and_leakage(protocol)
    if isinstance(leak, int):
        return leak
    print("verification passed; starting one inference pass per model", flush=True)
    test_json = ensure_test_manifest(ROOT / protocol["dataset"]["test"]["file"])
    ds = TacoLitterDetection(test_json, IMAGES_DIR, transforms=EvalTransform())
    if len(ds) != protocol["dataset"]["test"]["expected_images"]:
        return abort("dataset length mismatch after loader")
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    models = {
        "resnet50_fpn": protocol["primary_detector"],
        "mobilenet_v3_large_fpn": protocol["comparative_detector"],
    }
    results = {}
    overlay_dir = OUT / "overlays"
    overlay_dir.mkdir(parents=True, exist_ok=True)
    for name, spec in models.items():
        ckpt = ROOT / spec["checkpoint"]
        print("collecting", name, "on", device, flush=True)
        dump = collect_detections(name, ckpt, ds, device)
        analysis = analyze_model(dump, test_json, prf_thresholds=(0.25, 0.50, 0.75))
        print("cpu latency", name, flush=True)
        latency = cpu_latency(ckpt, ds)
        overlay_meta = {}
        by_im = {im["image_id"]: im for im in dump["images"]}
        for label, image_id in picks_from_per_image(analysis["per_image"], dump["images"]).items():
            row = by_im[image_id]
            pred = [(b, s) for b, s in zip(row["pred_boxes"], row["pred_scores"]) if s >= PRIMARY_SCORE]
            dest = overlay_dir / f"{name}_{label}_{image_id}.jpg"
            draw_overlay(IMAGES_DIR / row["file_name"], row["gt_boxes"], pred, dest)
            overlay_meta[label] = {
                "image_id": image_id,
                "prf": next(p for p in analysis["per_image"] if p["image_id"] == image_id),
            }
        results[name] = {
            "role": spec["role"],
            "selected_epoch": spec["selected_epoch"],
            "coco": analysis["coco"],
            **{k: analysis[k] for k in analysis if k not in {"coco", "per_image"}},
            "per_image_summary": {
                "n": len(analysis["per_image"]),
                "images_with_fn": sum(1 for p in analysis["per_image"] if p["fn"] > 0),
                "images_with_fp": sum(1 for p in analysis["per_image"] if p["fp"] > 0),
            },
            "cpu_latency": latency,
            "overlays": overlay_meta,
        }
        # drop heavy dumps
        del dump
    val = json.loads(VAL_ANALYSIS.read_text(encoding="utf-8"))
    comparison = {}
    for name in results:
        val_coco = val["recomputed_on_val"][name]
        test_coco = results[name]["coco"]
        val_prf = val_coco["prf"]
        test_prf = results[name]["prf_primary_0_5"]
        comparison[name] = {
            "map50_95_val": val_coco["map50_95"],
            "map50_95_test": test_coco["map50_95"],
            "map50_95_pp": pp_delta(test_coco["map50_95"], val_coco["map50_95"]),
            "ap50_pp": pp_delta(test_coco["ap50"], val_coco["ap50"]),
            "recall_0_5_val": val_prf["recall"],
            "recall_0_5_test": test_prf["recall"],
            "recall_0_5_pp": pp_delta(test_prf["recall"], val_prf["recall"]),
            "precision_0_5_pp": pp_delta(test_prf["precision"], val_prf["precision"]),
            "f1_0_5_pp": pp_delta(test_prf["f1"], val_prf["f1"]),
        }
    report = {
        "test_set_used": True,
        "protocol_sha256": protocol_sha,
        "verification": {"artifacts": pre, "leakage": leak},
        "device_for_dump": str(device),
        "primary_detector_unchanged": "resnet50_fpn",
        "no_post_test_tuning": True,
        "models": results,
        "val_to_test": comparison,
        "score_bands": protocol["score_bands"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    RESULTS.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"verification_ok": True, "protocol_sha256": protocol_sha, "comparison": comparison, "resnet_prf": results["resnet50_fpn"]["prf_primary_0_5"], "mobile_prf": results["mobilenet_v3_large_fpn"]["prf_primary_0_5"]}, indent=2))
    print("wrote", RESULTS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
