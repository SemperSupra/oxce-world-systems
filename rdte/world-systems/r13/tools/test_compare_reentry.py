import json,tempfile,unittest
from pathlib import Path
from tools import compare_reentry,reentry_oracle

class ReentryControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=list(reentry_oracle.run())
    def twin_files(self,mutation=None):
        context=tempfile.TemporaryDirectory();self.addCleanup(context.cleanup)
        a=Path(context.name)/'a.jsonl';b=Path(context.name)/'b.jsonl'
        rows=[dict(x) for x in self.rows]
        if mutation:mutation(rows)
        a.write_text('\n'.join(json.dumps(x,separators=(',',':'),sort_keys=True) for x in self.rows)+'\n')
        b.write_text('\n'.join(json.dumps(x,separators=(',',':'),sort_keys=True) for x in rows)+'\n')
        return a,b
    def test_complete_replay(self):
        a,b=self.twin_files();r=compare_reentry.compare(a,b)
        self.assertEqual((r['rows'],r['counts']['held_status_changes']),(540,0))
    def test_changed_status_rejected(self):
        def change(rows):rows[0]['status']='REPAIRS'
        a,b=self.twin_files(change)
        with self.assertRaises(ValueError):compare_reentry.compare(a,b)
    def test_missing_case_rejected(self):
        a,b=self.twin_files(lambda rows:rows.pop())
        with self.assertRaises(ValueError):compare_reentry.compare(a,b)
    def test_duplicate_case_rejected(self):
        a,b=self.twin_files(lambda rows:rows.append(rows[0]))
        with self.assertRaises(ValueError):compare_reentry.compare(a,b)
    def test_illegal_trace_rejected(self):
        def change(rows):rows[0]['transitions']=['X:READY>OUT']
        a,b=self.twin_files(change)
        with self.assertRaises(ValueError):compare_reentry.compare(a,b)
    def test_unknown_factor_rejected(self):
        def change(rows):rows[0]['input']=dict(rows[0]['input'],hidden='secret')
        a,b=self.twin_files(change)
        with self.assertRaises(ValueError):compare_reentry.compare(a,b)
