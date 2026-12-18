package main
import("testing";"reflect")
func TestLocalNoTransport(t *testing.T){
 r:=apply(Scenario{Stock:[3]int{2,0,1},Demand:[3]int{2,2,1},Radius:0,Order:"F"})
 if !reflect.DeepEqual(r.Served,[3]int{2,0,1}){t.Fatalf("unexpected served %v",r.Served)}
 if !reflect.DeepEqual(r.Remaining,[3]int{0,0,0}){t.Fatalf("unexpected remaining %v",r.Remaining)}
}
func TestNoTeleportAtRadiusOne(t *testing.T){
 r:=apply(Scenario{Stock:[3]int{0,0,2},Demand:[3]int{2,0,0},Radius:1,Order:"F"})
 if r.Served[0]!=0 {t.Fatal("illegal 0->2 transfer")}
 r=apply(Scenario{Stock:[3]int{0,0,2},Demand:[3]int{2,0,0},Radius:2,Order:"F"})
 if r.Served[0]!=2 {t.Fatal("radius2 expected reachability")}
}
func TestContestedCenter(t *testing.T){
 sc:=Scenario{Stock:[3]int{0,1,0},Demand:[3]int{1,0,1},Radius:1,Order:"F"}
 f:=apply(sc);sc.Order="R";r:=apply(sc)
 if reflect.DeepEqual(f.Served,r.Served){t.Fatal("test must distinguish activation order")}
 if f.Served[0]!=1 || r.Served[2]!=1 {t.Fatal("wrong priority")}
}
func TestConservationAndBoundedReachability(t *testing.T){
 for _,s:=range []Scenario{{[3]int{2,0,2},[3]int{0,2,2},1,"R"},{[3]int{0,2,0},[3]int{2,2,2},2,"F"},{[3]int{1,0,0},[3]int{2,2,2},0,"R"}}{
  r:=apply(s);sum:=0;for i:=0;i<3;i++{sum+=r.Remaining[i]+r.Served[i]};if sum!=s.Stock[0]+s.Stock[1]+s.Stock[2]{t.Fatal("conservation")}
 }
}
