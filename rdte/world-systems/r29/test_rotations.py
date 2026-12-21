#!/usr/bin/env python3
"""Unit tests for R29 iterative feasibility rotations and 6-class diagnostics."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import rotations as rot  # noqa: E402


class TestR29Rotations(unittest.TestCase):
    def test_six_diagnostic_classes_mapped(self):
        self.assertEqual(
            rot.classify_rotation_outcome({}, spec_error="cycle")["diagnostic_class"],
            "target-contradiction",
        )
        self.assertEqual(
            rot.classify_rotation_outcome({"verdict": "UNDECIDED", "reason": "vocabulary-pending"})["diagnostic_class"],
            "missing-mechanism-vocabulary",
        )
        self.assertEqual(
            rot.classify_rotation_outcome({"verdict": "UNDECIDED", "reason": "parity-halt"})["diagnostic_class"],
            "fixture-implementation-defect",
        )
        self.assertEqual(
            rot.classify_rotation_outcome({"verdict": "UNDECIDED", "reason": "budget-boundary"})["diagnostic_class"],
            "search-exhaustion",
        )
        self.assertEqual(
            rot.classify_rotation_outcome({"verdict": "FEASIBLE-WITH-BREAKTHROUGHS", "reason": None})["diagnostic_class"],
            "calibration-evidence-gap",
        )
        self.assertEqual(
            rot.classify_rotation_outcome({"verdict": "INFEASIBLE-IN-SPACE", "reason": None, "gaps": [{"class": "physics-geometry", "signature": "sig"}]})["diagnostic_class"],
            "binding-modeled-law",
        )


if __name__ == "__main__":
    unittest.main()
