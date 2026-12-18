import copy
import json
from pathlib import Path
import tempfile
import os
import unittest
from tools import oracle
from tools.compare import load, compare
from tools.abstraction import shortest_distinguishing, run, visible
from tools.refinement import count_classes
from tools.policy import leakage, enforce_actor_view, execute, run as run_policies

ROOT=Path(__file__).resolve().parents[1]
ROWS=ROOT/'receipts'/'go-rows.jsonl'
ORACLE=ROOT/'receipts'/'python-rows.jsonl'

def with_edit(mutator):
    rows=[json.loads(line) for line in ROWS.read_text().splitlines()]
    mutator(rows)
    f=tempfile.NamedTemporaryFile(mode='w+', encoding='utf-8',delete=False)
    for r in rows:
        f.write(json.dumps(r)+'\n')
    f.close()
    return Path(f.name)

class R14Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table=load(ROWS)

    def test_strict_independent_go_python(self):
        self.assertEqual(compare(ROWS,ORACLE)['cells'],192)

    def test_reject_modified_event(self):
        p=with_edit(lambda rows: rows[0]['events'].append('refund'))
        try:
            with self.assertRaises(ValueError): compare(ROWS,p)
        finally:p.unlink()

    def test_reject_missing_case(self):
        p=with_edit(lambda rows:rows.pop())
        try:
            with self.assertRaises(ValueError):load(p)
        finally:p.unlink()

    def test_reject_duplicate_case(self):
        p=with_edit(lambda rows:rows.append(copy.deepcopy(rows[0])))
        try:
            with self.assertRaises(ValueError):load(p)
        finally:p.unlink()

    def test_reject_duplicate_json_key(self):
        fd, name = tempfile.mkstemp()
        os.close(fd)
        p=Path(name)
        try:
            original=ROWS.read_text()
            p.write_text(original.replace('"fuel":0','"fuel":0,"fuel":0',1))
            with self.assertRaises(ValueError):load(p)
        finally:p.unlink()

    def test_reject_forged_initial_state(self):
        p=with_edit(lambda rows:rows[0]['state'].__setitem__('stock',1))
        try:
            with self.assertRaises(ValueError):load(p)
        finally:p.unlink()

    def test_refinement_crosschecks_bfs(self):
        report=run(self.table)
        for name,acts in [('passive_tick',('tick',)),('active_tick_delivery',('tick','deliver'))]:
            alt=count_classes(self.table,acts)
            self.assertEqual(report[name]['minimum_observational_state_classes'],alt['classes'])
        self.assertEqual(report['passive_tick']['minimum_observational_state_classes'],30)
        self.assertEqual(report['active_tick_delivery']['minimum_observational_state_classes'],39)
        self.assertIn(4,report['active_tick_delivery']['distinguishable_by_steps'])

    def test_shortest_counterexample_is_minimal(self):
        a={'fuel':0,'stock':0,'low':False,'excess':0,'status':'REFUELLING'}
        b={**a,'excess':1}
        w=shortest_distinguishing(self.table,a,b,('tick','deliver'))
        self.assertEqual(len(w),4)
        self.assertEqual(w,['deliver','tick','deliver','tick'])
        self.assertIsNone(shortest_distinguishing(self.table,a,b,('tick',)))

    def test_observer_public_policies(self):
        for name in ('constant_tick','public_supply'):
            self.assertEqual(enforce_actor_view(name)['leaking_state_pairs'],0)
        for name in ('privileged_low','privileged_excess'):
            with self.assertRaises(ValueError):enforce_actor_view(name)
            self.assertEqual(leakage(name)['leaking_state_pairs'],64)

    def test_actor_information_contract(self):
        r=run_policies(self.table)
        self.assertEqual(r['public_policies_compliant'],2)
        self.assertEqual(r['privileged_policies_correctly_rejected'],2)
        self.assertEqual(r['policies']['public_supply']['three_step_result']['shortage_events'],0)

if __name__=='__main__':unittest.main()
