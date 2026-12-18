// R6 original finite spatial transport fixture; no OXCE engine source or assets.
package main

import (
    "encoding/json"
    "fmt"
    "os"
)

type Scenario struct {
    Stock [3]int
    Demand [3]int
    Radius int
    Order string
}
type Result struct {
    ID string `json:"id"`
    Stock [3]int `json:"stock"`
    Demand [3]int `json:"demand"`
    Radius int `json:"radius"`
    Order string `json:"order"`
    Served [3]int `json:"served"`
    Remaining [3]int `json:"remaining"`
    Events []string `json:"events"`
}
func minimum(a,b int) int {if a<b{return a};return b}
func abs(a int) int {if a<0{return -a};return a}
func apply(s Scenario) Result {
    r:=Result{ID:fmt.Sprintf("%d%d%d/%d%d%d/r%d/%s",s.Stock[0],s.Stock[1],s.Stock[2],s.Demand[0],s.Demand[1],s.Demand[2],s.Radius,s.Order),
        Stock:s.Stock,Demand:s.Demand,Radius:s.Radius,Order:s.Order,Remaining:s.Stock,Events:[]string{}}
    sequence := [3]int{0,1,2}
    if s.Order=="R" {sequence=[3]int{2,1,0}}
    for _,destination:=range sequence {
        needed:=s.Demand[destination]
        for distance:=0;distance<=s.Radius && needed>0;distance++ {
            for source:=0;source<3 && needed>0;source++ {
                if abs(source-destination)!=distance {continue}
                granted:=minimum(needed,r.Remaining[source])
                if granted<=0 {continue}
                r.Remaining[source]-=granted
                r.Served[destination]+=granted
                needed-=granted
                r.Events=append(r.Events,fmt.Sprintf("%d<-%d:%d",destination,source,granted))
            }
        }
    }
    total:=0
    for i:=0;i<3;i++ {
        if r.Remaining[i]<0 || r.Served[i]<0 || r.Served[i]>r.Demand[i] {panic("invalid grant")}
        total+=r.Remaining[i]+r.Served[i]
    }
    if total!=s.Stock[0]+s.Stock[1]+s.Stock[2] {panic("conservation")}
    return r
}
func run() error {
    out:=json.NewEncoder(os.Stdout)
    for s0:=0;s0<3;s0++{for s1:=0;s1<3;s1++{for s2:=0;s2<3;s2++{
        for d0:=0;d0<3;d0++{for d1:=0;d1<3;d1++{for d2:=0;d2<3;d2++{
            for radius:=0;radius<=2;radius++ {for _,order:=range []string{"F","R"} {
                scenario:=Scenario{Stock:[3]int{s0,s1,s2},Demand:[3]int{d0,d1,d2},Radius:radius,Order:order}
                if err:=out.Encode(apply(scenario));err!=nil{return err}
            }}
        }}}
    }}}
    return nil
}
func main(){if err:=run();err!=nil{fmt.Fprintln(os.Stderr,err);os.Exit(1)}}
