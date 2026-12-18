// R16 public-original 3D geometry adapter; synthetic points, not actual astronomy.
package main

import (
 "encoding/json"
 "fmt"
 "math"
 "os"
 "sort"
)
type Site struct {
 ID string `json:"id"`
 RA float64 `json:"ra_deg"`
 Dec float64 `json:"dec_deg"`
 Distance float64 `json:"distance_ly"`
}
type Input struct {
 Schema string `json:"schema"`
 MaxLeg float64 `json:"max_leg_ly"`
 Origin string `json:"origin"`
 Destination string `json:"destination"`
 Objects []Site `json:"objects"`
}
type Output struct {
 Schema string `json:"schema"`
 Points int `json:"points"`
 Pairs int `json:"pairs"`
 Edges int `json:"edges"`
 Reachable []string `json:"reachable"`
 Path []string `json:"path"`
}
type vec struct { x,y,z float64 }
func finite(v float64) bool { return !math.IsNaN(v) && !math.IsInf(v,0) }
func convert(s Site) vec {
 ra:=s.RA*math.Pi/180
 dec:=s.Dec*math.Pi/180
 return vec{s.Distance*math.Cos(dec)*math.Cos(ra),s.Distance*math.Cos(dec)*math.Sin(ra),s.Distance*math.Sin(dec)}
}
func separation(a,b vec) float64 {
 return math.Sqrt(math.Pow(a.x-b.x,2)+math.Pow(a.y-b.y,2)+math.Pow(a.z-b.z,2))
}
func evaluate(in Input) (Output,error) {
 out:=Output{Schema:"synthetic.stellar-route.receipt.v1",Reachable:[]string{},Path:[]string{}}
 if in.Schema!="synthetic.stellar-route.v1" || len(in.Objects)<2 || len(in.Objects)>128 || !finite(in.MaxLeg) || in.MaxLeg<0 || in.MaxLeg>1e6 {
  return out,fmt.Errorf("invalid schema, point count or range")
 }
 ids:=map[string]int{}
 coords:=make([]vec,len(in.Objects))
 for i,s:=range in.Objects {
  if s.ID=="" || len(s.ID)>64 || !finite(s.RA) || !finite(s.Dec) || !finite(s.Distance) ||
   s.RA<0 || s.RA>=360 || s.Dec< -90 || s.Dec>90 || s.Distance<0 || s.Distance>1e6 {
   return out,fmt.Errorf("invalid point at index %d",i)
  }
  if _,ok:=ids[s.ID];ok{return out,fmt.Errorf("duplicate id")}
  ids[s.ID]=i;coords[i]=convert(s)
 }
 source,srcok:=ids[in.Origin]
 target,dstok:=ids[in.Destination]
 if !srcok || !dstok || in.Objects[source].Distance!=0{return out,fmt.Errorf("invalid origin or destination")}
 neighbors:=make([][]int,len(in.Objects)); edges:=0
 for i:=range in.Objects {for j:=i+1;j<len(in.Objects);j++ {
  if separation(coords[i],coords[j])<=in.MaxLeg+1e-9 {
   neighbors[i]=append(neighbors[i],j)
   neighbors[j]=append(neighbors[j],i)
   edges++
  }
 }}
 for i:=range neighbors{sort.Slice(neighbors[i],func(a,b int)bool{return in.Objects[neighbors[i][a]].ID<in.Objects[neighbors[i][b]].ID})}
 seen:=make([]bool,len(in.Objects));previous:=make([]int,len(in.Objects))
 for i:=range previous{previous[i]=-1}
 queue:=[]int{source};seen[source]=true
 for head:=0;head<len(queue);head++{u:=queue[head];for _,v:=range neighbors[u]{
  if !seen[v]{seen[v]=true;previous[v]=u;queue=append(queue,v)}
 }}
 for i,v:=range seen{if v{out.Reachable=append(out.Reachable,in.Objects[i].ID)}}
 sort.Strings(out.Reachable)
 if seen[target] {for u:=target;u!=-1;u=previous[u]{out.Path=append(out.Path,in.Objects[u].ID)}
  for i,j:=0,len(out.Path)-1;i<j;i,j=i+1,j-1{out.Path[i],out.Path[j]=out.Path[j],out.Path[i]}
 }
 out.Points=len(in.Objects);out.Pairs=len(in.Objects)*(len(in.Objects)-1)/2;out.Edges=edges
 return out,nil
}
func main(){
 if len(os.Args)!=2 {fmt.Fprintln(os.Stderr,"usage: route fixture.json");os.Exit(2)}
 raw,err:=os.ReadFile(os.Args[1]);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 var input Input
 if err=json.Unmarshal(raw,&input);err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 result,err:=evaluate(input);if err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
 if err=json.NewEncoder(os.Stdout).Encode(result);err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(2)}
}
