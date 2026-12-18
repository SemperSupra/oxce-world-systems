#!/usr/bin/env python3
"""Independent Python scenario envelope; intentionally no NASA physical claims."""
import json,math,sys
NAMES=("stellar_flux","gravity_earth","pressure_atm","albedo","greenhouse_k","water_access","geothermal","nutrients","radiation","weather_delta_k","resources","industrial_power","oxygen_fraction","toxicity")
KEYS={"schema","id","protected",*NAMES}
def rnd(x):return math.floor(x*1000+0.5)/1000
def evaluate(x):
 if set(x)!=KEYS or x["schema"]!="scenario.planet-envelope.r20.v1" or not isinstance(x["id"],str) or not 1<=len(x["id"])<=80 or type(x["protected"]) is not bool:
  raise ValueError("invalid input contract")
 if any(type(x[k]) not in (int,float) or not math.isfinite(x[k]) for k in NAMES):raise ValueError("invalid numbers")
 for k in ("water_access","geothermal","nutrients","radiation","resources","industrial_power","oxygen_fraction","toxicity"):
  if not 0<=x[k]<=1:raise ValueError("invalid fraction")
 f,g,p,a,gh=(x[k] for k in ("stellar_flux","gravity_earth","pressure_atm","albedo","greenhouse_k"))
 if not (0<f<=5 and 0<g<=5 and 0<=p<=10 and 0<=a<=1 and 0<=gh<=180 and 0<=x["weather_delta_k"]<=150):
  raise ValueError("out of range")
 w,geo,n,rad,weather,res,power,oxy,tox=(x[k] for k in ("water_access","geothermal","nutrients","radiation","weather_delta_k","resources","industrial_power","oxygen_fraction","toxicity"))
 te=278.5*(f*(1-a))**0.25
 mean=te+gh
 lo,hi=mean-weather,mean+weather
 boil=1/(1/373.15-(461.5/2.26e6)*math.log(p)) if p>=0.006 else 0
 window=(p>=0.006 and w>=0.1 and hi>=273.15 and lo<=boil)
 persistent=(window and lo>=273.15 and hi<=boil)
 chemo=w>=0.2 and geo>=0.6 and n>=0.4
 photo=persistent and p>=0.1 and 0.15<=f<=2 and n>=0.4 and rad<=0.6 and weather<=35
 complex_=photo and n>=0.7 and rad<=0.35 and weather<=20 and 0.3<=g<=2.0
 openair=lo>=270 and hi<=320 and 0.7<=p<=1.5 and 0.16<=p*oxy<=0.3 and tox<=0.1 and rad<=0.3 and 0.6<=g<=1.5
 outpost=res>=0.2 and power>=0.4 and w>=0.05 and rad<=0.95
 industry=outpost and res>=0.5 and power>=0.5 and w>=0.1 and g<=3 and weather<=80 and not x["protected"]
 maturity=20+10*abs(g-1)+15*rad+0.1*weather+20*(1-res)+15*(1-power)+10*(1-w)+(10 if p<0.6 else 0)
 return {
 "schema":"scenario.planet-envelope.output.r20.v1","id":x["id"],
 "equilibrium_k":rnd(te),"surface_mean_k":rnd(mean),"surface_min_k":rnd(lo),"surface_max_k":rnd(hi),"boiling_k":rnd(boil),
 "surface_liquid_window":window,"persistent_surface_liquid":persistent,
 "subsurface_chemical_energy_envelope":chemo,"surface_phototrophy_envelope":photo,
 "complex_foodweb_envelope":complex_,"baseline_human_open_air":openair,
 "contained_outpost_envelope":outpost,"extractive_industry_envelope":industry,
 "industrial_maturation_years":rnd(maturity),"life_presence":"UNKNOWN","planet_protected":x["protected"]}
def main():
 count=0
 for line in sys.stdin:
  row=evaluate(json.loads(line));print(json.dumps(row,separators=(",",":"),sort_keys=True));count+=1
  if count>20000:raise ValueError("row cap")
 if count==0:raise ValueError("empty input")
if __name__=="__main__":main()
