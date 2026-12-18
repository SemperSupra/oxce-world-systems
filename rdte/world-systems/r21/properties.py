#!/usr/bin/env python3
"""Read actual NASA PSCompPars planetary parameters without inventing unknown weather or habitability."""
import argparse,csv,hashlib,io,json,math,sys,urllib.parse,urllib.request
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"r17"))
from catalog import targets
TAP="https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
COLS=("pl_name","hostname","pl_bmasse","pl_bmassprov","pl_rade","pl_insol","pl_eqt","pl_orbeccen","st_teff","st_lum","pl_orbsmax")
def query(names):
 sql="select "+",".join(COLS)+" from pscomppars where pl_name in ("+",".join("'"+n.replace("'","''")+"'" for n in names)+")"
 return TAP+"?"+urllib.parse.urlencode({"query":sql,"format":"csv"})
def val(row,key,minval=None,maxval=None):
 x=row.get(key)
 if x is None or x.strip()=="":return None
 z=float(x)
 if not math.isfinite(z) or (minval is not None and z<minval) or (maxval is not None and z>maxval):
  raise ValueError("invalid NASA numeric "+key)
 return z
def process(raw,wanted):
 if not 30<=len(raw)<=2000000:raise ValueError("unexpected CSV byte count")
 r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
 if set(r.fieldnames or [])!=set(COLS):raise ValueError("unexpected columns in NASA TAP")
 rows=[];names=set()
 for data in r:
  if None in data:raise ValueError("overflowed CSV")
  name,host=data["pl_name"].strip(),data["hostname"].strip()
  if name not in wanted or not host or name in names:raise ValueError("unrequested, blank or duplicate planet")
  names.add(name)
  m=val(data,"pl_bmasse",0.000001,1e7);rad=val(data,"pl_rade",0.000001,1e4)
  massprov=(data["pl_bmassprov"] or "").strip() or None
  ins=val(data,"pl_insol",0.0000001,1e8)
  eq=val(data,"pl_eqt",0.0000001,1e7)
  ecc=val(data,"pl_orbeccen",0,1)
  teff=val(data,"st_teff",0.000001,1e7)
  loglum=val(data,"st_lum",-20,20)
  sma=val(data,"pl_orbsmax",0.000001,1e7)
  grav=m/(rad*rad) if m is not None and rad is not None else None
  grad="best-mass-provenance-dependent" if grav is not None else "unknown"
  flux_source="cataloged" if ins is not None else "unknown"
  if ins is None and loglum is not None and sma is not None:
   ins=10**loglum/(sma*sma)
   if not math.isfinite(ins) or ins<=0:raise ValueError("invalid derived insolation")
   flux_source="inferred_from_luminosity_and_semimajor_axis_circular_orbit"
  records={"planet":name,"host":host,"best_mass_earth":m,"best_mass_provenance":massprov,
    "radius_earth":rad,"gravity_earth_nominal":grav,"gravity_status":grad,
    "stellar_flux_solar":ins,"flux_status":flux_source,
    "equilibrium_temperature_k_cataloged":eq,"eccentricity":ecc,"stellar_teff_k":teff,
    "stellar_log10_luminosity":loglum,"semimajor_axis_au":sma,
    "surface_atmosphere":"UNKNOWN","surface_weather":"UNKNOWN",
    "water_inventory":"UNKNOWN","mineral_resources":"UNKNOWN","biosphere":"UNKNOWN"}
  rows.append(records)
 if names!=set(wanted):raise ValueError("missing requested confirmed planet "+repr(sorted(set(wanted)-names)))
 return sorted(rows,key=lambda x:x["planet"])
def fetch(url):
 if not url.startswith(TAP+"?"):raise ValueError("unapproved endpoint")
 req=urllib.request.Request(url,headers={"User-Agent":"WorldSystems-R21-public-property-snapshot/1.0","Accept":"text/csv"})
 with urllib.request.urlopen(req,timeout=35) as res:
  if res.status!=200:raise ValueError("non-200 NASA TAP")
  body=res.read(2000001)
 if len(body)>2000000:raise ValueError("oversized NASA response")
 return body
def main():
 p=argparse.ArgumentParser()
 s=p.add_mutually_exclusive_group(required=True);s.add_argument("--fetch",action="store_true");s.add_argument("--offline")
 p.add_argument("--targets",required=True);p.add_argument("--out",required=True)
 a=p.parse_args();wanted=targets(a.targets);url=query(wanted)
 body=fetch(url) if a.fetch else Path(a.offline).read_bytes()
 rows=process(body,wanted)
 out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
 (out/"source.csv").write_bytes(body)
 manifest={"schema":"public-astro-planet-parameters.r21.v1",
   "source_url":url if a.fetch else "original-synthetic-test-data",
   "source_sha256":hashlib.sha256(body).hexdigest(),
   "retrieved_utc":datetime.now(timezone.utc).isoformat(),
   "composite_warning":"PSCompPars values may combine literature references; not necessarily a self-consistent full planet model",
   "source_columns":list(COLS),"planets":rows}
 (out/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"status":"NASA_PHYSICAL_PARAMETERS_CAPTURED" if a.fetch else "SYNTHETIC_PHYSICAL_PARAMETERS_PARSED",
     "planets":len(rows),"flux_present":sum(x["stellar_flux_solar"] is not None for x in rows),
     "gravity_nominal_present":sum(x["gravity_earth_nominal"] is not None for x in rows),
     "source_sha256":manifest["source_sha256"]},sort_keys=True))
if __name__=="__main__":main()
