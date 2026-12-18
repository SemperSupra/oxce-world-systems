#!/usr/bin/env python3
"""Predeclared two-screen finite DOE; run independently in Go and Python."""
import hashlib,itertools,json,subprocess,sys
from pathlib import Path
from oracle import evaluate
def baseline():
 return dict(schema="scenario.planet-envelope.r20.v1",id="baseline",stellar_flux=1,gravity_earth=1,pressure_atm=1,albedo=.3,
 greenhouse_k=33,water_access=.7,geothermal=.8,nutrients=.8,radiation=.1,weather_delta_k=5,resources=.9,
 industrial_power=.9,oxygen_fraction=.21,toxicity=0,protected=False)
def construct():
 rows=[]
 # 3x3x3x2x2x2x2x2 = 864 climatic/ecological envelope cells
 factors=[("stellar_flux",(.35,1,1.6)),("gravity_earth",(.45,1,2.5)),("pressure_atm",(0,1,2)),
          ("water_access",(0,.65)),("geothermal",(.1,.9)),("nutrients",(.1,.85)),
          ("radiation",(.1,.85)),("weather_delta_k",(5,60))]
 for i,lev in enumerate(itertools.product(*(v for _,v in factors))):
  x=baseline();x.update({key:v for (key,_),v in zip(factors,lev)});x["id"]=f"eco-{i:04d}";rows.append(x)
 # Explicitly vary industrial resources/power/air toxicity/protection separately
 factors2=[("resources",(.1,.9)),("industrial_power",(.1,.9)),("oxygen_fraction",(.02,.21)),
           ("toxicity",(0,.8)),("protected",(False,True))]
 for i,lev in enumerate(itertools.product(*(v for _,v in factors2))):
  x=baseline();x.update({key:v for (key,_),v in zip(factors2,lev)});x["id"]=f"industrial-{i:04d}";rows.append(x)
 # Controls: airless sterile, ocean-like, subsurface chemical and irradiated cases
 a=baseline();a["id"]="control-reference";rows.append(a)
 a=baseline();a.update(id="control-dry-airless",pressure_atm=0,water_access=0,geothermal=0,nutrients=0);rows.append(a)
 a=baseline();a.update(id="control-cold-subsurface",stellar_flux=.2,greenhouse_k=0,pressure_atm=.1,oxygen_fraction=0);rows.append(a)
 a=baseline();a.update(id="control-radiated",radiation=.95);rows.append(a)
 return rows
def count(rows,key):return sum(r[key] is True for r in rows)
def run(go_binary,path):
 cases=construct()
 if len(cases)!=900 or len(set(c["id"] for c in cases))!=900:raise AssertionError("DOE design lost coverage")
 data="".join(json.dumps(c,sort_keys=True,separators=(",",":"))+"\n" for c in cases)
 proc=subprocess.run([go_binary],input=data,text=True,capture_output=True,timeout=60,check=True)
 go=[json.loads(line) for line in proc.stdout.splitlines()]
 py=[evaluate(c) for c in cases]
 if go!=py:raise AssertionError("Go/Python complete outputs diverged")
 if count(py,"surface_phototrophy_envelope")>count(py,"persistent_surface_liquid"):
  raise AssertionError("photosynthesis without water")
 if count(py,"complex_foodweb_envelope")>count(py,"surface_phototrophy_envelope"):
  raise AssertionError("complex without productivity")
 if py[-3]["surface_liquid_window"] or py[-3]["subsurface_chemical_energy_envelope"]:
  raise AssertionError("dry airless control incorrectly permissive")
 if not py[-2]["subsurface_chemical_energy_envelope"] or py[-2]["persistent_surface_liquid"]:
  raise AssertionError("cold subsurface negative/positive control incorrect")
 if any(r["life_presence"]!="UNKNOWN" for r in py):raise AssertionError("unearned life claim")
 fields=["surface_liquid_window","persistent_surface_liquid","subsurface_chemical_energy_envelope",
         "surface_phototrophy_envelope","complex_foodweb_envelope","baseline_human_open_air",
         "contained_outpost_envelope","extractive_industry_envelope"]
 receipt={"schema":"public.r20.planet-envelope-doe.v1","status":"PASS_INDEPENDENT_ASSUMPTION_ENVELOPES_ONLY",
 "cells":len(py),"experiment_units":"900 complete parameter scenarios; outcomes are heuristic","source_inputs_sha256":hashlib.sha256(data.encode()).hexdigest(),
 "complete_results_sha256":hashlib.sha256("".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in py).encode()).hexdigest(),
 "all_counts":{k:count(py,k) for k in fields},
 "ecological_counts":{k:count(py[:864],k) for k in fields},
 "industrial_counts":{k:count(py[864:896],k) for k in fields},
 "controls":{r["id"]:r for r in py[-4:]},
 "limits":["synthetic assumption ranges, not measured exoplanet atmospheres or climates",
 "no climate general circulation model","no abiogenesis probability or evidence of extraterrestrial life",
 "not a verified industrial or ecological simulation","no automatic canon promotion"]}
 Path(path).write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
 print(json.dumps({k:receipt[k] for k in ["status","cells","ecological_counts","industrial_counts"]},sort_keys=True))
if __name__=="__main__":
 if len(sys.argv)!=3:raise SystemExit("usage: sweep.py go-executable receipt.json")
 run(sys.argv[1],sys.argv[2])
