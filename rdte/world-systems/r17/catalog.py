#!/usr/bin/env python3
"""Read only public NASA TAP data and derive an R16 3D position fixture."""
import argparse,csv,hashlib,io,json,math,urllib.parse,urllib.request
from datetime import datetime,timezone
from pathlib import Path
PC_TO_LY=3.261563777
TAP="https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
COLS=("pl_name","hostname","ra","dec","sy_dist","sy_disterr1","sy_disterr2")
def targets(path):
    d=json.loads(Path(path).read_text(encoding="utf-8")); names=d.get("planet_names")
    if d.get("schema")!="public-astro-target-list.v1" or not isinstance(names,list) or not 1<=len(names)<=24:
        raise ValueError("invalid target file")
    if len(set(names))!=len(names) or any(not isinstance(n,str) or not 2<=len(n)<=80 or any(not(c.isalnum() or c in " -+.'_" ) for c in n) for n in names):
        raise ValueError("invalid target name or duplicates")
    return names
def url(names):
    q="select "+",".join(COLS)+" from pscomppars where pl_name in ("+",".join("'"+n.replace("'","''")+"'" for n in names)+")"
    return TAP+"?"+urllib.parse.urlencode({"query":q,"format":"csv"})
def val(row,key,required=True):
    s=row.get(key)
    if s is None or s.strip()=="":
        if required: raise ValueError("missing "+key)
        return None
    v=float(s)
    if not math.isfinite(v): raise ValueError("nonfinite "+key)
    return v
def parse(raw,wanted):
    if not 30<=len(raw)<=2000000:raise ValueError("bad response size")
    r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if set(r.fieldnames or [])!=set(COLS):raise ValueError("wrong CSV schema")
    seen=set();hosts={}
    for row in r:
        if None in row:raise ValueError("CSV overflow")
        name,host=row["pl_name"].strip(),row["hostname"].strip()
        if name not in wanted or name in seen or not host or len(host)>100:
            raise ValueError("unexpected/duplicate planet or invalid host")
        seen.add(name)
        ra,dec,pc=(val(row,k) for k in ("ra","dec","sy_dist"))
        if not 0<=ra<360 or not -90<=dec<=90 or not 0<pc<=1e6/PC_TO_LY:
            raise ValueError("coordinate out of range")
        hi,lo=val(row,"sy_disterr1",False),val(row,"sy_disterr2",False)
        if (hi is not None and hi<0) or (lo is not None and lo>0):
            raise ValueError("invalid asymmetric distance errors")
        if host in hosts:
            prior=hosts[host]
            if abs(prior["distance_pc"]-pc)>0.001 or abs(prior["ra_deg"]-ra)>0.001 or abs(prior["dec_deg"]-dec)>0.001:
                raise ValueError("conflicting host measurements")
            prior["planets"].append(name)
        else:
            hosts[host]={"host":host,"planets":[name],"ra_deg":ra,"dec_deg":dec,"distance_pc":pc,
                "distance_ly":pc*PC_TO_LY,"err_high_pc":hi,"err_low_pc":lo,
                "uncertainty":"reported" if hi is not None and lo is not None else "missing"}
    if set(wanted)!=seen:raise ValueError("missing requested confirmed planet: "+repr(sorted(set(wanted)-seen)))
    if len(hosts)<2:raise ValueError("not enough distinct hosts")
    ordered=[hosts[k] for k in sorted(hosts)]
    geom={"schema":"synthetic.stellar-route.v1","max_leg_ly":35.0,"origin":"SOL","destination":ordered[0]["host"],
          "objects":[{"id":"SOL","ra_deg":0.0,"dec_deg":0.0,"distance_ly":0.0}]+
          [{"id":x["host"],"ra_deg":x["ra_deg"],"dec_deg":x["dec_deg"],"distance_ly":x["distance_ly"]} for x in ordered]}
    return ordered,geom
def fetch(u):
    request=urllib.request.Request(u,headers={"User-Agent":"WorldSystems-R17-public-science/1.0","Accept":"text/csv"})
    with urllib.request.urlopen(request,timeout=35) as res:
        if res.status!=200:raise ValueError("bad TAP status")
        raw=res.read(2000001)
    if len(raw)>2000000:raise ValueError("oversized NASA response")
    return raw
def main():
    p=argparse.ArgumentParser()
    s=p.add_mutually_exclusive_group(required=True);s.add_argument("--fetch",action="store_true");s.add_argument("--offline")
    p.add_argument("--targets",required=True);p.add_argument("--out",required=True)
    a=p.parse_args();wanted=targets(a.targets);endpoint=url(wanted)
    raw=fetch(endpoint) if a.fetch else Path(a.offline).read_bytes()
    hosts,geom=parse(raw,wanted)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    (out/"source.csv").write_bytes(raw)
    (out/"geometry.json").write_text(json.dumps(geom,sort_keys=True,indent=2)+"\n")
    receipt={"schema":"public-astro-nasa-position-receipt.v1","source":endpoint if a.fetch else "original fictional control",
             "retrieved_utc":datetime.now(timezone.utc).isoformat(),"source_sha256":hashlib.sha256(raw).hexdigest(),
             "requested":len(wanted),"hosts":hosts,"uncertainty_missing":[h["host"] for h in hosts if h["uncertainty"]=="missing"],
             "scope":"observed composite star positions; no Gaia independent validation, stellar motion, HZ or colonization"}
    (out/"manifest.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"status":"NASA_POSITIONS_INGESTED" if a.fetch else "SYNTHETIC_INGESTED","hosts":len(hosts),"sha256":receipt["source_sha256"]},sort_keys=True))
if __name__=="__main__":main()
