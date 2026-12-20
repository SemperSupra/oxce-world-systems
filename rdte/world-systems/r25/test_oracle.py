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

PKG = "belief:aurora"
ROOTV = PKG + "@SOL"

def belief_input(civ_extra, **kw):
    geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
        {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
        {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 10}]}
    sc = {"geometry": geom, "branching": True, "max_leg_ly": 11, "speed_c": 2,
          "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
          "end_year": 2600, "propulsion_profile": "legacy-ftl",
          "payload_profile": "generation", "breakthroughs": [],
          "failure_rate_per_year": 0, "civ_mode": "full",
          "civ": dict(civ_extra)}
    sc.update(kw)
    return sc

class TestR25Belief(unittest.TestCase):
    def test_carriage_at_founding(self):
        # Carriage (default carriers): the daughter is founded holding
        # the root variant, the SETTLE event records it, and no
        # transmission traffic occurs (carriage pre-empts it).
        out = compute(belief_input({"drift_rate": 0, "belief_packages": [PKG]}), PROFS, CIV)
        self.assertEqual(out["settled"], 1)
        settle = next(e for e in out["events"] if e["type"] == "SETTLE")
        self.assertEqual(settle["belief"], {PKG: ROOTV})
        self.assertEqual([e for e in out["events"] if e["type"] == "TRANSMIT"], [])
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["belief"][PKG]["variant"], ROOTV)
        self.assertEqual(x["belief"][PKG]["issuer"], "SOL")
        self.assertEqual(x["belief"][PKG]["issuer_drift"], 0.0)

    def test_transmission_only_spread(self):
        # Carriage off: the daughter is founded empty, then adopts the
        # root variant by transmission (TRANSMIT/RECEIVE/ADOPT chain).
        out = compute(belief_input({"drift_rate": 0, "belief_packages": [PKG],
                                    "belief_carriers": ["transmission"]}), PROFS, CIV)
        kinds = [e["type"] for e in out["events"]]
        for want in ("TRANSMIT", "RECEIVE", "ADOPT"):
            self.assertIn(want, kinds)
        settle = next(e for e in out["events"] if e["type"] == "SETTLE")
        self.assertNotIn("belief", settle)
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["belief"][PKG]["variant"], ROOTV)

    def test_fork_and_belief_schism(self):
        # Fast drift: X's gap to the root issuer crosses belief_schism
        # (0.4); the variant forks and, SOL still holding the parent
        # variant, SCHISM fires with cause belief. SOL never forks.
        out = compute(belief_input({"drift_rate": 0.02, "belief_packages": [PKG]},
                                   end_year=2500), PROFS, CIV)
        forks = [e for e in out["events"] if e["type"] == "BELIEF_FORK"]
        # First fork at gap 0.4; the gap re-crosses 0.4 after the fork
        # resets it, producing the counted second fork (@X#2) — but
        # SCHISM still fires only once.
        self.assertEqual(len(forks), 2)
        self.assertEqual(forks[0]["colony"], "X")
        self.assertEqual(forks[0]["from_variant"], ROOTV)
        self.assertEqual(forks[0]["to_variant"], PKG + "@X")
        self.assertEqual(forks[1]["to_variant"], PKG + "@X#2")
        sch = [e for e in out["events"] if e["type"] == "SCHISM"]
        self.assertEqual(len(sch), 1)
        self.assertEqual(sch[0]["colony"], "X")
        self.assertEqual(sch[0]["cause"], "belief")
        sol = next(c for c in out["colonies"] if c["id"] == "SOL")
        self.assertEqual(sol["belief"][PKG]["variant"], ROOTV)

    def test_transplant_ceiling(self):
        # Transmission-only, fast drift: X is founded empty and drifts
        # to the clamp before the first signals arrive; adoption is
        # refused (REFUSE reason drift, once per pair) and the later
        # in-flight signals meet the section 4 transplant ceiling
        # (REJECTED gate retention-ceiling). X never holds a variant.
        geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
            {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
            {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 20}]}
        sc = {"geometry": geom, "branching": True, "max_leg_ly": 25, "speed_c": 2,
              "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
              "end_year": 2500, "propulsion_profile": "legacy-ftl",
              "payload_profile": "generation", "breakthroughs": [],
              "failure_rate_per_year": 0, "civ_mode": "full",
              "civ": {"drift_rate": 0.05, "belief_packages": [PKG],
                      "belief_carriers": ["transmission"]}}
        out = compute(sc, PROFS, CIV)
        self.assertEqual([e for e in out["events"] if e["type"] == "ADOPT"], [])
        gates = [e["gate"] for e in out["events"] if e["type"] == "REJECTED"]
        self.assertIn("retention-ceiling", gates)
        refusals = [e for e in out["events"]
                    if e["type"] == "REFUSE" and e.get("refused") == "adoption"]
        self.assertEqual(len(refusals), 1)
        self.assertEqual(refusals[0]["reason"], "drift")
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["belief"], {})

    def test_belief_validation(self):
        with self.assertRaisesRegex(ValueError, "require civ_mode full"):
            compute(belief_input({"belief_packages": [PKG]}, civ_mode="resources"), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid belief package id"):
            compute(belief_input({"belief_packages": ["meme:x"]}), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "no belief_packages in play"):
            compute(belief_input({"belief_carriers": ["transmission"]}), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "unknown belief carrier"):
            compute(belief_input({"belief_packages": [PKG],
                                  "belief_carriers": ["pigeon"]}), PROFS, CIV)

    def test_arm_d_shaped_integration(self):
        # The DOE Arm D drift-on shape: forks occur, belief-caused
        # schisms and secessions occur, adoption refusals occur, and
        # the origin's variant is never displaced.
        sc = {"geometry": GEOM, "branching": True, "maturation_years": 15,
              "launch_interval_years": 5, "max_leg_ly": 25, "start_year": 2400,
              "end_year": 3400, "propulsion_profile": "fusion-torch",
              "payload_profile": "generation", "tech_mode": "emergent",
              "tech_tiers_enabled": ["T1", "T2"], "civ_mode": "full",
              "civ": {"drift_rate": 0.002, "belief_packages": [PKG]}}
        out = compute(sc, PROFS, CIV)
        forks = [e for e in out["events"] if e["type"] == "BELIEF_FORK"]
        self.assertTrue(forks)
        self.assertTrue([e for e in out["events"]
                         if e["type"] == "SCHISM" and e["cause"] == "belief"])
        self.assertTrue([e for e in out["events"]
                         if e["type"] == "SECEDE" and e["cause"] == "belief"])
        self.assertTrue([e for e in out["events"]
                         if e["type"] == "REFUSE" and e.get("refused") == "adoption"
                         and e["reason"] == "belief"])
        sol = next(c for c in out["colonies"] if c["id"] == "SOL")
        self.assertEqual(sol["belief"][PKG]["variant"], ROOTV)


NPKG = "norm:protection"
NROOTV = NPKG + "@SOL"

def norm_input(civ_extra, **kw):
    geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
        {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
        {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 10}]}
    sc = {"geometry": geom, "branching": True, "max_leg_ly": 11, "speed_c": 2,
          "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
          "end_year": 2600, "propulsion_profile": "legacy-ftl",
          "payload_profile": "generation", "breakthroughs": [],
          "failure_rate_per_year": 0, "civ_mode": "full",
          "civ": dict(civ_extra)}
    sc.update(kw)
    return sc

