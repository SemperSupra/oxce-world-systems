"""Fail-closed independent Go / Python R16 comparison for a public NASA positional snapshot."""
import json,sys
from pathlib import Path
def check(paths):
 g,p,geom,manifest=(json.loads(Path(x).read_text()) for x in paths)
 keys={"schema","points","pairs","edges","reachable","path"}
 if set(g)!=keys or set(p)!=keys or g!=p:raise ValueError("geometry oracles disagree or truncated fields")
 if g["points"]!=len(geom["objects"]) or g["points"]!=len(manifest["hosts"])+1 or g["pairs"]!=g["points"]*(g["points"]-1)//2:
  raise ValueError("counts disagree with source")
 return {"status":"PASS_PUBLIC_NASA_GEOMETRY_NOT_GAIA" if manifest["source"].startswith("https://") else "PASS_SYNTHETIC_GEOMETRY",
         "source_sha256":manifest["source_sha256"],"points":g["points"],"pairs":g["pairs"],"edges":g["edges"],
         "reachable":g["reachable"],"route":g["path"],"uncertainty_missing":manifest["uncertainty_missing"]}
if __name__=="__main__":
 if len(sys.argv)!=5:raise SystemExit("usage: compare.py go.json python.json geometry.json manifest.json")
 print(json.dumps(check(sys.argv[1:]),sort_keys=True))
