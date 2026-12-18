import json,unittest
from pathlib import Path
from oracle import compute
G=json.loads((Path(__file__).parent.parent/"r16/fixtures/geometry.json").read_text())
class Tests(unittest.TestCase):
 def scenario(self,branching=True,max_leg_ly=11):
  return {"geometry":G,"branching":branching,"max_leg_ly":max_leg_ly,"speed_c":2,"maturation_years":15,
          "launch_interval_years":5,"start_year":2400,"end_year":2470}
 def test_branching(self):
  a=compute(self.scenario(True));b=compute(self.scenario(False))
  self.assertIn("G",[c["id"] for c in a["colonies"]]);self.assertNotIn("G",[c["id"] for c in b["colonies"]])
  self.assertGreater(a["settled"],b["settled"])
 def test_null_range(self):
  for mode in (False,True):self.assertEqual(compute(self.scenario(mode,0))["settled"],0)
 def test_invalid_factors(self):
  a=self.scenario();a["speed_c"]=0
  with self.assertRaises(ValueError):compute(a)
 def test_duplicate(self):
  a=self.scenario();a["geometry"]=dict(G);a["geometry"]["objects"]=list(G["objects"])+[dict(G["objects"][1])]
  with self.assertRaises(ValueError):compute(a)
if __name__=="__main__":unittest.main()
