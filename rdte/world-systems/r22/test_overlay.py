import unittest
from overlay import eligible,outcomes
def geometry():
 return {"origin":"SOL","objects":[{"id":"SOL"},{"id":"A"},{"id":"B"},{"id":"C"}]}
def e(industrial=True,chemical=False,outpost=True):
 return {"extractive_industry_envelope":industrial,"contained_outpost_envelope":outpost,
 "subsurface_chemical_energy_envelope":chemical,"surface_phototrophy_envelope":False,"complex_foodweb_envelope":False}
class Controls(unittest.TestCase):
 def test_unfiltered(self):
  self.assertEqual(eligible(geometry(),{},"unfiltered"),["A","B","C"])
 def test_extraction_and_protection(self):
  p={"A":e(True,False),"B":e(True,True),"C":e(False,False)}
  self.assertEqual(eligible(geometry(),p,"industrial"),["A","B"])
  self.assertEqual(eligible(geometry(),p,"eco_protect"),["A"])
  self.assertEqual(eligible(geometry(),p,"contained_outpost"),["A","B","C"])
 def test_missing_is_unknown_not_ineligible_biologically(self):
  p={"A":e()}
  self.assertEqual(eligible(geometry(),p,"industrial"),["A"])
  self.assertEqual(eligible(geometry(),p,"unfiltered"),["A","B","C"])
 def test_reject_policy(self):
  with self.assertRaises(ValueError):eligible(geometry(),{},"unknown")
if __name__=="__main__":unittest.main()
