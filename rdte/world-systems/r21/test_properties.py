import unittest
from pathlib import Path
from properties import process,query
ROOT=Path(__file__).parent
class Tests(unittest.TestCase):
 def setUp(self):
  self.names=["Fictional-A b","Fictional-B b","Fictional-C b"]
  self.raw=(ROOT/"fixtures/planet_params.csv").read_bytes()
 def test_positive_and_missing(self):
  rows=process(self.raw,self.names)
  self.assertEqual(len(rows),3)
  a,b,c=rows
  self.assertEqual(a["gravity_earth_nominal"],1)
  self.assertEqual(a["flux_status"],"cataloged")
  self.assertIsNone(b["gravity_earth_nominal"])
  self.assertEqual(c["best_mass_provenance"],"Msini")
  self.assertEqual(c["flux_status"],"inferred_from_luminosity_and_semimajor_axis_circular_orbit")
  self.assertEqual(c["surface_atmosphere"],"UNKNOWN")
  self.assertEqual(c["biosphere"],"UNKNOWN")
 def test_missing_planet(self):
  with self.assertRaises(ValueError):process(self.raw.replace(b"Fictional-C b",b"Wrong b"),self.names)
 def test_invalid_flux_and_radius(self):
  for old,new in ((b",1,1,255",b",1,-1,255"),(b",1,1,255",b",1,nan,255")):
   with self.subTest(new=new),self.assertRaises(ValueError):process(self.raw.replace(old,new),self.names)
 def test_duplicate(self):
  with self.assertRaises(ValueError):process(self.raw+self.raw.splitlines()[1]+b"\n",self.names)
 def test_schema(self):
  with self.assertRaises(ValueError):process(self.raw.replace(b"pl_bmassprov",b"massprov"),self.names)
 def test_query(self):
  self.assertIn("pscomppars",query(["Fictional-A b"]))
  self.assertIn("pl_bmassprov",query(["Fictional-A b"]))
if __name__=="__main__":unittest.main()
