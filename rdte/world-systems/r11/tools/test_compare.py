from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from tools.compare import read_rows, compare

class StrictChecks(unittest.TestCase):
    def test_exact_capacity(self):
        from tools.oracle import records
        data=list(records())
        self.assertEqual(len(data),17496)
        self.assertEqual(len({r['id'] for r in data}),17496)
    def test_mutation_and_duplicate_failure(self):
        from tools.oracle import records
        first=next(records())
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'sample.jsonl'
            p.write_text(json.dumps(first)+'\n'+json.dumps(first)+'\n')
            with self.assertRaisesRegex(ValueError,'duplicate'):
                read_rows(p)
            broken={**first, 'ready':5}
            p.write_text(json.dumps(broken)+'\n')
            with self.assertRaisesRegex(ValueError,'readiness'):
                read_rows(p)
    def test_corrupted_event_rejected(self):
        from tools.oracle import records
        first=next(records())
        broken={**first, "events": ["t0:invent:illegal:1"]}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.jsonl'
            p.write_text(json.dumps(broken)+'\n')
            with self.assertRaisesRegex(ValueError, "event syntax"):
                read_rows(p)
    def test_undelivered_transfer(self):
        from tools.oracle import oracle
        s=oracle([0,0],[0,0,0],2,2,0,'before','F')
        self.assertEqual(s[2],2)
        self.assertEqual(s[3],0)
    def test_arrival_phase_intervention(self):
        from tools.oracle import oracle
        a=oracle([0,0],[0,0,0],1,1,0,'before','F')
        b=oracle([0,0],[0,0,0],1,1,0,'after','F')
        self.assertNotEqual(a[1],b[1])
    def test_order_intervention(self):
        from tools.oracle import oracle
        a=oracle([1,0],[0,0,2],0,2,0,'before','F')
        b=oracle([1,0],[0,0,2],0,2,0,'before','R')
        self.assertNotEqual(a[1],b[1])

if __name__=='__main__':unittest.main()
