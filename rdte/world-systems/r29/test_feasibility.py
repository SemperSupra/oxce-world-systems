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

    def test_vocabulary_pending_detected_for_r28_design_only(self):
        long_silence = next(e for e in f.FEASIBILITY_DOC["examples"] if e["id"] == "the-long-silence")
        res = f.validate_spec(long_silence, include_r28_vocab=False)
        self.assertIn("TECH_LOST", res["pending_events"])
        self.assertIn("TECH_UNLOCK{cause=recovery}", res["pending_events"])
        res_landed = f.validate_spec(long_silence, include_r28_vocab=True)
        self.assertEqual(res_landed["pending_events"], [])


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
