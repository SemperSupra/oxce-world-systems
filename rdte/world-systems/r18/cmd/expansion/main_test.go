package main
import "testing"
func sample()Input{return Input{Geometry:Geometry{Schema:"synthetic.stellar-route.v1",Origin:"SOL",Objects:[]Site{
 {ID:"SOL",RA:0,Dec:0,Distance:0},{ID:"A",RA:0,Dec:0,Distance:10},{ID:"B",RA:0,Dec:0,Distance:20}}},
 Branching:true,MaxLeg:11,Speed:2,Lag:5,Interval:5,Start:2400,End:2460}}
func TestBranchingEnablesMultiLeg(t *testing.T){x:=sample();a,e:=simulate(x);if e!=nil{t.Fatal(e)};if a.Settled!=2||len(a.Events)!=2||a.Events[1].From!="A"{t.Fatalf("branching result %+v",a)}
 x.Branching=false;b,e:=simulate(x);if e!=nil||b.Settled!=1{t.Fatalf("central %+v %v",b,e)}
}
func TestZeroRangeAndInvalid(t *testing.T){x:=sample();x.MaxLeg=0;a,e:=simulate(x);if e!=nil||a.Settled!=0{t.Fatalf("bad no-range %+v %v",a,e)}
 x=sample();x.Speed=0;if _,e=simulate(x);e==nil{t.Fatal("zero speed admitted")}
 x=sample();x.Geometry.Objects[1].RA=361;if _,e=simulate(x);e==nil{t.Fatal("bad angles admitted")}
 x=sample();x.Geometry.Objects[1].ID="SOL";if _,e=simulate(x);e==nil{t.Fatal("duplicate site admitted")}
}
