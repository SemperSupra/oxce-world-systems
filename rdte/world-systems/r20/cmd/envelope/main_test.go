package main
import("encoding/json";"testing")
func sample()map[string]interface{}{
 var m map[string]interface{}
 data:=`{"schema":"scenario.planet-envelope.r20.v1","id":"earth-analogue","stellar_flux":1,"gravity_earth":1,"pressure_atm":1,"albedo":0.3,"greenhouse_k":33,"water_access":0.7,"geothermal":0.8,"nutrients":0.8,"radiation":0.1,"weather_delta_k":5,"resources":0.9,"industrial_power":0.9,"oxygen_fraction":0.21,"toxicity":0,"protected":false}`
 if err:=json.Unmarshal([]byte(data),&m);err!=nil{panic(err)}
 return m
}
func TestTemperate(t *testing.T){v,err:=eval(sample());if err!=nil{t.Fatal(err)}
 for _,k:=range []string{"persistent_surface_liquid","surface_phototrophy_envelope","complex_foodweb_envelope","baseline_human_open_air","extractive_industry_envelope"}{
  if v[k]!=true{t.Fatalf("%s false",k)}
 }
 if v["life_presence"]!="UNKNOWN"{t.Fatal("unwarranted life assertion")}
}
func TestUninhabitedDoesNotMeanNoLife(t *testing.T){
 a:=sample();a["stellar_flux"]=0.2;a["pressure_atm"]=0.1;a["greenhouse_k"]=0.0
 v,err:=eval(a);if err!=nil{t.Fatal(err)}
 if v["subsurface_chemical_energy_envelope"]!=true||v["persistent_surface_liquid"]!=false{t.Fatalf("incorrect ice proxy: %+v",v)}
}
func TestDeniedAndInvalid(t *testing.T){
 a:=sample();a["protected"]=true;v,_:=eval(a);if v["extractive_industry_envelope"]!=false{t.Fatal("planetary protection bypass")}
 for _,field:=range []string{"gravity_earth","pressure_atm","water_access","oxygen_fraction"}{
  a=sample();delete(a,field);if _,err:=eval(a);err==nil{t.Fatalf("missing %s admitted",field)}
 }
 a=sample();a["stellar_flux"]=-1.0;if _,err:=eval(a);err==nil{t.Fatal("negative insolation admitted")}
 a=sample();a["radiation"]=2.0;if _,err:=eval(a);err==nil{t.Fatal("invalid index admitted")}
}
