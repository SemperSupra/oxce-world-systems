#!/usr/bin/env python3
"""Unit tests for the R23 Python oracle (mirrors cmd/expansion tests)."""
import json, math, unittest
from pathlib import Path
from oracle import compute, failure_u, travel_time

HERE = Path(__file__).resolve().parent
PROFS = json.loads((HERE / "profiles.json").read_text())
GEOM = json.loads((HERE.parent / "r16" / "fixtures" / "geometry.json").read_text())

def prof(pid):
    return next(p for p in PROFS["propulsion_profiles"] if p["id"] == pid)

def ref_input(**kw):
    sc = {"geometry": GEOM, "branching": True, "max_leg_ly": 11, "speed_c": 2,
          "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
          "end_year": 2470, "propulsion_profile": "legacy-ftl",
          "payload_profile": "legacy-unspecified", "breakthroughs": [],
          "failure_rate_per_year": 0}
    sc.update(kw)
    return sc

class TestR23Oracle(unittest.TestCase):
    def test_worked_examples(self):
        self.assertAlmostEqual(travel_time(11, prof("fusion-torch"), 0.05, 2)[0], 224.75, delta=0.011)
        tot, crew, has = travel_time(25, prof("one-g-flip"), 0.5, 2)
        self.assertAlmostEqual(tot, 50.519, delta=0.011)
        self.assertTrue(has)
        self.assertAlmostEqual(crew, 43.846, delta=0.002)
        tot, crew, _ = travel_time(11, prof("relativistic-cruise"), 0.8, 2)
        self.assertAlmostEqual(tot, 16.979, delta=0.011)
        self.assertAlmostEqual(crew, 12.116, delta=0.002)
        self.assertEqual(travel_time(11, prof("legacy-ftl"), 2, 2)[0], 5.5)
        self.assertAlmostEqual(travel_time(11, prof("chem-ion"), 0.0001, 2)[0], 110000.0, delta=0.011)

    def test_failure_draw_vector(self):
        self.assertAlmostEqual(failure_u(0, "SOL", "A", 2400.0), 0.9620100436082238, delta=1e-15)
        self.assertAlmostEqual(failure_u(0, "SOL", "X", 2400.0), 0.30953743663220135, delta=1e-15)

    def test_acceptance_reference_cell(self):
        want = json.loads((HERE / "testdata" / "reference_r18.json").read_text())
        got = compute(ref_input(), PROFS)
        self.assertEqual(got, want)
        self.assertEqual(got["settled"], 6)
        g = next(c for c in got["colonies"] if c["id"] == "G")
        self.assertEqual(g["arrived"], 2445.5)

    def test_zero_range(self):
        self.assertEqual(compute(ref_input(max_leg_ly=0), PROFS)["settled"], 0)

    def test_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "INCOMPATIBLE"):
            compute(ref_input(propulsion_profile="chem-ion", payload_profile="generation", speed_c=0), PROFS)
        with self.assertRaisesRegex(ValueError, "NOT_VIABLE"):
            compute(ref_input(propulsion_profile="fusion-torch", payload_profile="seed", speed_c=0), PROFS)
        with self.assertRaisesRegex(ValueError, "NOT_RUN in slice 1"):
            compute(ref_input(payload_profile="meme"), PROFS)
        with self.assertRaisesRegex(ValueError, "NOT_RUN in slice 1"):
            compute(ref_input(tech_mode="emergent"), PROFS)

    def test_expiry_events(self):
        out = compute(ref_input(payload_profile="generation", settlement_lifetime_years=25), PROFS)
        self.assertEqual(out["settled"], 6)
        expiries = [e for e in out["events"] if e["type"] == "EXPIRE"]
        self.assertEqual(len(expiries), 8)
        self.assertEqual(expiries[0]["colony"], "SOL")
        self.assertEqual(expiries[0]["at"], 2425)
        # re-settlement: SOL is re-founded by A and reaches generation 3
        self.assertEqual(max(c["generation"] for c in out["colonies"] if c["id"] == "SOL"), 3)

    def test_zero_g_context_multiplier(self):
        geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
            {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
            {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 20}]}
        base = {"geometry": geom, "branching": True, "max_leg_ly": 25,
                "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
                "end_year": 2900, "propulsion_profile": "fusion-torch",
                "payload_profile": "generation", "breakthroughs": []}
        no_ag = compute(base, PROFS)
        self.assertEqual(no_ag["settled"], 0)
        self.assertEqual(no_ag["events"][0]["type"], "SHIP_LOST")
        ag = compute(dict(base, breakthroughs=["artificial-gravity"]), PROFS)
        self.assertEqual(ag["settled"], 1)

if __name__ == "__main__":
    unittest.main()
