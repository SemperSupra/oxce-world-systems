import copy,unittest
from tools.payoff_oracle import compute
from tools.compare_payoffs import compare
class Tests(unittest.TestCase):
 def test_valid(self):self.assertEqual(compare(compute(),compute())['rows'],12)
 def test_mutated_reward_rejected(self):
  x=compute();y=copy.deepcopy(x);y['rows'][0]['payoff_a_100']+=1
  with self.assertRaises(ValueError):compare(x,y)
 def test_missing_case_rejected(self):
  x=compute();y=copy.deepcopy(x);y['rows'].pop()
  with self.assertRaises(ValueError):compare(x,y)
 def test_duplicate_case_rejected(self):
  x=compute();y=copy.deepcopy(x);y['rows'][1]=copy.deepcopy(y['rows'][0])
  with self.assertRaises(ValueError):compare(x,y)
if __name__=='__main__':unittest.main()
