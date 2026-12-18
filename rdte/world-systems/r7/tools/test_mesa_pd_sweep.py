import unittest
from tools.mesa_pd_sweep import run,trial
class Tests(unittest.TestCase):
 def test_repeat(self):
  self.assertEqual(trial(0,160,'Sequential'),trial(0,160,'Sequential'))
 def test_complete_preregistered_design(self):
  r,rows=run();self.assertEqual(r['episodes'],108);self.assertEqual(r['paired_treatment_sets'],36)
  self.assertEqual(r['initial_state_consistency'],'PASS')
  self.assertEqual(len(rows),108)
if __name__=='__main__': unittest.main()
