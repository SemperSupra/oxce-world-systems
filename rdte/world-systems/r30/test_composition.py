#!/usr/bin/env python3
"""Unit tests for R30 Sol-Civ composition & versioned handoff."""
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import composition as c  # noqa: E402


class TestR30Composition(unittest.TestCase):
    def test_europa_excluded_and_mars_mapped(self):
        eur = c.map_sol_body("europa")
        self.assertEqual(eur["capacity_class"], "none")
        self.assertEqual(eur["K"], 0.0)
        mars = c.map_sol_body("mars")
        self.assertEqual(mars["capacity_class"], "substantial")
        self.assertEqual(mars["local_fractions"]["life-support"], 1.0)

    def test_handoff_round_trip_and_conservation_error(self):
        sol_ledger = {
            "events": [{"type": "SETTLE", "colony": "mars", "at": 2038.5}],
            "colonies": [
                {"id": "earth", "population": 1000000.0, "tech": ["isru-propellant"]},
                {"id": "mars", "population": 5000.0, "tech": ["isru-propellant"]},
                {"id": "europa", "population": 100.0, "tech": []},  # excluded K=0
            ],
            "polities": [{"id": "pol:earth"}],
        }
        snap = c.export_handoff(sol_ledger, source_head="test-sha", handoff_year=2400.0)
        imported = c.import_handoff(snap)
        self.assertEqual(imported["handoff_digest"], snap["handoff_digest"])
        self.assertEqual(len(imported["colonies"]), 2)

        bad = copy.deepcopy(snap)
        bad["colonies"][1]["population"] += 1.0
        with self.assertRaises(c.HandoffConservationError):
            c.import_handoff(bad)

    def test_c2_autarky_export_control_blocks_supply(self):
        sc = {"start_year": 2025, "end_year": 2400, "propulsion_profile": "fusion-torch", "tier": "t123"}
        out = c.compose_sol_civ(sc, composition_mode="full", postures={"earth": "autarky"}, hub_lifetime_years=None)
        refs = [e for e in out["events"] if e["type"] == "REFUSE" and e.get("reason") == "export-control"]
        deps_lost = [e for e in out["events"] if e["type"] == "DEPEND_LOST" and e.get("cause") == "export-control"]
        self.assertGreaterEqual(len(refs), 1)
        self.assertEqual(len(refs), len(deps_lost))


if __name__ == "__main__":
    unittest.main()
