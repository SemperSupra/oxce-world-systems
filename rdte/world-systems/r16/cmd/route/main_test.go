package main
import (
 "reflect"
 "testing"
)
func example() Input{return Input{Schema:"synthetic.stellar-route.v1",MaxLeg:11,Origin:"SOL",Destination:"G",Objects:[]Site{
  {"SOL",0,0,0},{"A",0,0,10},{"B",0,0,20},{"C",180,0,10},
  {"D",90,0,10},{"E",90,90,20},{"F",180,0,21},{"G",0,0,31},
 }}}
func TestKnownThreeDimensionalGraph(t *testing.T){
 r,err:=evaluate(example());if err!=nil{t.Fatal(err)}
 if r.Points!=8||r.Pairs!=28||r.Edges!=6{t.Fatalf("wrong graph: %+v",r)}
 if !reflect.DeepEqual(r.Reachable,[]string{"A","B","C","D","F","G","SOL"}){t.Fatalf("unexpected reachability: %+v",r)}
 if !reflect.DeepEqual(r.Path,[]string{"SOL","A","B","G"}){t.Fatalf("wrong route: %+v",r)}
 if got:=separation(convert(Site{"A",0,0,10}),convert(Site{"C",180,0,10}));got<19.999999||got>20.000001{t.Fatalf("radial aliasing: %f",got)}
}
func TestNegativeControls(t *testing.T){
 a:=example();a.MaxLeg=0;r,err:=evaluate(a);if err!=nil{t.Fatal(err)}
 if !reflect.DeepEqual(r.Reachable,[]string{"SOL"})||len(r.Path)!=0{t.Fatalf("zero range should isolate origin: %+v",r)}
 a=example();a.Objects[1].Distance=-1;if _,err:=evaluate(a);err==nil{t.Fatal("negative distance accepted")}
 a=example();a.Objects[1].ID="SOL";if _,err:=evaluate(a);err==nil{t.Fatal("duplicate id accepted")}
 a=example();a.Objects[1].RA=361;if _,err:=evaluate(a);err==nil{t.Fatal("bad coordinate accepted")}
 a=example();a.Origin="INVALID";if _,err:=evaluate(a);err==nil{t.Fatal("missing origin accepted")}
}
