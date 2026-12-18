import unittest
from oracle import evaluate
def baseline():
 return dict(schema="scenario.planet-envelope.r20.v1",id="earth-analogue",stellar_flux=1,gravity_earth=1,pressure_atm=1,albedo=.3,
 greenhouse_k=33,water_access=.7,geothermal=.8,nutrients=.8,radiation=.1,weather_delta_k=5,resources=.9,
 industrial_power=.9,oxygen_fraction=.21,toxicity=0,protected=False)
class ModelTests(unittest.TestCase):
 def test_temperate_envelope(self):
  x=evaluate(baseline())
  self.assertTrue(x["persistent_surface_liquid"])
  self.assertTrue(x["surface_phototrophy_envelope"])
  self.assertTrue(x["complex_foodweb_envelope"])
  self.assertTrue(x["baseline_human_open_air"])
  self.assertEqual(x["life_presence"],"UNKNOWN")
 def test_ice_biochemistry(self):
  a=baseline();a.update(stellar_flux=.2,pressure_atm=.1,greenhouse_k=0)
  x=evaluate(a)
  self.assertTrue(x["subsurface_chemical_energy_envelope"])
  self.assertFalse(x["persistent_surface_liquid"])
 def test_protection(self):
  a=baseline();a["protected"]=True
  self.assertFalse(evaluate(a)["extractive_industry_envelope"])
 def test_missing_and_invalid(self):
  for key in ["gravity_earth","oxygen_fraction","pressure_atm"]:
   a=baseline();a.pop(key)
   with self.subTest(key=key),self.assertRaises(ValueError):evaluate(a)
  a=baseline();a["pressure_atm"]=-1
  with self.assertRaises(ValueError):evaluate(a)
  a=baseline();a["nutrients"]=2
  with self.assertRaises(ValueError):evaluate(a)
if __name__=="__main__":unittest.main()
