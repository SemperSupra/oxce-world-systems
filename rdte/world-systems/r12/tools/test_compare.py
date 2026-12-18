"""Bounded negative/control tests independent of world implementation, stdlib only."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from tools import compare
from tools import refuel_oracle, priority_oracle

class StrictReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def write(self, name, objects):
        p = self.path / name
        p.write_text('\n'.join(json.dumps(obj,sort_keys=True) if isinstance(obj,dict) else obj for obj in objects)+('\n' if objects else ''))
        return str(p)

    def test_priority_baseline_and_mutation(self):
        case=next(priority_oracle.records())
        a=self.write('p1',[case]);b=self.write('p2',[case])
        old=compare.MODE_COUNTS['priority'];compare.MODE_COUNTS['priority']=1
        try:
            x=compare.evaluate(a,b,'priority')
            self.assertEqual(x['rows'],1)
            broken=copy.deepcopy(case);broken['status']='READY'
            m=self.write('broken',[broken])
            with self.assertRaisesRegex(ValueError,'mismatch'):
                compare.evaluate(a,m,'priority')
        finally:
            compare.MODE_COUNTS['priority']=old

    def test_duplicate_line_rejected(self):
        case=next(priority_oracle.records())
        d=self.write('duplicate',[case,case])
        with self.assertRaisesRegex(ValueError,'duplicate'):
            compare.rows(d,'priority')

    def test_duplicate_json_key_rejected(self):
        case=next(priority_oracle.records())
        d=self.write('dupe-key',[json.dumps(case)[:-1]+',"status":"READY"}'])
        with self.assertRaisesRegex(ValueError,'duplicate JSON key'):
            compare.rows(d,'priority')

    def test_missing_case_fails_closed(self):
        a=self.write('one',[next(priority_oracle.records())]);b=self.write('empty',[])
        with self.assertRaisesRegex(ValueError,'missing/extra'):
            compare.evaluate(a,b,'priority')

    def test_conservation_tampering_detected(self):
        case=next(priority_oracle.records())
        altered=copy.deepcopy(case);altered['stock'] += 1
        p=self.write('tampered',[altered])
        with self.assertRaisesRegex(ValueError,'conservation'):
            compare.rows(p,'priority')

    def test_unknown_event_rejected(self):
        case=next(priority_oracle.records())
        altered=copy.deepcopy(case);altered['events']=['mystery:teleport']
        with self.assertRaisesRegex(ValueError,'event syntax'):
            compare.rows(self.write('unexpected-event',[altered]),'priority')

    def test_forged_case_id_rejected(self):
        case=next(priority_oracle.records())
        altered=copy.deepcopy(case);altered['id']='m2/r2/f2/s2/e0/lfalse/wfalse'
        with self.assertRaisesRegex(ValueError,'mismatched case ID'):
            compare.rows(self.write('forged-id',[altered]),'priority')

    def test_no_arrival_phase_is_control(self):
        records=list(refuel_oracle.records())
        original=next(r for r in records if r['input']['cargo']==0 and r['input']['phase']=='before' and r['input']['order']=='F')
        paired=next(r for r in records if r['input']['cargo']==0 and r['input']['phase']=='after' and r['input']['order']=='F' and r['input']['stock']==original['input']['stock'] and r['input']['max']==original['input']['max'] and r['input']['rate']==original['input']['rate'] and r['input']['fuel']==original['input']['fuel'] and r['input']['low']==original['input']['low'])
        self.assertEqual((original['fuel'],original['status'],original['low']), (paired['fuel'],paired['status'],paired['low']))

    def test_unsupported_status_and_nonfinite_rejected(self):
        case=next(priority_oracle.records());altered=copy.deepcopy(case);altered['status']='MAGIC'
        with self.assertRaisesRegex(ValueError,'illegal status'):
            compare.rows(self.write('status',[altered]),'priority')
        s=json.dumps(case).replace('"stock": 0','"stock": NaN')
        with self.assertRaisesRegex(ValueError,'nonfinite'):
            compare.rows(self.write('nan',[s]),'priority')

if __name__=='__main__':unittest.main()
