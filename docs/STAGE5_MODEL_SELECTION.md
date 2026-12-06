# Stage 5.1 — model selection

Date: 2 December 2026. No architecture weights were downloaded. COCO and YOLO metrics below are the publishers’ figures on **their** benchmarks, not SwachhaSetu results. They are not TACO scores and not Bengaluru scores.

Problem: advisory litter **object detection** (`STAGE5_VISION_RESEARCH.md`). Data: license-filtered official TACO, TACO-1 primary (`STAGE5_DATASET_COMPARISON.md`). Hardware: MacBook Air (Mac16,12), Apple M4, 10 cores (4 performance + 6 efficiency), 16 GB unified memory, macOS 27.2.1, Python 3.11.9. Stage 5.2 installed **torch 2.15.0** and **torchvision 0.29.2** in `ml/.venv` only. After the eligible TACO download, about **40.5 GiB** were free.

## 1. Recommendation

| Role | Architecture | Why |
| --- | --- | --- |
| **Accuracy reference** | torchvision `fasterrcnn_resnet50_fpn`, COCO_V1 initialization, then fine-tune the head (and later unfreeze upper backbone) on TACO-1 | Same two-stage family as the TACO paper’s Mask R-CNN experiments, minus the mask head. BSD-licensed library. Official COCO checkpoint documented at 41,755,286 parameters, 134.38 GFLOPS (800×800 reference), 159.7 MB. Reproducible without AGPL. |
| **Lightweight candidate** | torchvision `fasterrcnn_mobilenet_v3_large_fpn`, COCO_V1 initialization, same TACO-1 protocol | Same detection API, lighter: 19,386,354 parameters, 4.49 GFLOPS, 74.2 MB, COCO-val2017 box mAP 32.8 (publisher). Intended to fit 16 GB unified memory and CPU inference more easily than ResNet-50-FPN. Still BSD library code. **Not described as improved until a TACO-1 experiment shows it.** |
| **Deferred, not default** | Ultralytics YOLOv8n (`yolov8n.pt`) | Strong speed/size (publisher: 3.2 M params, 8.7 GFLOPs, 640 input, COCO mAP50–95 37.3, ~6.2–6.53 MB checkpoint) but **AGPL-3.0** on code and trained/fine-tuned models, with Ultralytics guidance that network use of a derivative requires opening the **entire** project or buying an Enterprise license. SwachhaSetu is an academic prototype, not a product license purchase. Using YOLOv8 inside FastAPI would constrain repository licensing. **Do not install ultralytics unless the user explicitly accepts AGPL for the whole application.** |

The lightweight candidate is not chosen because YOLO is popular. It is the lightest **same-task, same-license-family** detector torchvision documents with COCO pretraining and a FastAPI-friendly `eval()` API. Whether it is better than the ResNet-50 FPN reference on TACO-1 is an experimental question for Stage 5.3.

If MobileNet FPN cannot train without out-of-memory on this Air, fall back to `ssdlite320_mobilenet_v3_large` (3,440,060 parameters, 0.58 GFLOPS, 13.4 MB, COCO-val2017 box mAP 21.3). That fallback is expected to be weaker on small litter (TACO paper notes many cigarettes under 64×64 pixels). Record it as a hardware concession, not as a scientific upgrade.

## 2. Architecture comparison

| Family | Task | Pretrained weights | License (as read) | Size (publisher) | Training load (qualitative) | Apple Silicon / MPS | CPU inference | FastAPI | Deployment | Reproducibility |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Faster R-CNN ResNet-50 FPN (torchvision) | Detection | COCO_V1 yes; ImageNet backbone yes | Library: BSD-3-Clause (torchvision). Weight files: torchvision documents a pretrained-model notice; **do not assume BSD covers every `.pth`**. Cite the weight enum and URL in the training report | 41.8 M params, 159.7 MB, 134.38 GFLOPS | Highest of the torchvision options; 16 GB unified is tight at large `min_size` | Dummy NMS, RoI Align, and one train step **passed on MPS and CPU** in Stage 5.2 (`environment_verification.json`). Full TACO epochs are unmeasured | Required to work | Native `model(images)` list-of-dicts | CPU path matches Stage 8 note (training off the server) | Official constructors, frozen splits, seeds |
| Faster R-CNN MobileNetV3-Large FPN | Detection | COCO_V1 yes | Same as above | 19.4 M params, 74.2 MB, 4.49 GFLOPS; COCO box mAP 32.8 | Moderate | Same dummy MPS/CPU pass | Feasible target | Same API as ResNet-50 FPN | Candidate for later inference if results support it | Same |
| SSDLite320 MobileNetV3-Large | Detection | COCO_V1 yes | Same | 3.44 M params, 13.4 MB, 0.58 GFLOPS; COCO box mAP 21.3 | Lowest torchvision detector | Same | Fast | Same | Only if FPN OOMs | 320 input may miss small litter |
| Mask R-CNN ResNet-50 FPN | Instance segmentation | COCO yes | Same family | Heavier than Faster R-CNN (mask head). Exact mask checkpoint size **not re-copied here** | Unsuitable as first run on 16 GB Air | Same | Slow | Possible but unused | Deferred with segmentation | TACO paper used Mask R-CNN; we drop masks to save compute |
| YOLOv8n detect | Detection | COCO `yolov8n.pt` | **AGPL-3.0** (GitHub LICENSE; Ultralytics license FAQ) | ~6.2 MB (v8.0.4 release asset); Hugging Face copy 6.53 MB (6,534,387 bytes); 3.2 M params, 8.7 GFLOPs; COCO mAP50–95 37.3; CPU ONNX 80.4 ms (publisher table, not this Mac) | Designed for small GPUs; still not measured here | Ultralytics supports MPS in recent builds — **unverified on this Mac** | Publisher CPU ONNX figure is not a local measurement | Would pull `ultralytics` into the API image | AGPL network clause | High engineering convenience, **license conflict** |
| YOLOv8n-seg | Segmentation | `yolov8n-seg.pt` 6.7 MB (v8.0.4 asset list) | AGPL-3.0 | Small checkpoint, still mask training | Deferred | Same | Same | Same | Same AGPL issue | Not essential |
| YOLOv8n-cls / EfficientNet / MobileNet classifiers | Classification | ImageNet / COCO-cls | torchvision classifiers BSD library; EfficientNet/MobileNet papers Apache/BSD vary by implementation | Small | Easy | Same | Easy | Easy | **Wrong task** | Would report accuracy, which is not a detection metric |
| External vision APIs | Black-box labels | Vendor | Paid / ToS | n/a | n/a | n/a | n/a | Forbidden as a substitute (`PROJECT_SPECIFICATION.md`) | Out of scope | Not reproducible for this thesis |

