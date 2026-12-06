#!/usr/bin/env python3
"""Regression tests: Stage 5.5 must refuse the frozen test COCO path."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from swachhasetu_vision.split_guard import (  # noqa: E402
    SplitGuardError,
    TEST_MANIFEST_NAME,
    command_line_forbids_test,
    ensure_not_test_manifest,
    ensure_test_manifest,
)


class SplitGuardTests(unittest.TestCase):
    def test_val_path_accepted(self):
        path = ensure_not_test_manifest(ROOT / "ml/manifests/v2/taco1_val.json")
        self.assertEqual(path.name, "taco1_val.json")

    def test_test_path_rejected_for_validation(self):
        with self.assertRaises(SplitGuardError) as ctx:
            ensure_not_test_manifest(ROOT / "ml/manifests/v2" / TEST_MANIFEST_NAME, role="validation")
        self.assertIn(TEST_MANIFEST_NAME, str(ctx.exception))

    def test_stage56_requires_test_name(self):
        with self.assertRaises(SplitGuardError):
            ensure_test_manifest(ROOT / "ml/manifests/v2/taco1_val.json")
        path = ensure_test_manifest(ROOT / "ml/manifests/v2" / TEST_MANIFEST_NAME)
        self.assertEqual(path.name, TEST_MANIFEST_NAME)

    def test_argv_with_test_manifest_rejected(self):
        with self.assertRaises(SplitGuardError):
            command_line_forbids_test(["stage55_val_analysis.py", "ml/manifests/v2/taco1_test.json"])

    def test_argv_without_test_manifest_ok(self):
        command_line_forbids_test(["stage55_val_analysis.py", "--device", "cpu"])

    def test_ineffective_false_and_guard_is_real(self):
        # The Stage 5.5 bug was `if False` in a generator. This test fails if
        # ensure_not_test_manifest is a no-op.
        blocked = False
        try:
            ensure_not_test_manifest("taco1_test.json")
        except SplitGuardError:
            blocked = True
        self.assertTrue(blocked)


class CrossSplitNearDuplicateTests(unittest.TestCase):
    """Synthetic fixtures only. Does not read taco1_test.json or TACO JPEGs."""

    def test_same_split_pairs_ok(self):
        from swachhasetu_vision.split_guard import abort_if_cross_split_near_duplicates

        leaking = abort_if_cross_split_near_duplicates(
            [{"a": 1, "b": 2, "hamming": 3}],
            {1: "train", 2: "train", 3: "val", 4: "test"},
        )
        self.assertEqual(leaking, [])

    def test_cross_split_pair_aborts(self):
        from swachhasetu_vision.split_guard import abort_if_cross_split_near_duplicates

        with self.assertRaises(SplitGuardError) as ctx:
            abort_if_cross_split_near_duplicates(
                [{"a": 10, "b": 20, "hamming": 4}],
                {10: "train", 20: "test"},
            )
        self.assertIn("cross-split near-duplicates", str(ctx.exception))

    def test_missing_split_membership_is_not_a_cross_pair(self):
        from swachhasetu_vision.split_guard import abort_if_cross_split_near_duplicates

        leaking = abort_if_cross_split_near_duplicates(
            [{"a": 1, "b": 99, "hamming": 1}],
            {1: "val"},
        )
        self.assertEqual(leaking, [])


if __name__ == "__main__":
    unittest.main()
