import unittest
from pathlib import Path
from catalog import targets,url,parse,PC_TO_LY
HERE=Path(__file__).parent
class TestCatalog(unittest.TestCase):
 def setUp(self):
  self.wanted=targets(HERE/"fixtures/targets.json");self.raw=(HERE/"fixtures/positions.csv").read_bytes()
 def test_positive(self):
  hosts,geom=parse(self.raw,self.wanted)
  self.assertEqual(len(hosts),3);self.assertEqual(len(geom["objects"]),4)
  self.assertAlmostEqual(geom["objects"][1]["distance_ly"],10*PC_TO_LY)
  self.assertEqual(hosts[2]["uncertainty"],"missing")
 def test_url(self):
  self.assertIn("pscomppars",url(["Teegarden's Star b"]))
  self.assertIn("%27%27",url(["Teegarden's Star b"]))
 def test_missing(self):
  with self.assertRaises(ValueError):parse(self.raw.replace(b"Fictional-C b",b"Wrong b"),self.wanted)
 def test_invalid(self):
  for old,new in [(b"180,0,10",b"370,0,10"),(b"180,0,10",b"180,90.01,10"),(b"180,0,10",b"180,0,-1"),(b"180,0,10",b"nan,0,10")]:
   with self.subTest(new=new),self.assertRaises(ValueError):parse(self.raw.replace(old,new),self.wanted)
 def test_duplicate(self):
  with self.assertRaises(ValueError):parse(self.raw+self.raw.splitlines()[1]+b"\n",self.wanted)
 def test_schema(self):
  with self.assertRaises(ValueError):parse(self.raw.replace(b"sy_dist",b"distance"),self.wanted)
 def test_deduplicate_host(self):
  more=self.raw+b"Fictional-B c,Fictional-B,180,0,10,0.2,-0.2\n"
  hosts,_=parse(more,self.wanted+["Fictional-B c"])
  self.assertEqual(len(hosts),3);self.assertEqual(next(x for x in hosts if x["host"]=="Fictional-B")["planets"],["Fictional-B b","Fictional-B c"])
 def test_host_conflict(self):
  more=self.raw+b"Fictional-B c,Fictional-B,180,0,12,0.2,-0.2\n"
  with self.assertRaises(ValueError):parse(more,self.wanted+["Fictional-B c"])
if __name__=="__main__":unittest.main()