def protection_input(initial_adherence):
    # SOL -> X -> G chain (SOL-G is 20 ly, past the 15 ly leg limit):
    # only X can ever launch to G. Seed payload, modest sites.
    geom = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
        {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
        {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 10},
        {"id": "G", "ra_deg": 0, "dec_deg": 0, "distance_ly": 20}]}
    decl = {"id": NPKG, "codification": 0.3, "enforcement": "institutional",
            "initial_adherence": initial_adherence, "protects": ["G"]}
    return {"geometry": geom, "branching": True, "max_leg_ly": 15, "speed_c": 2,
            "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
            "end_year": 3400, "propulsion_profile": "legacy-ftl",
            "payload_profile": "seed", "breakthroughs": ["ai-childrearing"],
            "failure_rate_per_year": 0, "civ_mode": "full",
            "civ": {"drift_rate": 0,
                    "sites": {"X": {"capacity_class": "modest"},
                              "G": {"capacity_class": "modest"}},
                    "normative_packages": [decl]}}

class TestR26Normative(unittest.TestCase):
    def test_carriage_inherits_adherence(self):
        # Carriage (default carriers): the daughter is founded holding
        # the root variant at the launcher's adherence (here the
        # origin's declared initial adherence 0.7), the SETTLE event
        # records the carriage, and no transmission traffic occurs.
        decl = {"id": NPKG, "codification": 0.3, "enforcement": "institutional",
                "initial_adherence": 0.7}
        out = compute(norm_input({"drift_rate": 0, "normative_packages": [decl]}), PROFS, CIV)
        self.assertEqual(out["settled"], 1)
        settle = next(e for e in out["events"] if e["type"] == "SETTLE")
        self.assertEqual(settle["normative"], {NPKG: NROOTV})
        self.assertEqual([e for e in out["events"] if e["type"] == "TRANSMIT"], [])
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["normative"][NPKG]["variant"], NROOTV)
        self.assertEqual(x["normative"][NPKG]["issuer"], "SOL")
        self.assertEqual(x["normative"][NPKG]["adherence"], 0.7)

    def test_transmission_adoption_sets_a0(self):
        # Transmission only: adoption sets a0 = codification exactly
        # (R26 section 6.2), and the ADOPT event carries it.
        decl = {"id": NPKG, "codification": 0.3, "enforcement": "social"}
        out = compute(norm_input({"drift_rate": 0, "normative_packages": [decl],
                                  "normative_carriers": ["transmission"]}), PROFS, CIV)
        settle = next(e for e in out["events"] if e["type"] == "SETTLE")
        self.assertNotIn("normative", settle)
        adopts = [e for e in out["events"] if e["type"] == "ADOPT"
                  and e.get("kind") == "normative"]
        self.assertEqual(len(adopts), 1)
        self.assertEqual(adopts[0]["adherence"], 0.3)
        # At the horizon X sits one contact step above a0: SOL's
        # second signal, sent before X adopted and arriving after,
        # steps X's adherence toward SOL's 1.0 by adherence_contact_
        # step (0.05) — the section 6.2 in-flight case, pinned here.
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["normative"][NPKG]["adherence"], 0.35)

    def test_fork_text_version(self):
        # Codified package (codification > 0): forks record
        # text_version = the parent variant id. Uncodified package
        # (codification 0): the field is absent.
        decl = {"id": NPKG, "codification": 0.3, "enforcement": "institutional"}
        out = compute(norm_input({"drift_rate": 0.02, "normative_packages": [decl]},
                                 end_year=2500), PROFS, CIV)
        forks = [e for e in out["events"] if e["type"] == "BELIEF_FORK"]
        self.assertTrue(forks)
        for f in forks:
            self.assertEqual(f["text_version"], f["from_variant"])
        decl0 = {"id": NPKG, "codification": 0.0, "enforcement": "none"}
        out0 = compute(norm_input({"drift_rate": 0.02, "normative_packages": [decl0]},
                                  end_year=2500), PROFS, CIV)
        forks0 = [e for e in out0["events"] if e["type"] == "BELIEF_FORK"]
        self.assertTrue(forks0)
        for f in forks0:
            self.assertNotIn("text_version", f)

    def test_protection_gate_binds_at_threshold(self):
        # Adherence 1.0 >= 0.5: X refuses its own seed launch to the
        # protected system (REFUSE refused=launch, reason normative,
        # from = X itself) and G is never settled.
        out = compute(protection_input(1.0), PROFS, CIV)
        self.assertEqual(out["settled"], 1)
        ref = [e for e in out["events"] if e["type"] == "REFUSE"
               and e.get("refused") == "launch" and e["reason"] == "normative"]
        self.assertEqual(len(ref), 1)
        self.assertEqual(ref[0]["colony"], "X")
        self.assertEqual(ref[0]["from"], "X")
        self.assertNotIn("G", {c["id"] for c in out["colonies"]})

    def test_protection_gate_open_below_threshold(self):
        # Adherence 0.4 < 0.5: the gate never binds; G is settled and
        # no normative launch refusal is emitted.
        out = compute(protection_input(0.4), PROFS, CIV)
        self.assertEqual(out["settled"], 2)
        self.assertIn("G", {c["id"] for c in out["colonies"]})
        ref = [e for e in out["events"] if e["type"] == "REFUSE"
               and e["reason"] == "normative"]
        self.assertEqual(ref, [])

    def test_forbids_adoption(self):
        # X carries norm:guard at adherence 1.0 forbidding
        # belief:aurora; belief traffic is transmission-only, so X's
        # adoption is refused on normative grounds (REFUSE reason
        # normative + REJECTED gate normative-forbidden), ahead of
        # the drift gates.
        civ = {"drift_rate": 0, "belief_packages": [PKG],
               "belief_carriers": ["transmission"],
               "normative_packages": [{"id": "norm:guard", "codification": 0.5,
                                       "enforcement": "institutional",
                                       "forbids": [PKG]}]}
        out = compute(norm_input(civ), PROFS, CIV)
        ref = [e for e in out["events"] if e["type"] == "REFUSE"
               and e.get("refused") == "adoption"]
        self.assertEqual(len(ref), 1)
        self.assertEqual(ref[0]["reason"], "normative")
        self.assertEqual(ref[0]["colony"], "X")
        gates = [e["gate"] for e in out["events"] if e["type"] == "REJECTED"]
        self.assertIn("normative-forbidden", gates)
        self.assertEqual([e for e in out["events"] if e["type"] == "ADOPT"], [])
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["belief"], {})

    def test_forbids_transfer(self):
        # X carries norm:guard forbidding a tech node; the node's
        # transfer from SOL is refused (REFUSE refused=transfer,
        # reason normative) and X never unlocks it.
        node = "closed-loop-ecosystem"
        civ = {"drift_rate": 0,
               "normative_packages": [{"id": "norm:guard", "codification": 0.5,
                                       "enforcement": "social",
                                       "forbids": [node]}]}
        out = compute(norm_input(civ, tech_mode="scheduled",
                                 scheduled_unlocks=[{"node": node, "year": 2450,
                                                     "scope": "origin"}],
                                 tech_tiers_enabled=["T1", "T2"]), PROFS, CIV)
        ref = [e for e in out["events"] if e["type"] == "REFUSE"
               and e.get("refused") == "transfer"]
        self.assertEqual(len(ref), 1)
        self.assertEqual(ref[0]["reason"], "normative")
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertNotIn(node, x["tech_unlocked"])

    def test_normative_validation(self):
        decl = {"id": NPKG, "codification": 0.3, "enforcement": "institutional"}
        with self.assertRaisesRegex(ValueError, "require civ_mode full"):
            compute(norm_input({"normative_packages": [decl]}, civ_mode="resources"),
                    PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid normative package id"):
            compute(norm_input({"normative_packages": [
                {"id": "belief:x", "codification": 0.3, "enforcement": "social"}]}),
                PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid codification"):
            compute(norm_input({"normative_packages": [
                {"id": NPKG, "enforcement": "social"}]}), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid codification"):
            compute(norm_input({"normative_packages": [
                {"id": NPKG, "codification": 1.5, "enforcement": "social"}]}),
                PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid enforcement"):
            compute(norm_input({"normative_packages": [
                {"id": NPKG, "codification": 0.3, "enforcement": "strict"}]}),
                PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid initial_adherence"):
            compute(norm_input({"normative_packages": [
                {"id": NPKG, "codification": 0.3, "enforcement": "social",
                 "initial_adherence": 2}]}), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "invalid protects"):
            compute(norm_input({"normative_packages": [
                {"id": NPKG, "codification": 0.3, "enforcement": "social",
                 "protects": ["ZZ"]}]}), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "no normative_packages in play"):
            compute(norm_input({"normative_carriers": ["transmission"]}), PROFS, CIV)
        with self.assertRaisesRegex(ValueError, "unknown normative carrier"):
            compute(norm_input({"normative_packages": [decl],
                                "normative_carriers": ["pigeon"]}), PROFS, CIV)

    def test_r28_regression_and_recovery(self):
        sc = norm_input({"normative_packages": [{"id": NPKG, "codification": 0.3, "enforcement": "social"}]})
        sc["geometry"] = json.loads((HERE.parent / "r16" / "fixtures" / "geometry.json").read_text())
        sc["tech_mode"] = "scheduled"
        sc["tech_tiers_enabled"] = ["T1", "T2"]
        sc["scheduled_unlocks"] = [{"node": "hibernation-torpor", "year": 2401, "scope": "origin"}]
        sc["regression_mode"] = "on"
        sc["upkeep_scale"] = 2000.0
        out = compute(sc, PROFS, CIV)
        self.assertTrue(any(e["type"] == "TECH_LOST" for e in out["events"]))
        self.assertGreater(out["colonies"][0]["regression"]["total_lost"], 0)

        bad = dict(sc, civ_mode="off")
        with self.assertRaisesRegex(ValueError, "civ_mode full"):
            compute(bad, PROFS, CIV)

    def test_r28_recovery_transfer_contact_pull_parity(self):
        # Transfer-induced recovery from a lower-drift sender still applies
        # contact pull (matching Go main.go gainNode caller behavior).
        geom = json.loads((HERE.parent / "r16" / "fixtures" / "geometry.json").read_text())
        site_ids = [o["id"] for o in geom["objects"] if o["id"] != geom["origin"]]
        sites = {sid: {"capacity_class": "substantial",
                       "local_fractions": {"life-support": 0.6, "industry": 0.8}}
                 for sid in site_ids}
        sites[geom["origin"]] = {"lifetime_years": 300.0}
        sc = {
            "geometry": geom, "branching": False, "max_leg_ly": 25.0,
            "speed_c": 2.0, "maturation_years": 15.0, "launch_interval_years": 5.0,
            "start_year": 2400.0, "end_year": 3400.0,
            "propulsion_profile": "legacy-ftl", "payload_profile": "generation",
            "breakthroughs": [], "settlement_lifetime_years": None,
            "failure_rate_per_year": 0.0, "scenario_seed": 0,
            "tech_mode": "emergent", "tech_tiers_enabled": ["T1", "T2"],
            "research_rate": 5.0, "civ_mode": "full",
            "civ": {"drift_rate": 0.0005, "stock_cap_years": 2.0, "sites": sites},
            "regression_mode": "on",
        }
        out = compute(sc, PROFS, CIV)
        a_col = next(c for c in out["colonies"] if c["id"] == "A")
        self.assertEqual(a_col["drift"], 0.171263)
