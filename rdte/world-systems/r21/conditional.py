#!/usr/bin/env python3
"""Conditional public planet scenarios. No atmospheric measurements or life detection claimed."""
import argparse,hashlib,json,math,random,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"r20"))
from oracle import evaluate
def baseline(planet,idx,flux,gravity):
 return dict(schema="scenario.planet-envelope.r20.v1",id=f"{planet['planet']}-case-{idx:03d}",
  stellar_flux=flux,gravity_earth=gravity,pressure_atm=1,albedo=.3,greenhouse_k=33,
  water_access=.7,geothermal=.8,nutrients=.8,radiation=.1,weather_delta_k=5,
  resources=.9,industrial_power=.9,oxygen_fraction=.21,toxicity=0,protected=False)
def construct(manifest):
 if manifest["schema"]!="public-astro-planet-parameters.r21.v1" or not manifest["planets"]:raise ValueError("wrong source schema")
 rows=[]
 for p in manifest["planets"]:
  flux=p["stellar_flux_solar"]
  grav=p["gravity_earth_nominal"]
  seed=int(hashlib.sha256(p["planet"].encode()).hexdigest()[:10],16)+20261212
  rng=random.Random(seed)
  if flux is not None and not 0<flux<=5:continue
  if grav is not None and not 0<grav<=5:continue
  for i in range(128):
   f=flux if flux is not None else rng.choice([.35,1,1.6])
   g=grav if grav is not None else rng.choice([.6,1,2])
   x=baseline(p,i,f,g)
   x.update(pressure_atm=rng.choice([0,.2,1,2]),albedo=rng.choice([.1,.3,.6]),
     greenhouse_k=rng.choice([0,33,75,140]),water_access=rng.choice([.05,.4,.8]),
     geothermal=rng.choice([.2,.8]),nutrients=rng.choice([.2,.8]),
     radiation=rng.choice([.2,.85]),weather_delta_k=rng.choice([5,30,80]),
     resources=rng.choice([.2,.8]),industrial_power=rng.choice([.2,.8]),
     oxygen_fraction=rng.choice([.03,.21]),toxicity=rng.choice([0,.5]),
     protected=rng.choice([False,True]))
   rows.append(x)
  # Counterfactual permissive control: tune greenhouse to a hypothetical mean 288K
  f=flux if flux is not None else 1
  g=grav if grav is not None else 1
  x=baseline(p,128,f,g)
  eq=278.5*(f*(1-.3))**.25
  x["greenhouse_k"]=min(180,max(0,288-eq))
  rows.append(x)
  # Subsurface chemotrophy can remain possible without surface liquid.
  x=baseline(p,129,f,g)
  x.update(albedo=.8,pressure_atm=.1,greenhouse_k=0,water_access=.9,geothermal=.9,nutrients=.9,
           radiation=.9,oxygen_fraction=0,weather_delta_k=70,protected=True)
  rows.append(x)
  x=baseline(p,130,f,g)
  x.update(pressure_atm=0,water_access=0,geothermal=0,nutrients=0,resources=.2,industrial_power=.2)
  rows.append(x)
 return rows
KEYS=["surface_liquid_window","persistent_surface_liquid","subsurface_chemical_energy_envelope",
      "surface_phototrophy_envelope","complex_foodweb_envelope","baseline_human_open_air",
      "contained_outpost_envelope","extractive_industry_envelope"]
def run(manifest_file,go,out):
 m=json.loads(Path(manifest_file).read_text());rows=construct(m)
 if not rows or len(set(r["id"] for r in rows))!=len(rows):raise ValueError("empty or duplicated scenario design")
 data="".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in rows)
 proc=subprocess.run([go],input=data,text=True,capture_output=True,timeout=80,check=True)
 actual=[json.loads(line) for line in proc.stdout.splitlines()]
 predicted=[evaluate(r) for r in rows]
 if actual!=predicted:raise AssertionError("Go/Python environmental results diverged")
 if any(x["life_presence"]!="UNKNOWN" for x in actual):raise AssertionError("life overclaim")
 findings=[]
 for p in m["planets"]:
  subset=[x for x in actual if x["id"].startswith(p["planet"]+"-case-")]
  if not subset:findings.append({"planet":p["planet"],"status":"outside_r20_experimental_physical_envelope"});continue
  anchors=subset[-3:]
  if anchors[-1]["subsurface_chemical_energy_envelope"] or anchors[-1]["surface_liquid_window"]:
   raise AssertionError("dry control false accept")
  findings.append({"planet":p["planet"],"host":p["host"],"sampled_scenarios":len(subset),
   "gravity_earth_nominal":p["gravity_earth_nominal"],"gravity_status":p["gravity_status"],
   "stellar_flux_solar":p["stellar_flux_solar"],"flux_status":p["flux_status"],
   "counts":{k:sum(r[k] is True for r in subset) for k in KEYS},
   "favorable_counterfactual":{k:anchors[0][k] for k in KEYS},
   "subsurface_counterfactual":{k:anchors[1][k] for k in KEYS},
   "life_status":"UNKNOWN",
   "assumptions":"Atmosphere, water, weather, radiation, geothermal heat, resources, power, nutrients and protection all hypothetical"})
 result={"schema":"public.r21.conditional-planet-scenarios.v1",
   "status":"PASS_INDEPENDENT_NASA_CONDITIONED_ENVIRONMENT_ENVELOPES",
   "NASA_source_sha256":m["source_sha256"],"scenarios":len(rows),
   "input_sha256":hashlib.sha256(data.encode()).hexdigest(),
   "full_result_sha256":hashlib.sha256("".join(json.dumps(v,sort_keys=True,separators=(",",":"))+"\n" for v in predicted).encode()).hexdigest(),
   "planet_results":findings,
   "limits":["composite NASA parameters, not a self-consistent climate inference",
     "not independent atmosphere/weather/mineral measurements",
     "not probability of extraterrestrial life",
     "counterfactual conditioned on speculative parameters, not a claim of occupied biospheres",
     "not industrial/economic expansion simulation or historical canon"]}
 Path(out).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"status":result["status"],"scenarios":len(rows),"summary":[{"planet":x["planet"],"potential_complex":x.get("counts",{}).get("complex_foodweb_envelope",0),"potential_chemical":x.get("counts",{}).get("subsurface_chemical_energy_envelope",0)} for x in findings]},sort_keys=True))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--manifest",required=True);parser.add_argument("--go",required=True);parser.add_argument("--out",required=True)
 args=parser.parse_args();run(args.manifest,args.go,args.out)
