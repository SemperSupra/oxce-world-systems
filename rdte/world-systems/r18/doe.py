#!/usr/bin/env python3
"""Matched full-row parity DOE: central vs branching in a fictional 3D stellar fixture."""
import argparse,hashlib,itertools,json,os,subprocess,tempfile
from pathlib import Path
from oracle import compute
def run(go_binary,fixture,out):
 geom=json.loads(Path(fixture).read_text());result=[]
 with tempfile.TemporaryDirectory() as temp:
  p=Path(temp)/"case.json"
  for mode,limit,speed,lag,interval in itertools.product((False,True),(0,11,25),(1,2),(0,15),(5,10)):
   scenario={"geometry":geom,"branching":mode,"max_leg_ly":limit,"speed_c":speed,
             "maturation_years":lag,"launch_interval_years":interval,"start_year":2400,"end_year":2470}
   p.write_text(json.dumps(scenario,sort_keys=True))
   got=json.loads(subprocess.check_output([go_binary,str(p)],text=True,timeout=10))
   expected=compute(scenario)
   if got!=expected:raise AssertionError("independent result differs: "+repr((mode,limit,speed,lag,interval,got,expected)))
   if len({e["to"] for e in got["events"]})!=len(got["events"]) or got["settled"]!=len(got["events"]):
    raise AssertionError("duplicate or miscounted settlement")
   if limit==0 and got["settled"]!=0:raise AssertionError("zero-range negative control")
   result.append({"branching":mode,"max_leg_ly":limit,"speed_c":speed,"maturation_years":lag,
       "launch_interval_years":interval,"settled":got["settled"],"matured":got["matured"],
       "target_G":next((c["arrived"] for c in got["colonies"] if c["id"]=="G"),None),
       "event_sha256":hashlib.sha256(json.dumps(got,sort_keys=True,separators=(",",":")).encode()).hexdigest()})
  scenario={"geometry":geom,"branching":True,"max_leg_ly":11,"speed_c":2,
           "maturation_years":15,"launch_interval_years":5,"start_year":2400,"end_year":2470}
  g=compute(scenario)
  scenario["branching"]=False;c=compute(scenario)
  if "G" not in [x["id"] for x in g["colonies"]] or "G" in [x["id"] for x in c["colonies"]]:
   raise AssertionError("branching reference failed to expose 3D corridor")
 Path(out).write_text(json.dumps({"schema":"public.world-systems.r18-doe.v1","status":"PASS_INDEPENDENT_3D_SYNTHETIC_SETTLEMENT",
  "unit":"one full scenario; event rows nested observations","cells":len(result),
  "central_mean":sum(r["settled"] for r in result if not r["branching"])/24,
  "branch_mean":sum(r["settled"] for r in result if r["branching"])/24,
  "reference":{"central":c["settled"],"branching":g["settled"],"target_G_arrival":next(x["arrived"] for x in g["colonies"] if x["id"]=="G")},
  "rows":result},sort_keys=True,indent=2)+"\n")
 print(json.dumps({"status":"R18_DOE_PASS","cells":len(result),"central_mean":sum(r["settled"] for r in result if not r["branching"])/24,
 "branch_mean":sum(r["settled"] for r in result if r["branching"])/24,
 "reference":{"central":c["settled"],"branching":g["settled"]}},sort_keys=True))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--go",required=True);p.add_argument("--fixture",required=True);p.add_argument("--out",required=True)
 a=p.parse_args();run(a.go,a.fixture,a.out)
