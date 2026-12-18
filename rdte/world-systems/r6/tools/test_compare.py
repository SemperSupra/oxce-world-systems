import json,tempfile,unittest
from pathlib import Path
from tools.compare import compare
class ComparatorTest(unittest.TestCase):
    def test_reference(self):
        from tools.independent_oracle import run
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/'src.jsonl';src.write_text(''.join(json.dumps(o)+'\n' for o in run()))
            res=compare(src,src)
            self.assertEqual(res['rows'],4374)
    def test_fails_on_mutation(self):
        from tools.independent_oracle import run
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/'src.jsonl';dst=Path(t)/'dst.jsonl';arr=list(run())
            src.write_text(''.join(json.dumps(o)+'\n' for o in arr))
            arr[0]['events']=['0<-2:1'];dst.write_text(''.join(json.dumps(o)+'\n' for o in arr))
            with self.assertRaises(ValueError):compare(src,dst)
    def test_fails_on_missing_case(self):
        from tools.independent_oracle import run
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/'src.jsonl';dst=Path(t)/'dst.jsonl';arr=list(run())
            src.write_text(''.join(json.dumps(o)+'\n' for o in arr))
            dst.write_text(''.join(json.dumps(o)+'\n' for o in arr[:-1]))
            with self.assertRaises(ValueError):compare(src,dst)
if __name__=='__main__':unittest.main()
