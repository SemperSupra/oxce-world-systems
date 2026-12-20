#!/usr/bin/env python3
"""Unit tests for R29 scenario feasibility workcell."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import feasibility as f  # noqa: E402


def _base_spec():
    return {
        "id": "unit-test-spec",
        "title": "Unit test",
        "description": "Test scenario",
        "engine": "r23-expansion",
        "fixture": "r18-8-site",
        "subject": {"selector": "any"},
        "pattern": [{"id": "c1", "event": "SETTLE", "bind": {"from": "SOL"}, "count": {"min": 1}}],
        "forbidden": [],
        "aggregates": [],
        "search_space": {"axes": [{"parameter": "propulsion_profile", "values": ["legacy-ftl"]}]},
        "budget": {"max_cells": 4, "max_executions": 16},
        "breakthrough_policy": {"allowed": False, "classes_allowed": [], "max_candidates": 0},
    }


class TestStage0Validation(unittest.TestCase):
    def test_valid_spec(self):
        res = f.validate_spec(_base_spec())
        self.assertTrue(res["valid"])
        self.assertEqual(res["pending_events"], [])

    def test_unknown_event_rejected(self):
        sp = _base_spec()
        sp["pattern"][0]["event"] = "NOT_AN_EVENT"
        with self.assertRaises(f.SpecError):
            f.validate_spec(sp)

    def test_invalid_refuse_reason_rejected(self):
        sp = _base_spec()
        sp["engine"] = "r25-civ"
        sp["pattern"] = [{"id": "c1", "event": "REFUSE", "bind": {"reason": "vibes"}}]
        with self.assertRaises(f.SpecError):
            f.validate_spec(sp)

    def test_cycle_in_after_rejected(self):
        sp = _base_spec()
        sp["pattern"] = [
            {"id": "c1", "event": "SETTLE", "after": "c2"},
            {"id": "c2", "event": "TECH_UNLOCK", "after": "c1"},
        ]
        with self.assertRaises(f.SpecError):
            f.validate_spec(sp)

    def test_unsatisfiable_by_year_rejected(self):
        sp = _base_spec()
        sp["pattern"][0]["when"] = {"by_year": 2390}
        with self.assertRaises(f.SpecError):
            f.validate_spec(sp)

    def test_forbidden_contradiction_rejected(self):
        sp = _base_spec()
        sp["forbidden"] = [{"event": "SETTLE", "bind": {"from": "SOL"}}]
        with self.assertRaises(f.SpecError):
            f.validate_spec(sp)

    def test_unknown_engine_knob_rejected(self):
        sp = _base_spec()
        sp["search_space"]["axes"] = [{"parameter": "nonexistent_knob", "values": [1]}]
        with self.assertRaises(f.SpecError):
            f.validate_spec(sp)

    def test_vocabulary_pending_detected_from_engine_capabilities(self):
        long_silence = next(e for e in f.FEASIBILITY_DOC["examples"] if e["id"] == "the-long-silence")
        # Landed r25-civ includes R28 TECH_LOST & TECH_UNLOCK{cause=recovery}
        res_landed = f.validate_spec(long_silence)
        self.assertEqual(res_landed["pending_events"], [])
        # Simulated pre-R28 engine without TECH_LOST/recovery returns vocabulary-pending
        res_pre = f.validate_spec(long_silence, engine_vocab_override={"SETTLE", "DEPEND_LOST", "EXPIRE", "TECH_UNLOCK"})
        self.assertIn("TECH_LOST", res_pre["pending_events"])
        self.assertIn("TECH_UNLOCK{cause=recovery}", res_pre["pending_events"])

    def test_sandbox_copy_applies_novel_candidate_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = f._baseline_catalog_paths("r23-expansion")
            novel = {
                "axis_param": None,
                "catalog_target": "profiles.breakthroughs",
                "candidate": {"id": "novel-test-bt", "name": "Novel", "class": "SPECULATIVE", "changes": "test", "anchor": "test"},
                "tier": "SPECULATIVE",
                "class": "technology",
            }
            sbox_paths, sbox_dig = f._sandbox_copy(base, Path(tmp), [novel])
            self.assertNotEqual(sbox_dig["profiles"], f.sha256_file(base["profiles"]))
            sbox_doc = json.loads(sbox_paths["profiles"].read_text(encoding="utf-8"))
            self.assertTrue(any(b["id"] == "novel-test-bt" for b in sbox_doc["breakthroughs"]))


class TestPatternMatcher(unittest.TestCase):
    def test_r18_untyped_records_normalized_to_settle(self):
        sp = _base_spec()
        ledger = {"settled": 1, "matured": 1, "events": [{"from": "SOL", "to": "A", "at": 2405.5}]}
        m = f.match_ledger(sp, ledger)
        self.assertTrue(m["matched"])
        self.assertEqual(m["witnesses"]["c1"], [0])

    def test_ordered_join_variable_binding_and_forbidden(self):
        sp = _base_spec()
        sp["pattern"] = [
            {"id": "c1", "event": "DEPEND_LOST", "bind": {"colony": "?s", "cause": "supplier-expired"}},
            {"id": "c2", "event": "TECH_LOST", "bind": {"colony": "?s"}, "after": "c1"},
        ]
        sp["forbidden"] = [{"event": "EXPIRE", "bind": {"colony": "?s"}}]
        ledger_ok = {
            "events": [
                {"type": "DEPEND_LOST", "colony": "S1", "cause": "supplier-expired", "at": 2700},
                {"type": "TECH_LOST", "colony": "S1", "cause": "upkeep", "at": 2720},
            ]
        }
        self.assertTrue(f.match_ledger(sp, ledger_ok)["matched"])

        ledger_forb = {
            "events": [
                {"type": "DEPEND_LOST", "colony": "S1", "cause": "supplier-expired", "at": 2700},
                {"type": "TECH_LOST", "colony": "S1", "cause": "upkeep", "at": 2720},
                {"type": "EXPIRE", "colony": "S1", "cause": "supplier-loss", "at": 2750},
            ]
        }
        m_forb = f.match_ledger(sp, ledger_forb)
        self.assertFalse(m_forb["matched"])
        self.assertEqual(m_forb["distance"][1], 1)

    def test_censored_aggregate_fails_le(self):
        sp = _base_spec()
        sp["aggregates"] = [{"metric": "regression.duration_years", "op": "<=", "value": 50}]
        ledger = {
            "settled": 1,
            "events": [{"from": "SOL", "to": "A", "at": 2405}],
            "colonies": [{"id": "A", "regression": {"max_depth": 1, "first_lapse_year": 2500, "recovered_year": None}}],
        }
        m = f.match_ledger(sp, ledger)
        self.assertFalse(m["matched"])
        self.assertTrue(m["aggregates"][0]["censored"])


class TestSurrogateAndRegistry(unittest.TestCase):
    def test_surrogate_deterministic_ordering(self):
        axes = [{"parameter": "max_leg_ly", "range": [5, 25], "coarse_step": 10}]
        completed = [
            {"params": {"max_leg_ly": 5}, "match": {"distance": [1, 0, 10.0, 0.0]}},
            {"params": {"max_leg_ly": 15}, "match": {"distance": [0, 0, 0.0, 0.0]}},
        ]
        cands = [{"max_leg_ly": 6}, {"max_leg_ly": 14}]
        ranked = f.surrogate_rank_candidates(completed, cands, axes)
        self.assertEqual(ranked[0][0]["max_leg_ly"], 14)
        self.assertEqual(ranked[0][1], "surrogate-nearest-boundary")

    def test_gap_registry_append_and_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg_path = Path(tmp) / "gap_registry.json"
            gaps = [{
                "signature": "technology|SETTLE|none|SETTLE:c1",
                "class": "technology",
                "clause_id": "c1",
                "blocking_fact": {"kind": "ABSENCE", "event": "SETTLE"},
                "nearest_miss_cell": "s1-000",
            }]
            bts = [{"candidate": {"id": "directed-panspermia"}, "tier": "SPECULATIVE", "role": "load-bearing"}]
            f.update_gap_registry(reg_path, "seed-ship", "FEASIBLE-WITH-BREAKTHROUGHS", gaps, bts)
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            self.assertEqual(len(reg["entries"]), 1)
            self.assertEqual(reg["entries"][0]["status"], "closed-by-breakthrough")
            self.assertEqual(reg["entries"][0]["count"], 1)


if __name__ == "__main__":
    unittest.main()
