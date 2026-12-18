import json, tempfile, unittest
from pathlib import Path
from tools import abstraction

class ProjectionControls(unittest.TestCase):
    def test_digest_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.jsonl';p.write_text('{}\n')
            with self.assertRaises(ValueError):abstraction.load(p)
    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.jsonl';p.write_text('{"id":"a","id":"b"}\n')
            with self.assertRaises(ValueError):abstraction.load(p)
    def test_bad_nonfinite_value(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.jsonl';p.write_text('{"id":"a","fuel":NaN}\n')
            with self.assertRaises(ValueError):abstraction.load(p)
    def test_complete_zero_alias(self):
        self.assertEqual(len(abstraction.PROJECTIONS['complete']),7)
        self.assertEqual(len(abstraction.PROJECTIONS['fuel_and_supply']),4)
