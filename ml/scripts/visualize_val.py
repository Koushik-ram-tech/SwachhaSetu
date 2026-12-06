#!/usr/bin/env python3
"""Validation prediction overlays. Photographs stay gitignored. Does not use the test set."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch
from PIL import ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.dataset import TacoLitterDetection  # noqa: E402
from swachhasetu_vision.detectors import RESNET50, build_detector  # noqa: E402
from swachhasetu_vision.images import open_taco_rgb  # noqa: E402
from swachhasetu_vision.metrics import greedy_prf  # noqa: E402
from swachhasetu_vision.paths import IMAGES_DIR, MANIFESTS_V2  # noqa: E402
from swachhasetu_vision.transforms import EvalTransform  # noqa: E402


def draw(path: Path, gt, pred, dest: Path, title: str) -> None:
    image = open_taco_rgb(path)
    canvas = ImageDraw.Draw(image)
    for box in gt:
        x1, y1, x2, y2 = box
        canvas.rectangle([x1, y1, x2, y2], outline=(0, 180, 0), width=max(2, image.width // 400))
    for box, score in pred:
        x1, y1, x2, y2 = box
        canvas.rectangle([x1, y1, x2, y2], outline=(220, 30, 30), width=max(2, image.width // 400))
        canvas.text((x1, max(0, y1 - 14)), f"{score:.2f}", fill=(220, 30, 30))
    image.thumbnail((900, 900))
    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest)


def main() -> int:
    ckpt_path = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt")
    out = ckpt_path.parent / "val_overlays"
    device = torch.device("cpu")
    payload = torch.load(ckpt_path, map_location=device, weights_only=False)
    cfg = payload.get("config") or json.loads((ROOT / "ml/configs/baseline_resnet50.json").read_text())
    architecture = cfg.get("architecture", RESNET50)
    model, _ = build_detector(architecture, int(cfg.get("num_classes", 2)), int(cfg["min_size"]), int(cfg["max_size"]))
    model.load_state_dict(payload["model"])
    model.eval()
    ds = TacoLitterDetection(MANIFESTS_V2 / "taco1_val.json", IMAGES_DIR, transforms=EvalTransform())
    # documented mix: first, middle, last, most boxes, fewest boxes
    n_boxes = [(i, int(ds[i][1]["boxes"].shape[0])) for i in range(len(ds))]
    n_boxes.sort(key=lambda x: x[1])
    picks = {
        "fewest": n_boxes[0][0],
        "most": n_boxes[-1][0],
        "first": 0,
        "middle": len(ds) // 2,
        "last": len(ds) - 1,
    }
    scores_rows = []
    with torch.inference_mode():
        for index in range(len(ds)):
            image, target = ds[index]
            outp = model([image])[0]
            part = greedy_prf(outp["boxes"].cpu(), outp["scores"].cpu(), target["boxes"], 0.5, 0.5)
            scores_rows.append((index, part))
            if index in picks.values() or index == 0:
                pass
        success = [r for r in scores_rows if r[1]["fn"] == 0 and r[1]["tp"] > 0]
        missed = [r for r in scores_rows if r[1]["fn"] > 0 and r[1]["tp"] == 0]
        fp_heavy = sorted(scores_rows, key=lambda r: r[1]["fp"], reverse=True)
        if success:
            picks["success"] = max(success, key=lambda r: r[1]["tp"])[0]
        if missed:
            picks["missed"] = max(missed, key=lambda r: r[1]["fn"])[0]
        if fp_heavy and fp_heavy[0][1]["fp"] > 0:
            picks["false_positives"] = fp_heavy[0][0]
        written = {}
        for name, index in picks.items():
            image, target = ds[index]
            outp = model([image])[0]
            scores = outp["scores"].tolist()
            boxes = outp["boxes"].tolist()
            pred = [(b, s) for b, s in zip(boxes, scores) if s >= 0.5]
            info = ds.images[ds.ids[index]]
            dest = out / f"{name}_{ds.ids[index]}.jpg"
            draw(
                IMAGES_DIR / info["file_name"],
                target["boxes"].tolist(),
                pred,
                dest,
                name,
            )
            written[name] = {"index": index, "image_id": ds.ids[index], "prf": dict(scores_rows[index][1])}
    (out / "overlay_picks.json").write_text(json.dumps(written, indent=2) + "\n")
    print("wrote", out, "picks", {k: v["image_id"] for k, v in written.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
