#!/usr/bin/env python3
"""Unit tests for the R23 Python oracle (mirrors cmd/expansion tests)."""
import json, math, unittest
from pathlib import Path
from oracle import compute, failure_u, jitter_u, travel_time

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
        with self.assertRaisesRegex(ValueError, "NOT_RUN"):
            compute(ref_input(payload_profile="meme"), PROFS)
        with self.assertRaisesRegex(ValueError, "unknown tech_mode"):
            compute(ref_input(tech_mode="warp"), PROFS)
        with self.assertRaisesRegex(ValueError, "scheduled_unlocks require"):
            compute(ref_input(tech_mode="emergent",
                              scheduled_unlocks=[{"node": "hibernation-torpor", "year": 2401, "scope": "origin"}]), PROFS)
        with self.assertRaisesRegex(ValueError, "scheduled_unlocks require"):
            compute(ref_input(scheduled_unlocks=[{"node": "hibernation-torpor", "year": 2401, "scope": "origin"}]), PROFS)
        with self.assertRaisesRegex(ValueError, "mutually exclusive"):
            compute(ref_input(tech_mode="emergent", breakthroughs=["longevity", "mind-uploading"]), PROFS)
        with self.assertRaisesRegex(ValueError, "disabled tier"):
            compute(ref_input(tech_mode="scheduled", tech_tiers_enabled=["T1"],
                              scheduled_unlocks=[{"node": "genome-vault-synthesis", "year": 2401, "scope": "origin"}]), PROFS)
        with self.assertRaisesRegex(ValueError, "nonexistent colony"):
            compute(ref_input(tech_mode="scheduled",
                              scheduled_unlocks=[{"node": "hibernation-torpor", "year": 2401, "scope": "colony:NOPE"}]), PROFS)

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

def tech_input(**kw):
    sc = ref_input(payload_profile="generation")
    sc.update(kw)
    return sc

def find_unlock(out, colony, node, cause):
    for e in out["events"]:
        if e["type"] == "TECH_UNLOCK" and e["colony"] == colony and e["node"] == node and e["cause"] == cause:
            return e
    return None

class TestR23TechTree(unittest.TestCase):
    def test_jitter_vector(self):
        self.assertAlmostEqual(jitter_u(0, "SOL", "hibernation-torpor"), 0.3886864583322547, delta=1e-15)
        self.assertAlmostEqual(jitter_u(7, "A", "genome-vault-synthesis"), 0.5283379445967216, delta=1e-15)

    def test_emergent_unlock_timing(self):
        out = compute(tech_input(tech_mode="emergent", tech_tiers_enabled=["T1"], research_rate=10), PROFS)
        ev = find_unlock(out, "SOL", "hibernation-torpor", "emergent")
        self.assertIsNotNone(ev)
        self.assertEqual(ev["at"], 2410)
        self.assertIsNotNone(find_unlock(out, "SOL", "closed-loop-ecosystem", "emergent"))
        out = compute(tech_input(tech_mode="emergent", tech_tiers_enabled=["T1"], research_rate=9), PROFS)
        self.assertEqual(find_unlock(out, "SOL", "hibernation-torpor", "emergent")["at"], 2420)
        out = compute(tech_input(tech_mode="emergent", tech_tiers_enabled=["T1"], research_rate=9,
                                 tech_jitter=True), PROFS)
        self.assertEqual(find_unlock(out, "SOL", "hibernation-torpor", "emergent")["at"], 2410)

    def test_scheduled_diffusion_and_void(self):
        out = compute(tech_input(tech_mode="scheduled",
                                 scheduled_unlocks=[{"node": "genome-vault-synthesis", "year": 2401, "scope": "origin"}]), PROFS)
        self.assertEqual(find_unlock(out, "SOL", "genome-vault-synthesis", "scheduled")["at"], 2401)
        recv = next(e for e in out["events"] if e["type"] == "TECH_RECEIVE" and e["from"] == "SOL"
                    and e["to"] == "A" and e["node"] == "genome-vault-synthesis")
        self.assertEqual(recv["arrive"], 2411)
        self.assertEqual(find_unlock(out, "A", "genome-vault-synthesis", "transfer")["at"], 2420)
        out = compute(tech_input(tech_mode="scheduled",
                                 scheduled_unlocks=[{"node": "longevity", "year": 2401, "scope": "origin"},
                                                    {"node": "mind-uploading", "year": 2402, "scope": "origin"}]), PROFS)
        self.assertIn("SCHEDULED_VOID mind-uploading year=2402.000000 scope=origin", out["warnings"])
        self.assertIsNone(find_unlock(out, "SOL", "mind-uploading", "scheduled"))

    def test_tech_loss_on_expire(self):
        out = compute(tech_input(tech_mode="scheduled", settlement_lifetime_years=25,
                                 scheduled_unlocks=[{"node": "hibernation-torpor", "year": 2401, "scope": "origin"}]), PROFS)
        sol1 = next(c for c in out["colonies"] if c["id"] == "SOL" and c["generation"] == 1)
        self.assertEqual(sol1["tech_unlocked"], [])
        self.assertIsNotNone(find_unlock(out, "A", "hibernation-torpor", "inheritance") or
                             next((e for e in out["events"] if e["type"] == "TECH_UNLOCK"
                                   and e["cause"] == "inheritance" and e["node"] == "hibernation-torpor"), None))

