// R20 original scenario-only physical envelopes; no life detection or observed atmosphere claims.
package main
import("bufio";"encoding/json";"fmt";"math";"os")
var required=[]string{"schema","id","stellar_flux","gravity_earth","pressure_atm","albedo","greenhouse_k","water_access","geothermal","nutrients","radiation","weather_delta_k","resources","industrial_power","oxygen_fraction","toxicity","protected"}
func round(x float64)float64{return math.Floor(x*1000+0.5)/1000}
func finite(x float64)bool{return !math.IsNaN(x)&&!math.IsInf(x,0)}
func eval(s map[string]interface{})(map[string]interface{},error){
 if len(s)!=len(required){return nil,fmt.Errorf("missing or extra fields")}
 for _,key:=range required{if _,ok:=s[key];!ok{return nil,fmt.Errorf("missing %s",key)}}
 if s["schema"]!="scenario.planet-envelope.r20.v1"{return nil,fmt.Errorf("schema mismatch")}
 id,ok:=s["id"].(string);if !ok||len(id)<1||len(id)>80{return nil,fmt.Errorf("invalid id")}
 protected,ok:=s["protected"].(bool);if !ok{return nil,fmt.Errorf("invalid protection")}
 vals:=map[string]float64{}
 for _,key:=range required[2:len(required)-1]{
  v,ok:=s[key].(float64);if !ok||!finite(v){return nil,fmt.Errorf("invalid numeric field %s",key)}
  vals[key]=v
 }
 f,g,p,a,gh:=vals["stellar_flux"],vals["gravity_earth"],vals["pressure_atm"],vals["albedo"],vals["greenhouse_k"]
 w,ge,n,rad,wx:=vals["water_access"],vals["geothermal"],vals["nutrients"],vals["radiation"],vals["weather_delta_k"]
 res,pow,oxy,tox:=vals["resources"],vals["industrial_power"],vals["oxygen_fraction"],vals["toxicity"]
 for _,v:=range []float64{w,ge,n,rad,res,pow,oxy,tox}{if v<0||v>1{return nil,fmt.Errorf("fraction/index out of range")}}
 if f<=0||f>5||g<=0||g>5||p<0||p>10||a<0||a>1||gh<0||gh>180||wx<0||wx>150{return nil,fmt.Errorf("physical parameter out of experiment bounds")}
 eq:=278.5*math.Pow(f*(1-a),0.25)
 mean:=eq+gh
 low,high:=mean-wx,mean+wx
 boiling:=0.0
 if p>=0.006 {
  denominator:=1/373.15-(461.5/2.26e6)*math.Log(p)
  if denominator<=0 {return nil,fmt.Errorf("boiling approximation invalid")}
  boiling=1/denominator
 }
 liquidWindow:=p>=0.006&&w>=0.1&&high>=273.15&&low<=boiling
 persistent:=liquidWindow&&low>=273.15&&high<=boiling
 chemo:=w>=0.2&&ge>=0.6&&n>=0.4
 photo:=persistent&&p>=0.1&&f>=0.15&&f<=2&&n>=0.4&&rad<=0.6&&wx<=35
 complex:=photo&&n>=0.7&&rad<=0.35&&wx<=20&&g>=0.3&&g<=2.0
 openair:=low>=270&&high<=320&&p>=0.7&&p<=1.5&&p*oxy>=0.16&&p*oxy<=0.3&&tox<=0.1&&rad<=0.3&&g>=0.6&&g<=1.5
 outpost:=res>=0.2&&pow>=0.4&&w>=0.05&&rad<=0.95
 industry:=outpost&&res>=0.5&&pow>=0.5&&w>=0.1&&g<=3&&wx<=80&&!protected
 maturity:=20+10*math.Abs(g-1)+15*rad+0.1*wx+20*(1-res)+15*(1-pow)+10*(1-w)
 if p<0.6{maturity+=10}
 out:=map[string]interface{}{
  "schema":"scenario.planet-envelope.output.r20.v1","id":id,
  "equilibrium_k":round(eq),"surface_mean_k":round(mean),"surface_min_k":round(low),"surface_max_k":round(high),"boiling_k":round(boiling),
  "surface_liquid_window":liquidWindow,"persistent_surface_liquid":persistent,
  "subsurface_chemical_energy_envelope":chemo,"surface_phototrophy_envelope":photo,
  "complex_foodweb_envelope":complex,"baseline_human_open_air":openair,
  "contained_outpost_envelope":outpost,"extractive_industry_envelope":industry,
  "industrial_maturation_years":round(maturity),
  "life_presence":"UNKNOWN","planet_protected":protected,
 }
 return out,nil
}
func main(){
 sc:=bufio.NewScanner(os.Stdin);sc.Buffer(make([]byte,4096),1024*1024)
 out:=bufio.NewWriter(os.Stdout);defer out.Flush()
 count:=0
 for sc.Scan(){
  var m map[string]interface{}
  if err:=json.Unmarshal(sc.Bytes(),&m);err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
  v,err:=eval(m);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
  raw,err:=json.Marshal(v);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
  fmt.Fprintln(out,string(raw));count++
  if count>20000{fmt.Fprintln(os.Stderr,"row cap");os.Exit(2)}
 }
 if err:=sc.Err();err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 if count==0{fmt.Fprintln(os.Stderr,"empty input");os.Exit(2)}
}
