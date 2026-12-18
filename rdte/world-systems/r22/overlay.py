#!/usr/bin/env python3
"""R22 public scenario-only environment gates composed with existing R18 3D event simulator."""
import argparse,hashlib,importlib.util,itertools,json,statistics,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"r21"))
from conditional import construct
from oracle import evaluate
spec=importlib.util.spec_from_file_location("r18_colony_oracle",ROOT/"r18/oracle.py")
r18=importlib.util.module_from_spec(spec);spec.loader.exec_module(r18)
POLICIES=("unfiltered","industrial","eco_protect","contained_outpost")
SAMPLE_INDICES=(0,5,12,25,40,60,85,110,128,129,130)
def outcomes(manifest,index):
    cases=construct(manifest)
    available={}
    for record in manifest["planets"]:
        matched=[x for x in cases if x["id"].startswith(record["planet"]+"-case-")]
        if not matched:
            continue
        if index>=len(matched):raise ValueError("case index out of range")
        result=evaluate(matched[index])
        if result["life_presence"]!="UNKNOWN":raise AssertionError("unearned life claim")
        host=record["host"]
        if host in available:raise ValueError("multiple named planets per host not yet supported; aggregation required")
        available[host]=result
    return available
def eligible(geom,profiles,policy):
    if policy not in POLICIES:raise ValueError("unknown policy")
    ids=[]
    for site in geom["objects"]:
        if site["id"]==geom["origin"]:continue
        outcome=profiles.get(site["id"])
        if policy=="unfiltered":
            ids.append(site["id"])
        elif outcome is not None:
            if policy=="industrial" and outcome["extractive_industry_envelope"]:
                ids.append(site["id"])
            elif policy=="eco_protect" and outcome["extractive_industry_envelope"] and not any(
                outcome[k] for k in ("subsurface_chemical_energy_envelope","surface_phototrophy_envelope","complex_foodweb_envelope")):
                ids.append(site["id"])
            elif policy=="contained_outpost" and outcome["contained_outpost_envelope"]:
                ids.append(site["id"])
    return sorted(ids)
def run(geo_path,property_path,go_binary,out):
    geom=json.loads(Path(geo_path).read_text());m=json.loads(Path(property_path).read_text())
    if geom["schema"]!="synthetic.stellar-route.v1" or m["schema"]!="public-astro-planet-parameters.r21.v1":
        raise ValueError("source schema mismatch")
    hosts=set(s["id"] for s in geom["objects"] if s["id"]!=geom["origin"])
    recordhosts=set(p["host"] for p in m["planets"])
    if hosts!=recordhosts:raise ValueError("positions and physical records not host-complete")
    allrows=[];counts={p:dict(rows=0,settled=0,matured=0,cairn_mature=0,eligible=0) for p in POLICIES}
    for idx in SAMPLE_INDICES:
        profiles=outcomes(m,idx)
        for policy,leg,speed,branch,lagmode in itertools.product(POLICIES,(35,1500),(10,20,50),(False,True),("fixed15","fixed30","surrogate_mean")):
            good=eligible(geom,profiles,policy)
            if lagmode=="fixed15":lag=15
            elif lagmode=="fixed30":lag=30
            else:
                available=[profiles[s]["industrial_maturation_years"] for s in good if s in profiles]
                lag=round(statistics.mean(available)) if available else 45
            scenario={"geometry":dict(geom,objects=[s for s in geom["objects"] if s["id"]==geom["origin"] or s["id"] in good]),
                "branching":branch,"max_leg_ly":leg,"speed_c":speed,"maturation_years":lag,
                "launch_interval_years":5,"start_year":2460,"end_year":2580}
            if len(scenario["geometry"]["objects"])<2:
                got={"settled":0,"matured":0,"colonies":[],"events":[]}
            else:
                expected=r18.compute(scenario)
                go_input=json.dumps(scenario,sort_keys=True,separators=(",",":"))
                proc=subprocess.run([go_binary,"/dev/stdin"],input=go_input,text=True,capture_output=True,timeout=10,check=True)
                got=json.loads(proc.stdout)
                if got!=expected:raise AssertionError("R18 Go/Python result diverged")
                if got["settled"]!=len(got["events"]):raise AssertionError("event/colony mismatch")
                if any(e["arrive"]>2580 for e in got["events"]):raise AssertionError("arrival after cutoff")
            cairn=next((x for x in got["colonies"] if x["id"]=="Kepler-442"),None)
            result={"environment_index":idx,"policy":policy,"max_leg_ly":leg,"speed_c":speed,
                    "branching":branch,"maturation_policy":lagmode,"global_maturation_years":lag,
                    "eligible_hosts":len(good),"settled":got["settled"],"matured":got["matured"],
                    "cairn_arrived":None if cairn is None else cairn["arrived"],
                    "cairn_mature_by_2580":bool(cairn is not None and cairn["mature"]<=2580),
                    "events_sha256":hashlib.sha256(json.dumps(got.get("events",[]),sort_keys=True,separators=(",",":")).encode()).hexdigest()}
            allrows.append(result);cnt=counts[policy];cnt["rows"]+=1;cnt["settled"]+=got["settled"]
            cnt["matured"]+=got["matured"];cnt["eligible"]+=len(good)
            cnt["cairn_mature"]+=int(result["cairn_mature_by_2580"])
    for policy,stat in counts.items():
        stat["mean_settled"]=round(stat["settled"]/stat["rows"],4)
        stat["mean_eligible"]=round(stat["eligible"]/stat["rows"],4)
    if len(allrows)!=11*4*2*3*2*3:raise AssertionError("DOE design incomplete")
    if len(set((x["environment_index"],x["policy"],x["max_leg_ly"],x["speed_c"],x["branching"],x["maturation_policy"]) for x in allrows))!=len(allrows):
        raise AssertionError("duplicate DOE cell")
    receipt={"schema":"public.r22.environment-coupled-expansion.v1",
      "status":"PASS_INDEPENDENT_CONDITIONAL_ENVIRONMENT_COUPLING",
      "planetary_source_sha256":m["source_sha256"],
      "geometry_file_sha256":hashlib.sha256(Path(geo_path).read_bytes()).hexdigest(),
      "cells":len(allrows),"model_missing_hosts":sorted(hosts-set(outcomes(m,0))),
      "counts":counts,
      "complete_row_sha256":hashlib.sha256(json.dumps(allrows,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
      "limitations":["planet environment, minerals, radiation, weather and life presence NOT observed",
       "only 8 cataloged hosts and subset of known stars",
       "R18 uses a global maturation surrogate, not validated per-planet industrial causality",
       "contained outpost branching is an optimistic upper bound: not every outpost can construct ships",
       "potential biosphere review policy is hypothetical, not automatic legal restriction",
       "no native game or canon promotion"],
      "rows":allrows}
    Path(out).write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:receipt[k] for k in ("status","cells","model_missing_hosts","counts")},sort_keys=True))
    return receipt
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--geometry",required=True);p.add_argument("--properties",required=True);p.add_argument("--go",required=True);p.add_argument("--out",required=True)
    a=p.parse_args();run(a.geometry,a.properties,a.go,a.out)
