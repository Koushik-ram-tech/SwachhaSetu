from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_ROOT = REPO_ROOT / "ml"
MANIFESTS = ML_ROOT / "manifests"
MANIFESTS_V2 = MANIFESTS / "v2"
MANIFESTS_STAGE52 = MANIFESTS / "historical_stage52"
DATA_RAW = REPO_ROOT / "data" / "raw" / "taco"
UPSTREAM = DATA_RAW / "upstream"
OFFICIAL_ANN = UPSTREAM / "data" / "annotations.json"
UNOFFICIAL_ANN = UPSTREAM / "data" / "annotations_unofficial.json"
IMAGES_DIR = DATA_RAW / "images"
CACHE = REPO_ROOT / "data" / "cache" / "stage5"
VIS_DIR = CACHE / "visualizations"
MIN_FREE_GIB = 15.0
SPLIT_SEED = 42
DHASH_HAMMING_MAX = 8
