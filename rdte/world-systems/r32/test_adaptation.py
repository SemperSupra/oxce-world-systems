#!/usr/bin/env python3
"""Unit tests for R32 adaptation, discovery-to-production, and institutional diffusion."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import adaptation as a  # noqa: E402


class TestR32Adaptation(unittest.TestCase):
    def test_a1_phenotype_mismatch_and_adapt(self):
        col = {"id": "A", "fit": 0.4}
        self.assertEqual(a.hazard_mortality_multiplier(col["fit"]), 2.5)
        ev = a.apply_adaptation(col, "rad-shield-gene", 1.0, "genetic", 2420.0)
        self.assertEqual(ev["type"], "ADAPT")
        self.assertEqual(col["fit"], 1.0)
        self.assertEqual(a.hazard_mortality_multiplier(col["fit"]), 1.0)

    def test_a2_discovery_before_production_gate(self):
        col = {"id": "MARS", "population": 600000.0, "K": 1000000.0, "industry_stock": 100.0, "tech": {"isru-propellant"}}
        with self.assertRaises(a.PipelineGateError):
            a.bring_production_online(col, "isru-propellant", 1.0, 2040.0)
        d_ev = a.record_discovery(col, "isru-propellant", "resource", 2038.0)
        self.assertEqual(d_ev["type"], "DISCOVER")
        p_ev = a.bring_production_online(col, "isru-propellant", 1.0, 2040.0)
        self.assertEqual(p_ev["type"], "PRODUCTION_ONLINE")

    def test_a3_institutional_diffusion_throttle(self):
        m_fed, ev_fed = a.institutional_diffusion_step("SOL", "A", "fusion-torch", 2450.0, economic_posture="federated")
        self.assertEqual(m_fed, 1.0)
        self.assertEqual(ev_fed["type"], "TECH_SEND")
        m_aut, ev_aut = a.institutional_diffusion_step("SOL", "A", "fusion-torch", 2450.0, economic_posture="autarky")
        self.assertEqual(m_aut, 0.0)
        self.assertEqual(ev_aut["type"], "REFUSE")
        self.assertEqual(ev_aut["reason"], "export-control")


if __name__ == "__main__":
    unittest.main()
