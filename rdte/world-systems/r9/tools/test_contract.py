import sys,unittest,importlib.util
from pathlib import Path
P=Path(__file__).with_name('netlogo_to_jsonl.py')
spec=importlib.util.spec_from_file_location('adapter',P)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class Contract(unittest.TestCase):
 def sample(self):return '000/000/r0/F|0,0,0|0,0,0|'
 def test_no_partial_population(self):
  with self.assertRaisesRegex(ValueError,'incomplete'):mod.convert(self.sample())
 def test_duplicate(self):
  with self.assertRaisesRegex(ValueError,'duplicate'):mod.convert(self.sample()+'\n'+self.sample())
 def test_illegal_radius(self):
  with self.assertRaisesRegex(ValueError,'illegal event'):mod.convert('010/010/r0/F|0,1,0|0,0,0|1<-0:1')
 def test_conservation(self):
  with self.assertRaisesRegex(ValueError,'law invalid'):mod.convert('010/010/r0/F|0,0,0|0,0,0|')
 def test_malformed(self):
  with self.assertRaisesRegex(ValueError,'columns'):mod.convert('bad')
if __name__=='__main__':unittest.main()
