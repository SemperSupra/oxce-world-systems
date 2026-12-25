#!/usr/bin/env python3
"""Unit tests for the R33 chronicle/sifter slice 1.

Covers the normalizer (R18-style untyped and R23-style typed ledgers),
each implemented pattern with a positive and a negative fixture, the
ensemble scoring rules, the corpus loader's rejection of count-only DOE
summaries, and byte-determinism of the chronicle output.
"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import sifter as s  # noqa: E402


def ledger(events, colonies, **extra):
    doc = {"events": events, "colonies": colonies}
    doc.update(extra)
    return doc


def settle(frm, to, depart, arrive, mature=None):
    return {"from": frm, "to": to, "depart": depart, "arrive": arrive,
            "mature": arrive if mature is None else mature}


def colony(cid, parent, arrived, mature, generation=None):
    col = {"id": cid, "parent": parent, "arrived": arrived, "mature": mature}
    if generation is not None:
        col["generation"] = generation
    return col


class TestNormalizer(unittest.TestCase):
    def test_r18_untyped_events_get_settle_synthesized(self):
        raw = ledger(
            [settle("SOL", "A", 2400, 2405, 2420)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2420)],
            params={"end_year": 2470})
        cell = s.normalize_ledger(raw, "c1")
        self.assertEqual(cell["events"][0]["type"], "SETTLE")
        self.assertEqual(cell["end_year"], 2470)
        self.assertEqual(cell["origin"], "SOL")
        self.assertIsNone(cell["colonies"]["A"]["generation"])

    def test_typed_ledger_passes_through(self):
        raw = ledger(
            [{"type": "SHIP_LOST", "from": "SOL", "to": "A",
              "depart": 2400, "arrive": 2405},
             {"type": "EXPIRE", "colony": "A", "at": 2500}],
            [colony("SOL", "", 2400, 2400, generation=1),
             colony("A", "SOL", 2410, 2425, generation=2)],
            end_year=2600)
        cell = s.normalize_ledger(raw, "c2")
        self.assertEqual([e["type"] for e in cell["events"]],
                         ["SHIP_LOST", "EXPIRE"])
        self.assertEqual(cell["colonies"]["A"]["generation"], 2)
        self.assertEqual(cell["end_year"], 2600)

    def test_non_ledger_rejected(self):
        with self.assertRaises(ValueError):
            s.normalize_ledger({"rows": []}, "nope")


class TestDaughterSurpassesParent(unittest.TestCase):
    def test_positive(self):
        raw = ledger(
            [settle("SOL", "A", 2400, 2405), settle("A", "B", 2410, 2415),
             settle("A", "C", 2415, 2420), settle("A", "D", 2420, 2425)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2405),
             colony("B", "A", 2415, 2415), colony("C", "A", 2420, 2420),
             colony("D", "A", 2425, 2425)])
        cell = s.normalize_ledger(raw, "dsp")
        matches = s.match_daughter_surpasses_parent(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["colony"], "A")
        self.assertEqual(matches[0]["parent"], "SOL")
        self.assertEqual(matches[0]["colony_out"], 3)
        self.assertEqual(matches[0]["parent_out"], 1)

    def test_negative_origin_outlaunches_everyone(self):
        raw = ledger(
            [settle("SOL", "A", 2400, 2405), settle("SOL", "B", 2405, 2410),
             settle("A", "C", 2410, 2415)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2405),
             colony("B", "SOL", 2410, 2410), colony("C", "A", 2415, 2415)])
        cell = s.normalize_ledger(raw, "dsp-neg")
        self.assertEqual(s.match_daughter_surpasses_parent(cell, {}), [])


class TestPhoenix(unittest.TestCase):
    def _typed(self, events):
        return ledger(events,
                      [colony("SOL", "", 2400, 2400, generation=1),
                       colony("B", "SOL", 2402, 2417, generation=1),
                       colony("A", "SOL", 2405, 2420, generation=2)])

    def test_positive_settle_expire_settle(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "EXPIRE", "colony": "A", "at": 2450},
            {"type": "SETTLE", "from": "B", "to": "A", "depart": 2455,
             "arrive": 2460, "mature": 2475},
        ])
        cell = s.normalize_ledger(raw, "phx")
        matches = s.match_phoenix(cell, {})
        self.assertEqual(len(matches), 1)
        m = matches[0]
        self.assertEqual(m["system"], "A")
        self.assertEqual(m["arrived1"], 2405)
        self.assertEqual(m["at"], 2450)
        self.assertEqual(m["arrived2"], 2460)
        self.assertEqual(m["parent2"], "B")
        self.assertEqual(m["generation"], 2)

    def test_negative_resettle_without_expiry(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SETTLE", "from": "B", "to": "A", "depart": 2455,
             "arrive": 2460, "mature": 2475},
        ])
        cell = s.normalize_ledger(raw, "phx-neg")
        self.assertEqual(s.match_phoenix(cell, {}), [])

    def test_negative_expiry_after_resettle(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SETTLE", "from": "B", "to": "A", "depart": 2455,
             "arrive": 2460, "mature": 2475},
            {"type": "EXPIRE", "colony": "A", "at": 2500},
        ])
        cell = s.normalize_ledger(raw, "phx-neg2")
        self.assertEqual(s.match_phoenix(cell, {}), [])


class TestLastShipOfAFailedLine(unittest.TestCase):
    def _typed(self, events):
        return ledger(events,
                      [colony("SOL", "", 2400, 2400, generation=1),
                       colony("A", "SOL", 2405, 2420, generation=1)])

    def test_positive_weak_form(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
        ])
        cell = s.normalize_ledger(raw, "ls")
        matches = s.match_last_ship_of_a_failed_line(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["colony"], "A")
        self.assertFalse(matches[0]["strong_form"])
        self.assertIsNone(matches[0]["expire_at"])

    def test_positive_strong_form_with_later_expiry(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
            {"type": "EXPIRE", "colony": "A", "at": 2460},
        ])
        cell = s.normalize_ledger(raw, "ls-strong")
        matches = s.match_last_ship_of_a_failed_line(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertTrue(matches[0]["strong_form"])
        self.assertEqual(matches[0]["expire_at"], 2460)

    # Boundary fixtures for the event-time rule: a SHIP_LOST is timed at
    # its arrive (2435 below), never its depart (2430). Events falling
    # between depart and arrive are NOT after the loss.

    def test_boundary_expiry_between_depart_and_arrive_not_strong(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
            {"type": "EXPIRE", "colony": "A", "at": 2432},
        ])
        cell = s.normalize_ledger(raw, "ls-bnd-exp-in")
        matches = s.match_last_ship_of_a_failed_line(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertFalse(matches[0]["strong_form"])
        self.assertIsNone(matches[0]["expire_at"])

    def test_boundary_expiry_after_arrive_is_strong(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
            {"type": "EXPIRE", "colony": "A", "at": 2436},
        ])
        cell = s.normalize_ledger(raw, "ls-bnd-exp-after")
        matches = s.match_last_ship_of_a_failed_line(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertTrue(matches[0]["strong_form"])
        self.assertEqual(matches[0]["expire_at"], 2436)

    def test_boundary_settle_between_depart_and_arrive_still_matches(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
            {"type": "SETTLE", "from": "A", "to": "Y", "depart": 2431,
             "arrive": 2433, "mature": 2450},
        ])
        cell = s.normalize_ledger(raw, "ls-bnd-set-in")
        matches = s.match_last_ship_of_a_failed_line(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["colony"], "A")

    def test_boundary_settle_after_arrive_negates(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
            {"type": "SETTLE", "from": "A", "to": "Y", "depart": 2434,
             "arrive": 2436, "mature": 2450},
        ])
        cell = s.normalize_ledger(raw, "ls-bnd-set-after")
        self.assertEqual(s.match_last_ship_of_a_failed_line(cell, {}), [])

    def test_negative_line_settles_again_after_loss(self):
        raw = self._typed([
            {"type": "SETTLE", "from": "SOL", "to": "A", "depart": 2400,
             "arrive": 2405, "mature": 2420},
            {"type": "SHIP_LOST", "from": "A", "to": "X", "depart": 2430,
             "arrive": 2435},
            {"type": "SETTLE", "from": "A", "to": "Y", "depart": 2440,
             "arrive": 2445, "mature": 2460},
        ])
        cell = s.normalize_ledger(raw, "ls-neg")
        self.assertEqual(s.match_last_ship_of_a_failed_line(cell, {}), [])


class TestMatriarch(unittest.TestCase):
    def test_origin_is_matriarch_of_single_root_tree(self):
        raw = ledger(
            [settle("SOL", "A", 2400, 2405), settle("SOL", "B", 2405, 2410),
             settle("A", "C", 2410, 2415), settle("C", "D", 2415, 2420)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2405),
             colony("B", "SOL", 2410, 2410), colony("C", "A", 2415, 2415),
             colony("D", "C", 2420, 2420)])
        cell = s.normalize_ledger(raw, "mat")
        matches = s.match_matriarch(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["colony"], "SOL")
        self.assertEqual(matches[0]["descendants"], 4)
        self.assertEqual(matches[0]["depth"], 3)

    def test_forest_root_can_be_matriarch(self):
        # X's parent is absent from the ledger, so X roots its own tree.
        raw = ledger(
            [settle("SOL", "A", 2400, 2405), settle("X", "P", 2400, 2405),
             settle("X", "Q", 2405, 2410), settle("P", "R", 2410, 2415)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2405),
             colony("X", "EXT", 2400, 2400), colony("P", "X", 2405, 2405),
             colony("Q", "X", 2410, 2410), colony("R", "P", 2415, 2415)])
        cell = s.normalize_ledger(raw, "mat-forest")
        matches = s.match_matriarch(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["colony"], "X")
        self.assertEqual(matches[0]["descendants"], 3)


class TestStillbornFrontier(unittest.TestCase):
    def test_positive(self):
        raw = ledger(
            [settle("SOL", "A", 2400, 2405, 2420),
             settle("SOL", "B", 2455, 2460, 2475)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2420),
             colony("B", "SOL", 2460, 2475)],
            params={"end_year": 2470})
        cell = s.normalize_ledger(raw, "sb")
        matches = s.match_stillborn_frontier(cell, {})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["colony"], "B")
        self.assertEqual(matches[0]["end_year"], 2470)

    def test_negative_late_maturer_that_launched(self):
        raw = ledger(
            [settle("SOL", "B", 2455, 2460, 2475),
             settle("B", "C", 2463, 2466, 2469)],
            [colony("SOL", "", 2400, 2400), colony("B", "SOL", 2460, 2475),
             colony("C", "B", 2466, 2469)],
            params={"end_year": 2470})
        cell = s.normalize_ledger(raw, "sb-neg")
        self.assertEqual(s.match_stillborn_frontier(cell, {}), [])

    def test_no_end_year_no_match(self):
        raw = ledger(
            [settle("SOL", "B", 2455, 2460, 2475)],
            [colony("SOL", "", 2400, 2400), colony("B", "SOL", 2460, 2475)])
        cell = s.normalize_ledger(raw, "sb-noend")
        self.assertEqual(s.match_stillborn_frontier(cell, {}), [])


class TestScoringAndChronicle(unittest.TestCase):
    def _corpus(self):
        quiet = ledger(
            [settle("SOL", "A", 2400, 2405)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2405)],
            params={"end_year": 2470})
        busy = ledger(
            [settle("SOL", "A", 2400, 2405), settle("A", "B", 2410, 2415),
             settle("A", "C", 2415, 2420), settle("A", "D", 2420, 2425)],
            [colony("SOL", "", 2400, 2400), colony("A", "SOL", 2405, 2405),
             colony("B", "A", 2415, 2415), colony("C", "A", 2420, 2420),
             colony("D", "A", 2425, 2425)],
            params={"end_year": 2470})
        return [s.normalize_ledger(quiet, "a-quiet"),
                s.normalize_ledger(busy, "b-busy")]

    def test_surprise_from_base_rate(self):
        patterns = s.load_patterns(HERE / "patterns.json")
        chronicle = s.sift(self._corpus(), patterns, ["fixture"])
        rows = {r["name"]: r for r in chronicle["patterns"]}
        # daughter-surpasses-parent fires in 1 of 2 cells -> 1 bit.
        self.assertEqual(rows["daughter-surpasses-parent"]["base_rate"], 0.5)
        self.assertEqual(rows["daughter-surpasses-parent"]["surprise_bits"], 1.0)
        # matriarch fires in both cells -> no surprise.
        self.assertEqual(rows["matriarch"]["base_rate"], 1.0)
        self.assertEqual(rows["matriarch"]["surprise_bits"], 0.0)
        # gap patterns are catalogued, never matched.
        self.assertEqual(rows["too-late-breakthrough"]["status"], "gap")
        self.assertEqual(rows["too-late-breakthrough"]["matches"], 0)

    def test_importance_origin_is_one(self):
        cell = self._corpus()[1]
        imp = s.importance_map(cell)
        self.assertEqual(imp["SOL"], 1.0)
        self.assertLess(imp["D"], imp["A"])

    def test_earns_chronicle_threshold(self):
        patterns = s.load_patterns(HERE / "patterns.json")
        chronicle = s.sift(self._corpus(), patterns, ["fixture"])
        rows = {r["cell"]: r for r in chronicle["cells"]}
        self.assertTrue(rows["b-busy"]["earns_chronicle"])
        self.assertFalse(rows["a-quiet"]["earns_chronicle"])

    def test_deterministic_bytes(self):
        patterns = s.load_patterns(HERE / "patterns.json")
        first = s.chronicle_bytes(s.sift(self._corpus(), patterns, ["fixture"]))
        second = s.chronicle_bytes(s.sift(self._corpus(), patterns, ["fixture"]))
        self.assertEqual(first, second)
        doc = json.loads(first)
        self.assertEqual(doc["schema"], s.SCHEMA_CHRONICLE)


class TestCorpusLoader(unittest.TestCase):
    def test_count_only_doe_summary_rejected(self):
        import tempfile
        doe = {"schema": "public.world-systems.r23-doe.v1", "cells": 68,
               "rows": [{"cell": "x", "events": {"SETTLE": 6}}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.json"
            path.write_text(json.dumps(doe), encoding="utf-8")
            with self.assertRaises(ValueError):
                s.load_corpus([path])

    def test_bundle_shape_loads_cells(self):
        import tempfile
        cell_doc = ledger([settle("SOL", "A", 2400, 2405)],
                          [colony("SOL", "", 2400, 2400),
                           colony("A", "SOL", 2405, 2405)])
        cell_doc["id"] = "cell-1"
        bundle = {"schema": "bundle", "cells": [cell_doc]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.json"
            path.write_text(json.dumps(bundle), encoding="utf-8")
            cells, sources = s.load_corpus([path])
        self.assertEqual([c["cell"] for c in cells], ["cell-1"])
        self.assertEqual(cells[0]["events"][0]["type"], "SETTLE")


class TestLineRendering(unittest.TestCase):
    def test_daughter_template_margin_one(self):
        line = s.render_line("daughter-surpasses-parent", {
            "colony": "A", "parent": "SOL", "colony_out": 2,
            "parent_out": 1, "arrive": 2405})
        self.assertIn("one more than SOL ever did", line)

    def test_daughter_template_wider_margin_uses_bindings(self):
        line = s.render_line("daughter-surpasses-parent", {
            "colony": "A", "parent": "SOL", "colony_out": 4,
            "parent_out": 1, "arrive": 2405})
        self.assertIn("3 more than SOL ever did", line)

    def test_phoenix_template_disclaims_unknown_cause(self):
        line = s.render_line("phoenix", {
            "system": "A", "arrived1": 2405, "at": 2450, "arrived2": 2460,
            "parent2": "B", "generation": 2})
        self.assertIn("is not in this record", line)
        self.assertIn("generation 2", line)


if __name__ == "__main__":
    unittest.main()
