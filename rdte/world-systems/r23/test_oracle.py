#!/usr/bin/env python3
"""Unit tests for the R23 Python oracle (mirrors cmd/expansion tests)."""
import json, math, unittest
from pathlib import Path
from oracle import capability_u, compute, failure_u, jitter_u, travel_time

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

GEOM2 = {"schema": "synthetic.stellar-route.v1", "origin": "SOL", "objects": [
    {"id": "SOL", "ra_deg": 0, "dec_deg": 0, "distance_ly": 0},
    {"id": "X", "ra_deg": 0, "dec_deg": 0, "distance_ly": 10}]}

def meme_input(**kw):
    sc = {"geometry": GEOM2, "branching": True, "max_leg_ly": 11, "speed_c": 2,
          "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
          "end_year": 2500, "propulsion_profile": "legacy-ftl",
          "payload_profile": "meme", "breakthroughs": []}
    sc.update(kw)
    return sc

class TestR23Meme(unittest.TestCase):
    def test_capability_draw_vector(self):
        self.assertAlmostEqual(capability_u(0, "A"), 0.5761729794024788, delta=1e-15)
        self.assertAlmostEqual(capability_u(0, "SOL"), 0.11542785165090286, delta=1e-15)
        self.assertAlmostEqual(capability_u(7, "G"), 0.31662829810122883, delta=1e-15)

    def test_transmit_receive_adopt_chain(self):
        out = compute(meme_input(), PROFS)
        self.assertEqual([e["type"] for e in out["events"]], ["TRANSMIT", "RECEIVE", "ADOPT"])
        tx, rx, ad = out["events"]
        self.assertEqual((tx["depart"], rx["arrive"], ad["at"]), (2400, 2410, 2425))
        self.assertEqual((ad["package"], ad["variant"]), ("meme", "meme@SOL"))
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual((x["arrived"], x["mature"], x["parent"]), (2410, 2425, "SOL"))
        self.assertEqual(x["memes"], [{"package": "meme", "variant": "meme@SOL", "issuer": "SOL"}])
        self.assertEqual(out["settled"], 1)

    def test_rejection_is_terminal_for_the_pair(self):
        out = compute(meme_input(receiver_capability=0), PROFS)
        types = [e["type"] for e in out["events"]]
        self.assertEqual(types, ["TRANSMIT", "RECEIVE", "REJECTED"])  # no retry
        self.assertEqual(out["events"][2]["gate"], "receiver-capability")
        self.assertEqual(out["settled"], 0)

    def test_meme_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "NOT_RUN"):
            compute(meme_input(tech_mode="emergent"), PROFS)
        with self.assertRaisesRegex(ValueError, "NOT_RUN"):
            compute(meme_input(breakthroughs=["longevity"]), PROFS)
        with self.assertRaisesRegex(ValueError, "NOT_RUN"):
            compute(meme_input(settlement_lifetime_years=250), PROFS)
        with self.assertRaisesRegex(ValueError, "NOT_RUN"):
            compute(meme_input(failure_rate_per_year=0.001), PROFS)
        with self.assertRaisesRegex(ValueError, "outside \\[0,1\\]"):
            compute(meme_input(receiver_capability=1.5), PROFS)
        with self.assertRaisesRegex(ValueError, "unknown meme carrier"):
            compute(meme_input(meme_carriers=["warp"]), PROFS)
        with self.assertRaisesRegex(ValueError, "no meme_package in play"):
            compute(ref_input(payload_profile="robotic", meme_carriers=["carriage"]), PROFS)
        with self.assertRaisesRegex(ValueError, "compat-only"):
            compute(ref_input(meme_package="meme"), PROFS)

    def test_carriage_on_settle(self):
        base = {"geometry": GEOM2, "branching": True, "max_leg_ly": 11, "speed_c": 2,
                "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
                "end_year": 2500, "propulsion_profile": "legacy-ftl",
                "payload_profile": "robotic", "breakthroughs": [], "failure_rate_per_year": 0}
        plain = compute(base, PROFS)
        self.assertNotIn("meme_package", plain["events"][0])
        self.assertNotIn("memes", plain["colonies"][1])
        carried = compute(dict(base, meme_package="meme", meme_carriers=["carriage"]), PROFS)
        ev = carried["events"][0]
        self.assertEqual((ev["meme_package"], ev["meme_variant"]), ("meme", "meme@SOL"))
        x = next(c for c in carried["colonies"] if c["id"] == "X")
        self.assertEqual(x["memes"][0]["issuer"], "SOL")
        self.assertFalse(any(e["type"] == "TRANSMIT" for e in carried["events"]))

    def test_transmission_conversion(self):
        base = {"geometry": GEOM2, "branching": True, "max_leg_ly": 11, "speed_c": 2,
                "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
                "end_year": 2500, "propulsion_profile": "legacy-ftl",
                "payload_profile": "robotic", "breakthroughs": [], "failure_rate_per_year": 0,
                "meme_package": "meme", "meme_carriers": ["transmission"]}
        out = compute(base, PROFS)
        settle = next(e for e in out["events"] if e["type"] == "SETTLE")
        self.assertNotIn("meme_package", settle)  # carriage off: founders do not carry
        adopt = next(e for e in out["events"] if e["type"] == "ADOPT")
        self.assertEqual((adopt["from"], adopt["to"], adopt["at"]), ("SOL", "X", 2425))
        x = next(c for c in out["colonies"] if c["id"] == "X")
        self.assertEqual(x["memes"][0]["variant"], "meme@SOL")

    def test_two_carrier_field_only_delta_and_validation(self):
        base = ref_input(payload_profile="generation",
                         propulsion_profile="fusion-torch", tech_mode="emergent",
                         tech_tiers_enabled=["T1", "T2"], end_year=3400)
        leg = compute(base, PROFS)
        two = compute({**base, "spread_mode": "two-carrier"}, PROFS)
        self.assertEqual((leg["settled"], leg["matured"]), (two["settled"], two["matured"]))
        self.assertTrue(any(e["type"] == "TECH_SEND" and e.get("carrier") == "transmission" for e in two["events"]))
        self.assertTrue(any(e["type"] == "TECH_RECEIVE" and e.get("carrier") == "transmission" for e in two["events"]))
        dep = compute({**base, "spread_mode": "two-carrier", "dependency_carriage": True}, PROFS)
        self.assertTrue(any(e["type"] == "TECH_RECEIVE" and e.get("carrier") == "carriage" for e in dep["events"]))
        for bad in (
            {"spread_mode": "bogus"},
            {"carrier_mode": "carriage-only"},
            {"dependency_carriage": True},
            {"spread_mode": "two-carrier", "carrier_mode": "bogus"},
        ):
            with self.assertRaises(ValueError):
                compute({**base, **bad}, PROFS)

    def test_gene_stored_carriage_and_synthesis_gate(self):
        sc = ref_input(payload_profile="seed", breakthroughs=["ai-childrearing", "genome-vault-synthesis"],
                       spread_mode="two-carrier",
                       gene_packages=["gene:rad-tol", "gene:low-g", "gene:cryo", "gene:metabolic"],
                       end_year=2500)
        r = compute(sc, PROFS)
        self.assertTrue(any(e["type"] == "GENE_CARRY" and e["via"] == "founding" for e in r["events"]))
        by_id = {c["id"]: c for c in r["colonies"]}
        ints = [e for e in r["events"] if e["type"] == "GENE_INTEGRATE" and e["cause"] == "carriage"]
        self.assertTrue(ints)
        for e in ints:
            self.assertEqual(e["at"], by_id[e["colony"]]["mature"])

        tx = ref_input(payload_profile="generation", spread_mode="two-carrier",
                       carrier_mode="transmission-only", gene_packages=["gene:rad-tol"],
                       end_year=2500)
        rt = compute(tx, PROFS)
        self.assertTrue(any(e["type"] == "GENE_RECEIVE" and e["outcome"] == "held-no-synthesis"
                            for e in rt["events"]))

        with self.assertRaises(ValueError):
            compute(ref_input(gene_packages=["gene:rad-tol"]), PROFS)

    def test_design_lethal_allele_stall_rescue_and_gates(self):
        pkgs = [{"id": "design:core-fab@v1", "requires_fab": "F2", "replication_critical": True}]
        st = ref_input(payload_profile="robotic", spread_mode="two-carrier",
                       carrier_mode="carriage-only", design_packages=pkgs,
                       design_founder_carry_p=0.0, end_year=2470)
        r_st = compute(st, PROFS)
        self.assertEqual(r_st["matured"], 0)
        self.assertTrue(any(e["type"] == "DESIGN_CARRY" and e.get("critical_missing") for e in r_st["events"]))

        rs = compute({**st, "carrier_mode": "both"}, PROFS)
        self.assertGreater(rs["matured"], 0)

        co = compute({**st, "carrier_mode": "both",
                      "colony_fab_class": {"A": "F0"}}, PROFS)
        co_rad = compute({**st, "carrier_mode": "both",
                          "radiation_index": {"A": 20.0}}, PROFS)
        self.assertTrue(any(e["type"] == "DESIGN_RECEIVE" and e["outcome"] == "held-corrupt" for e in co_rad["events"]))
        self.assertTrue(any(e["type"] == "DESIGN_RECEIVE" and e["outcome"] == "held-no-fabricator" for e in co["events"]))

        with self.assertRaises(ValueError):
            compute(ref_input(design_packages=pkgs), PROFS)

    def test_normative_packages_and_refuse(self):
        pkgs = [{
            "id": "norm:biosphere-protection@v1",
            "codification": 0.2,
            "enforcement": "social",
            "protects_biospheres": True,
            "initial_adherence": 0.9,
        }]
        base = ref_input(
            payload_profile="seed",
            breakthroughs=["ai-childrearing"],
            tech_mode="off",
            spread_mode="two-carrier",
            carrier_mode="transmission-only",
            end_year=2470,
            normative_packages=pkgs,
            protected_systems=["B", "E"],
            normative_transmit_interval=25.0,
        )
        rt = compute(base, PROFS)
        self.assertTrue(any(e["type"] == "ADOPT" and e["carrier"] == "transmission" and e["adherence"] == 0.2 for e in rt["events"]))
        self.assertFalse(any(e["type"] == "REFUSE" and e.get("reason") == "normative" for e in rt["events"]))

        rc = compute({**base, "carrier_mode": "carriage-only"}, PROFS)
        self.assertTrue(any(e["type"] == "ADOPT" and e["carrier"] == "carriage" and e["adherence"] == 0.9 for e in rc["events"]))
        self.assertTrue(any(e["type"] == "REFUSE" and e.get("reason") == "normative" for e in rc["events"]))

        with self.assertRaises(ValueError):
            compute(ref_input(normative_packages=pkgs), PROFS)
