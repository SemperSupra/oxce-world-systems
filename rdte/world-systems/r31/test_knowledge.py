#!/usr/bin/env python3
"""Unit tests for R31 historical knowledge & archive-vs-ledger layer."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import knowledge as k  # noqa: E402


class TestR31Knowledge(unittest.TestCase):
    def _sample_ledger(self):
        return k.ImmutableLedger({
            "events": [
                {"type": "SETTLE", "from": "SOL", "to": "A", "at": 2405.5},
                {"type": "EXPIRE", "colony": "B", "cause": "lifetime", "at": 2705.0},
            ]
        })

    def test_ground_truth_ledger_remains_immutable(self):
        led = self._sample_ledger()
        before = led.digest
        store = k.KnowledgeStore(led)
        obs = store.observe("SOL", 0, 2405.5)
        self.assertIsNotNone(obs)
        store.record_assertion("a1", "SOL", 0, 2406.0, {"event": "SETTLE", "to": "A"})
        self.assertEqual(led.digest, before)

    def test_kh8_impossible_knowledge_before_receipt_raises(self):
        led = self._sample_ledger()
        store = k.KnowledgeStore(led)
        store.observe("A", 1, 2705.0)
        store.record_assertion("a1", "A", 1, 2705.0, {"event": "EXPIRE", "colony": "B"})
        tx = store.transmit_assertion("a2", "a1", "A", "SOL", 2706.0, leg_ly=10.0, speed_c=1.0)
        self.assertEqual(tx.transmission_receipt_time, 2716.0)
        arch = store.create_archive("sol-arch", "SOL", "public")
        with self.assertRaises(k.CausalOrderError):
            store.store_in_archive("sol-arch", "a2", 2710.0)
        store.store_in_archive("sol-arch", "a2", 2716.0)
        with self.assertRaises(k.CausalOrderError):
            store.retrieve("sol-arch", "SOL", 2712.0)

    def test_kh5_correlated_copies_count_as_one_witness(self):
        led = self._sample_ledger()
        store = k.KnowledgeStore(led)
        a1 = store.record_assertion("a1", "A", 0, 2406.0, {"settled": "A"})
        c1 = store.transmit_assertion("c1", "a1", "A", "C", 2407.0, 5.0, 1.0)
        c2 = store.transmit_assertion("c2", "a1", "A", "D", 2407.0, 8.0, 1.0)
        self.assertEqual(store.independent_witness_count([a1, c1, c2]), 1)
        b1 = store.record_assertion("b1", "SOL", 0, 2406.0, {"settled": "A"})
        self.assertEqual(store.independent_witness_count([a1, c1, c2, b1]), 2)

    def test_kh6_restricted_archive_denies_non_member(self):
        led = self._sample_ledger()
        store = k.KnowledgeStore(led)
        store.record_assertion("a1", "SOL", 0, 2406.0, {"settled": "A"})
        arch = store.create_archive("sec-arch", "pol:sol", "restricted")
        store.store_in_archive("sec-arch", "a1", 2406.0)
        self.assertEqual(len(store.retrieve("sec-arch", "pol:sol", 2410.0)), 1)
        with self.assertRaises(k.AccessDeniedError):
            store.retrieve("sec-arch", "pol:mars", 2410.0)


if __name__ == "__main__":
    unittest.main()
