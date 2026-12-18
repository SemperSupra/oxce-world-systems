import copy
import unittest
from reference import canonical, compare_rows, load

class ReferenceControls(unittest.TestCase):
    def test_exact_pinned_public_baseline(self):
        self.assertEqual(len(load()['rows']),12)
    def test_reject_modified_payoff(self):
        rows=copy.deepcopy(load()['rows']);rows[0]['payoff_a_100']+=1
        with self.assertRaises(ValueError):compare_rows(rows)
    def test_reject_missing_case(self):
        rows=load()['rows'][:-1]
        with self.assertRaises(ValueError):compare_rows(rows)
    def test_reject_order_changed(self):
        rows=load()['rows'].copy();rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaises(ValueError):compare_rows(rows)
    def test_verified_canonical(self):
        import hashlib
        self.assertEqual(hashlib.sha256(canonical(load())).hexdigest(),
           'c318997cd69f2d7ce38168082ad64b82fb95772c4f2e9c343c8e30cd8cbb73d8')

if __name__=='__main__':unittest.main()
