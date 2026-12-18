#!/usr/bin/env python3
"""Public observed-position + fictional transit sensitivity DOE; independently checked against R18 Go."""
import argparse,hashlib,itertools,json,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.parent/"r18"))
from oracle import compute

def sweep(go, geometry_path, manifest_path, raw_path, target, out):
    geom=json.loads(Path(geometry_path).read_text(encoding="utf-8"))
    manifest=json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    raw=Path(raw_path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest["source_sha256"]:
        raise ValueError("unmatched catalog snapshot")
    if len(geom["objects"])!=len(manifest["hosts"])+1 or target not in {x["id"] for x in geom["objects"]}:
        raise ValueError("wrong host list or target")
    rows=[];expected_count=3*3*4*3*2*2
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"scenario.json"
        for ready,speed,max_leg,lag,interval,branch in itertools.product((2440,2460,2480),(10,20,50),(35,150,500,1300),(15,30,50),(2,10),(False,True)):
            case={"geometry":geom,"branching":branch,"max_leg_ly":max_leg,"speed_c":speed,
                  "maturation_years":lag,"launch_interval_years":interval,"start_year":ready,"end_year":2580}
            path.write_text(json.dumps(case,sort_keys=True),encoding="utf-8")
            go_result=json.loads(subprocess.check_output([go,str(path)],text=True,timeout=10))
            py_result=compute(case)
            if go_result!=py_result:raise AssertionError("independent model disagreement: "+repr((ready,speed,max_leg,lag,interval,branch,go_result,py_result)))
            if go_result["settled"]!=len(go_result["events"]) or len(set(e["to"] for e in go_result["events"]))!=go_result["settled"]:
                raise AssertionError("event or settlement count inconsistent")
            target_settlement=next((x for x in go_result["colonies"] if x["id"]==target),None)
            rows.append({"ready_year":ready,"speed_c":speed,"max_leg_ly":max_leg,"maturation_years":lag,
                         "launch_interval_years":interval,"branching":branch,
                         "settled":go_result["settled"],"matured":go_result["matured"],
                         "target_arrival":target_settlement["arrived"] if target_settlement else None,
                         "target_mature":target_settlement["mature"] if target_settlement else None})
        negative={"geometry":geom,"branching":True,"max_leg_ly":0,"speed_c":20,
                  "maturation_years":30,"launch_interval_years":2,"start_year":2460,"end_year":2580}
        if compute(negative)["settled"]!=0:raise AssertionError("zero-range negative control")
    if len(rows)!=expected_count:raise AssertionError("DOE design incomplete")
    halves={str(b):[x for x in rows if x["branching"]==b] for b in (False,True)}
    totals={k:{"mean_settled":sum(r["settled"] for r in v)/len(v),
               "mean_matured":sum(r["matured"] for r in v)/len(v),
               "target_mature_2580_cases":sum(r["target_mature"] is not None and r["target_mature"]<=2580 for r in v)}
            for k,v in halves.items()}
    rc={"schema":"public.world-systems.r19-observed-position-doe.v1","status":"PASS_INDEPENDENT_NASA_POSITION_SYNTHETIC_EXPANSION",
        "source_sha256":manifest["source_sha256"],"source_kind":manifest["source"],"target":target,
        "host_count":len(manifest["hosts"]),"cells":len(rows),"results":totals,"rows":rows,
        "scope":"Real NASA estimated stellar positions but fictional FTL, unconstrained industrial founding and selected incomplete star systems; no Gaia or HZ qualification."}
    Path(out).write_text(json.dumps(rc,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in rc.items() if k not in ("rows","scope")},sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("go","geometry","manifest","raw","target","out"):p.add_argument("--"+x,required=True)
    a=p.parse_args()
    sweep(a.go,a.geometry,a.manifest,a.raw,a.target,a.out)