Torchvision detection APIs are documented as **Beta** (backward compatibility not guaranteed). Pin `torch` and `torchvision` versions in Stage 5.2.

## 3. Why alternatives were rejected

**Ultralytics YOLOv8/11/12 as the essential model.** Popularity and nano size are not enough. AGPL-3.0 plus the vendor FAQ that fine-tuned weights and the surrounding application may need to be published is a legal coupling this academic prototype has not accepted. An Enterprise license is a paid service and is out of scope.

**Training from scratch without COCO/ImageNet.** TACO is about 1,500 images (paper). From-scratch detection on that scale is not a realistic M4-Air plan.

**EfficientNet / MobileNet as the essential model.** They are classifiers unless wrapped in a detection head. Image-level accuracy cannot replace mAP on boxes.

**Full Mask R-CNN or YOLOv8-seg first.** Segmentation is supported by TACO polygons but is heavier, and boxes already answer the operational question. Revisit after the detector report.

**Aerial or transformer detectors (RT-DETR, large ViT).** Unverified on this 16 GB Air; not needed for a TACO-1 baseline.

**Cloud AutoML / paid vision APIs.** Explicitly out of scope. They are not a local, auditable, versioned weight file.

## 4. Transfer learning protocol (design)

1. Load COCO detection weights.
2. Replace the box predictor (and, if used, the RPN classifier) so `num_classes` is 2 for TACO-1 (`background` + `litter`), or 11 for TACO-10 (`background` + 10), matching torchvision’s including-background convention.
3. Freeze the backbone for a first run. Train the heads.
4. If validation mAP is still rising and memory allows, unfreeze the last backbone stages (`trainable_backbone_layers` 3 as torchvision default, then 6 only if memory allows).
5. Do not claim COCO mAP as a TACO result.

Input resolution: start with torchvision’s default min/max size for the chosen constructor (MobileNet FPN is a high-resolution detector; SSDLite is 320). Reducing `min_size` is a memory knob, not a quality claim. Record the exact transform in the run config.

## 5. FastAPI integration constraints (later)

- Load weights from a gitignored `models/` path; store SHA-256 in the prediction row.
- `torch.inference_mode()`, batch size 1 for a single complaint photo.
- Prefer CPU for the demonstration path so MPS/CPU mismatch cannot silently change boxes. Optional MPS if a golden-image test matches.
- Time out inference; on failure write `inference_failed`, do not change complaint status.
- Never import ultralytics in the API unless D22 is reversed in the decision log.

## 6. Research reproducibility

Pin:

- Python 3.11.x
- `torch` / `torchvision` versions once installed
- CUDA unused (no NVIDIA GPU on this Air)
- `seed`, `cudnn` n/a, MPS deterministic flags still **unverified** for bit-exact replay — document actual flags in Stage 5.3
- frozen `train_ids.json`, `val_ids.json`, `test_ids.json`
- license-filter report
- command line and git commit of the training script (when that script exists)

Do not publish a weight file until the training-image license list exists (`DATASET_AUDIT.md`).

Stage 5.3–5.8: ResNet-50 FPN is the advisory detector. Val mAP50–95 **0.4021**, test **0.3901**; val recall @ 0.5 **0.637**, test **0.608**. MobileNet remains comparative only. Local API: `STAGE5_FASTAPI_INTEGRATION.md`. UI: `STAGE5_FRONTEND_AND_E2E.md`. Do not start Stage 6 until authorized.
