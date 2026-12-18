import copy
import unittest
from tools.offline_oracle import evaluate
from tools.compare import compare

class TestControls(unittest.TestCase):
    def test_exact_agreement(self):
        d=evaluate('fixture',2,0,2,2,True,'sequential','AB')
        self.assertTrue(compare({d['id']:d},{d['id']:copy.deepcopy(d)}))
    def test_injected_wrong_policy_detected(self):
        d=evaluate('fixture',2,0,2,2,True,'sequential','AB')
        invalid=copy.deepcopy(d)
        invalid['served_a']=0
        with self.assertRaises(ValueError):
            compare({d['id']:d},{d['id']:invalid})
    def test_injected_hidden_transfer_detected(self):
        d=evaluate('fixture',2,0,0,2,False,'sequential','AB')
        invalid=copy.deepcopy(d)
        invalid['served_b']=2
        with self.assertRaises(ValueError):
            compare({d['id']:d},{d['id']:invalid})
if __name__=='__main__':unittest.main()
