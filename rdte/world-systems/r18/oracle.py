#!/usr/bin/env python3
"""Independent 3D spherical-distance event scheduler. Public-original; accepts the
R16 synthetic fixture schema and the R34 real-neighborhood catalog schema."""
import json,math,sys
def compute(inp):
 geom=inp["geometry"];sites=geom["objects"];origin=geom["origin"]
 factor_keys=("max_leg_ly","speed_c","maturation_years","launch_interval_years","start_year","end_year")
 f={k:float(inp[k]) for k in factor_keys}
 if geom["schema"] not in ("synthetic.stellar-route.v1","real.neighborhood.v1") or not 2<=len(sites)<=128 or not all(math.isfinite(x) for x in f.values()) or f["max_leg_ly"]<0 or f["speed_c"]<=0 or f["maturation_years"]<0 or f["launch_interval_years"]<=0 or f["end_year"]<f["start_year"]:
  raise ValueError("invalid scenario")
 byid={}
 for p in sites:
  n,ra,dec,d=p["id"],p["ra_deg"],p["dec_deg"],p["distance_ly"]
  if not n or n in byid or not all(math.isfinite(x) for x in (ra,dec,d)) or not(0<=ra<360 and -90<=dec<=90 and 0<=d<=1000000):
   raise ValueError("invalid or duplicate site")
  byid[n]=p
 if origin not in byid or byid[origin]["distance_ly"]!=0:raise ValueError("invalid origin")
 def sep(a,b):
  a,b=byid[a],byid[b]
  ra=math.radians(a["ra_deg"]-b["ra_deg"])
  da,db=math.radians(a["dec_deg"]),math.radians(b["dec_deg"])
  ca=max(-1,min(1,math.sin(da)*math.sin(db)+math.cos(da)*math.cos(db)*math.cos(ra)))
  return math.sqrt(max(0,a["distance_ly"]**2+b["distance_ly"]**2-2*a["distance_ly"]*b["distance_ly"]*ca))
 def rnd(t):return math.floor(t*1000000+0.5)/1000000
 start=f["start_year"]
 colonies={origin:dict(id=origin,parent="",arrived=start,mature=start,next=start)}
 remaining=set(byid)-{origin};events=[]
 while remaining:
  options=[]
  for src,c in colonies.items():
   if not inp["branching"] and src!=origin:continue
   dep=max(c["mature"],c["next"])
   for dst in remaining:
    distance=sep(src,dst)
    if distance<1e-9 or distance>f["max_leg_ly"]+1e-9:continue
    arr=rnd(dep+rnd(distance/f["speed_c"]))
    if arr<=f["end_year"]:options.append((dep,arr,src,dst))
  if not options:break
  dep,arr,src,dst=min(options)
  colonies[src]["next"]=rnd(dep+f["launch_interval_years"])
  mat=rnd(arr+f["maturation_years"])
  colonies[dst]=dict(id=dst,parent=src,arrived=arr,mature=mat,next=mat)
  events.append(dict(from_=src,to=dst,depart=dep,arrive=arr,mature=mat))
  remaining.remove(dst)
 out_events=[{"from":e["from_"],"to":e["to"],"depart":e["depart"],"arrive":e["arrive"],"mature":e["mature"]} for e in events]
 out_col=[{k:v for k,v in c.items() if k!="next"} for _,c in sorted(colonies.items())]
 return {"schema":"public.world-systems.expansion.r18.v1","branching":inp["branching"],"settled":len(colonies)-1,
  "matured":sum(c["mature"]<=f["end_year"] for c in colonies.values() if c["id"]!=origin),
  "colonies":out_col,"events":out_events}
if __name__=="__main__":
 if len(sys.argv)!=2:raise SystemExit("usage: oracle.py scenario.json")
 with open(sys.argv[1]) as h:print(json.dumps(compute(json.load(h)),sort_keys=True))
