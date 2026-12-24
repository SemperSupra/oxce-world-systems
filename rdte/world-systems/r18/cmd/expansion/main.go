// Public-original R18 event-based colonization experiment. Fixtures: the R16 fictional
// geometry (synthetic.stellar-route.v1) or the R34 real-neighborhood catalog geometry
// (real.neighborhood.v1); the simulation semantics are identical for both.
package main
import("encoding/json";"fmt";"math";"os";"sort")
type Site struct{ID string `json:"id"`; RA float64 `json:"ra_deg"`;Dec float64 `json:"dec_deg"`;Distance float64 `json:"distance_ly"`}
type Geometry struct{Schema string `json:"schema"`;Origin string `json:"origin"`;Objects []Site `json:"objects"`}
type Input struct{Geometry Geometry `json:"geometry"`; Branching bool `json:"branching"`;MaxLeg float64 `json:"max_leg_ly"`;Speed float64 `json:"speed_c"`;Lag float64 `json:"maturation_years"`;Interval float64 `json:"launch_interval_years"`;Start float64 `json:"start_year"`;End float64 `json:"end_year"`}
type Colony struct{ID string `json:"id"`;Parent string `json:"parent"`;Arrived float64 `json:"arrived"`;Mature float64 `json:"mature"`;Next float64 `json:"-"`}
type Event struct{From string `json:"from"`;To string `json:"to"`;Depart float64 `json:"depart"`;Arrive float64 `json:"arrive"`;Mature float64 `json:"mature"`}
type Result struct{Schema string `json:"schema"`;Branching bool `json:"branching"`;Settled int `json:"settled"`;Matured int `json:"matured"`;Colonies []Colony `json:"colonies"`;Events []Event `json:"events"`}
func valid(x float64)bool{return !math.IsNaN(x)&&!math.IsInf(x,0)}
func round(x float64)float64{return math.Round(x*1e6)/1e6}
func xyz(s Site)[3]float64{ra:=s.RA*math.Pi/180;dec:=s.Dec*math.Pi/180;return [3]float64{s.Distance*math.Cos(dec)*math.Cos(ra),s.Distance*math.Cos(dec)*math.Sin(ra),s.Distance*math.Sin(dec)}}
func dist(a,b Site)float64{v,w:=xyz(a),xyz(b);return math.Sqrt((v[0]-w[0])*(v[0]-w[0])+(v[1]-w[1])*(v[1]-w[1])+(v[2]-w[2])*(v[2]-w[2]))}
func simulate(in Input)(Result,error){
 out:=Result{Schema:"public.world-systems.expansion.r18.v1",Branching:in.Branching,Colonies:[]Colony{},Events:[]Event{}}
 if (in.Geometry.Schema!="synthetic.stellar-route.v1"&&in.Geometry.Schema!="real.neighborhood.v1")||len(in.Geometry.Objects)<2||len(in.Geometry.Objects)>128 ||
 !valid(in.MaxLeg)||in.MaxLeg<0||in.MaxLeg>1e6||!valid(in.Speed)||in.Speed<=0||in.Speed>1e6||
 !valid(in.Lag)||in.Lag<0||!valid(in.Interval)||in.Interval<=0||!valid(in.Start)||!valid(in.End)||in.End<in.Start{return out,fmt.Errorf("invalid model factors")}
 sites:=map[string]Site{}
 for _,s:=range in.Geometry.Objects{
  if s.ID==""||len(s.ID)>64||!valid(s.RA)||!valid(s.Dec)||!valid(s.Distance)||
  s.RA<0||s.RA>=360||s.Dec< -90||s.Dec>90||s.Distance<0||s.Distance>1e6{return out,fmt.Errorf("invalid site")}
  if _,ok:=sites[s.ID];ok{return out,fmt.Errorf("duplicate site")}
  sites[s.ID]=s
 }
 if sites[in.Geometry.Origin].ID==""||sites[in.Geometry.Origin].Distance!=0{return out,fmt.Errorf("missing origin")}
 reserved:=map[string]bool{in.Geometry.Origin:true}
 out.Colonies=append(out.Colonies,Colony{ID:in.Geometry.Origin,Parent:"",Arrived:in.Start,Mature:in.Start,Next:in.Start})
 type candidate struct{from,to string;depart,arrive float64}
 for len(reserved)<len(sites){
  var best *candidate
  for _,c:=range out.Colonies {
   if !in.Branching&&c.ID!=in.Geometry.Origin{continue}
   for id,s:=range sites{
    if reserved[id]{continue}
    d:=dist(sites[c.ID],s)
    if d>in.MaxLeg+1e-9||d<1e-9{continue}
    depart:=math.Max(c.Mature,c.Next);arrival:=round(depart+round(d/in.Speed))
    if arrival>in.End{continue}
    x:=candidate{c.ID,id,depart,arrival}
    if best==nil||x.depart<best.depart-1e-9||
       math.Abs(x.depart-best.depart)<1e-9&&(x.arrive<best.arrive-1e-9||
       math.Abs(x.arrive-best.arrive)<1e-9&&(x.from<best.from||x.from==best.from&&x.to<best.to)){
       b:=x;best=&b
    }
   }
  }
  if best==nil{break}
  for i:=range out.Colonies{if out.Colonies[i].ID==best.from{out.Colonies[i].Next=round(best.depart+in.Interval);break}}
  ready:=round(best.arrive+in.Lag)
  out.Events=append(out.Events,Event{best.from,best.to,best.depart,best.arrive,ready})
  out.Colonies=append(out.Colonies,Colony{ID:best.to,Parent:best.from,Arrived:best.arrive,Mature:ready,Next:ready})
  reserved[best.to]=true
 }
 sort.Slice(out.Colonies,func(i,j int)bool{return out.Colonies[i].ID<out.Colonies[j].ID})
 out.Settled=len(out.Colonies)-1
 for _,c:=range out.Colonies{if c.ID!=in.Geometry.Origin&&c.Mature<=in.End{out.Matured++}}
 return out,nil
}
func main(){if len(os.Args)!=2{fmt.Fprintln(os.Stderr,"usage: expansion scenario.json");os.Exit(2)}
 raw,err:=os.ReadFile(os.Args[1]);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 var in Input;if err=json.Unmarshal(raw,&in);err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 result,err:=simulate(in);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 if err=json.NewEncoder(os.Stdout).Encode(result);err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
}
