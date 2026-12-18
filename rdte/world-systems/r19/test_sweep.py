import json,sys,unittest
from pathlib import Path
from sweep import compute
class Tests(unittest.TestCase):
 def setUp(self):
  self.geom=json.loads((Path(__file__).parent.parent/"r16/fixtures/geometry.json").read_text())
 def test_null_range_and_nofalse_late_arrival(self):
  x={"geometry":self.geom,"branching":True,"max_leg_ly":0,"speed_c":20,"maturation_years":30,
     "launch_interval_years":2,"start_year":2460,"end_year":2580}
  self.assertEqual(compute(x)["settled"],0)
  x["max_leg_ly"]=11
  a=compute(x)
  self.assertTrue(all(e["arrive"]<=2580 for e in a["events"]))
  self.assertEqual(len({e["to"] for e in a["events"]}),len(a["events"]))
 def test_no_negative_speed(self):
  x={"geometry":self.geom,"branching":False,"max_leg_ly":11,"speed_c":0,"maturation_years":30,
     "launch_interval_years":2,"start_year":2460,"end_year":2580}
  with self.assertRaises(ValueError):compute(x)
if __name__=="__main__":unittest.main()