CIV = json.loads((HERE / "civ.json").read_text())

class TestR25Civ(unittest.TestCase):
    def test_civ_off_equivalence(self):
        # PINS section 9: civ_mode omitted == "off" (same path), and the
        # R18 acceptance cell still passes under both (also covered by
        # TestR23Oracle.test_acceptance_reference_cell).
        self.assertEqual(compute(ref_input(), PROFS),
                         compute(ref_input(civ_mode="off"), PROFS))
        out = compute(ref_input(civ_mode="off", payload_profile="generation",
                                settlement_lifetime_years=25), PROFS, CIV)
        self.assertEqual(out["schema"], "public.world-systems.expansion.r23.v1")
        for e in out["events"]:
            if e["type"] == "EXPIRE":
                self.assertNotIn("cause", e)
        for c in out["colonies"]:
            self.assertNotIn("population", c)
            self.assertNotIn("stocks", c)

    def test_drift_founding_formula(self):
        # PINS section 9 drift unit check: legacy speed 2, dist 10 ->
        # tt 5, I_leg = min(1, (10 + 5) / 10) = 1, D = 0.002 * 1 * 5 = 0.01.
        geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
            {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
            {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 10}]}
        sc = {"geometry": geom, "branching": True, "max_leg_ly": 11, "speed_c": 2,
              "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
              "end_year": 2410, "propulsion_profile": "legacy-ftl",
              "payload_profile": "generation", "breakthroughs": [],
              "failure_rate_per_year": 0, "civ_mode": "full"}
        out = compute(sc, PROFS, CIV)
        self.assertEqual(out["schema"], "public.world-systems.expansion.r25.v1")
        self.assertEqual(out["settled"], 1)
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["drift"], 0.01)
        settle = next(e for e in out["events"] if e["type"] == "SETTLE")
        self.assertEqual(settle["arrive"] - settle["depart"], 5.0)

    def test_civ_cascade(self):
        # PINS section 9: constructed hub-and-spoke (central topology,
        # legacy-ftl speed 2, generation payload, spokes' life-support
        # local fraction overridden to 0.6, hub lifetime override).
        geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
            {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
            {"id": "A", "ra_deg": 0, "dec_deg": 0, "distance_ly": 10},
            {"id": "B", "ra_deg": 180, "dec_deg": 0, "distance_ly": 10}]}
        sc = {"geometry": geom, "branching": False, "max_leg_ly": 11, "speed_c": 2,
              "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
              "end_year": 2600, "propulsion_profile": "legacy-ftl",
              "payload_profile": "generation", "breakthroughs": [],
              "failure_rate_per_year": 0, "civ_mode": "resources",
              "civ": {"sites": {"SOL": {"lifetime_years": 20},
                                "A": {"local_fractions": {"life-support": 0.6}},
                                "B": {"local_fractions": {"life-support": 0.6}}}}}
        out = compute(sc, PROFS, CIV)
        self.assertEqual(out["settled"], 2)
        hub_expire = next(e for e in out["events"]
                          if e["type"] == "EXPIRE" and e["colony"] == "SOL")
        self.assertEqual(hub_expire["cause"], "lifetime")
        depended_on_hub = {e["colony"] for e in out["events"]
                           if e["type"] == "DEPEND" and e["supplier"] == "SOL"
                           and e["resource"] == "life-support"}
        self.assertEqual(depended_on_hub, {"A", "B"})
        supplier_loss = [e for e in out["events"]
                         if e["type"] == "EXPIRE" and e.get("cause") == "supplier-loss"]
        self.assertTrue(supplier_loss)
        for e in supplier_loss:
            self.assertIn(e["colony"], depended_on_hub)
