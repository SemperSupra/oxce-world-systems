"""Prove installed wheel source files match the Git blobs of the upstream pinned model."""
import hashlib,inspect,json
from pathlib import Path
import mesa
from mesa.examples.advanced.pd_grid import model,agents
WANT={'model':'bd30d2d1e2a1238c39009f8f65eff3f58a4ed87e','agents':'7178c9e48adec8a0facde26471e3b8ffc45400e9'}
assert mesa.__version__=='3.5.4'
out={}
for name,mod in [('model',model),('agents',agents)]:
 data=Path(inspect.getfile(mod)).read_bytes()
 blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
 if blob!=WANT[name]:raise RuntimeError(f'{name} source != pinned release: {blob}')
 out[name]=blob
print(json.dumps({'status':'PASS','mesa_version':mesa.__version__,'source_blobs':out},sort_keys=True))
