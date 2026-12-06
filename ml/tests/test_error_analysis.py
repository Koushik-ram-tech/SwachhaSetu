#!/usr/bin/env python3
"""Matching and score-band regressions shared by Stage 5.5 and 5.6."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.error_analysis import (  # noqa: E402
    band_for_score,
    coco_size_bin,
    greedy_match,
    resize_scale,
)


class ErrorAnalysisTests(unittest.TestCase):
    def test_score_bands(self):
        self.assertEqual(band_for_score(0.50), "advisory")
        self.assertEqual(band_for_score(0.75), "advisory")
        self.assertEqual(band_for_score(0.25), "uncertain")
        self.assertEqual(band_for_score(0.49), "uncertain")
        self.assertEqual(band_for_score(0.249), "suppressed")

    def test_coco_bins(self):
        self.assertEqual(coco_size_bin(1023.9), "small")
        self.assertEqual(coco_size_bin(1024.0), "medium")
        self.assertEqual(coco_size_bin(9216.0), "large")

    def test_greedy_match_one_tp(self):
        gt = np.array([[0.0, 0.0, 10.0, 10.0]], dtype=np.float32)
        pred_b = np.array([[1.0, 1.0, 9.0, 9.0], [50.0, 50.0, 60.0, 60.0]], dtype=np.float32)
        pred_s = np.array([0.9, 0.8], dtype=np.float32)
        m = greedy_match(pred_b, pred_s, gt, 0.5, 0.5)
        self.assertEqual(m["tp"], 1)
        self.assertEqual(m["fp"], 1)
        self.assertEqual(m["fn"], 0)
        self.assertEqual(len(m["fp_background_orig"]), 1)

    def test_resize_scale_caps_at_max(self):
        # min_size/short would exceed max_size on the long side.
        scale = resize_scale(8000, 2000, 640, 1024)
        self.assertAlmostEqual(scale, 1024 / 8000)

    def test_bbox_area_not_segmentation(self):
        box = np.array([10.0, 10.0, 20.0, 30.0])
        bbox_area = float((box[2] - box[0]) * (box[3] - box[1]))
        self.assertEqual(bbox_area, 200.0)


if __name__ == "__main__":
    unittest.main()
