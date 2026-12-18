package main

import (
	"encoding/json"
	"math"
	"os"
	"reflect"
	"strings"
	"testing"
)

func loadProfiles(t *testing.T) Profiles {
	t.Helper()
	raw, err := os.ReadFile("../../profiles.json")
	if err != nil {
		t.Fatal(err)
	}
	var p Profiles
	if err := json.Unmarshal(raw, &p); err != nil {
		t.Fatal(err)
	}
	return p
}
func loadGeom(t *testing.T) Geometry {
	t.Helper()
	raw, err := os.ReadFile("../../../r16/fixtures/geometry.json")
	if err != nil {
		t.Fatal(err)
	}
	var g Geometry
	if err := json.Unmarshal(raw, &g); err != nil {
		t.Fatal(err)
	}
	return g
}
func profByID(p Profiles, id string) Propulsion {
	for _, x := range p.Propulsions {
		if x.ID == id {
			return x
		}
	}
	panic(id)
}

func TestWorkedExamples(t *testing.T) {
	p := loadProfiles(t)
	cases := []struct {
		prof string
		d    float64
		eff  float64
		want float64
		crew float64
		tol  float64
		ctol float64
	}{
		{"fusion-torch", 11, 0.05, 224.75, 0, 0.011, 0},
		{"one-g-flip", 25, 0.5, 50.519, 43.846, 0.011, 0.002},
		{"relativistic-cruise", 11, 0.8, 16.979, 12.116, 0.011, 0.002},
		{"chem-ion", 11, 0.0001, 110000, 0, 0.011, 0},
	}
	for _, c := range cases {
		got, crew, hasCrew := travelTime(c.d, profByID(p, c.prof), c.eff, 2)
		if math.Abs(got-c.want) > c.tol {
			t.Errorf("%s %.0f ly: travel %.4f want %.3f", c.prof, c.d, got, c.want)
		}
		if c.ctol > 0 && (!hasCrew || math.Abs(crew-c.crew) > c.ctol) {
			t.Errorf("%s: crew %.4f want %.3f", c.prof, crew, c.crew)
		}
	}
	// Example D: legacy identity
	got, _, _ := travelTime(11, profByID(p, "legacy-ftl"), 2, 2)
	if got != 5.5 {
		t.Errorf("legacy 11 ly at 2c = %v, want 5.5", got)
	}
}

func TestFailureDrawVector(t *testing.T) {
	// Cross-checked against oracle.py failure_u (identical integer spec).
	if u := failureU(0, "SOL", "A", 2400); math.Abs(u-0.9620100436082238) > 1e-15 {
		t.Errorf("draw SOL|A|2400 = %v", u)
	}
	if u := failureU(0, "SOL", "X", 2400); math.Abs(u-0.30953743663220135) > 1e-15 {
		t.Errorf("draw SOL|X|2400 = %v", u)
	}
}

func referenceInput(g Geometry) Input {
	return Input{Geometry: g, Branching: true, MaxLeg: 11, Speed: 2, Lag: 15,
		Interval: 5, Start: 2400, End: 2470, Propulsion: "legacy-ftl",
		Payload: "legacy-unspecified", Lambda: fptr(0)}
}

func TestAcceptanceReferenceCell(t *testing.T) {
	res, err := simulate(referenceInput(loadGeom(t)), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	gotRaw, _ := json.Marshal(res)
	var got interface{}
	if err := json.Unmarshal(gotRaw, &got); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile("../../testdata/reference_r18.json")
	if err != nil {
		t.Fatal(err)
	}
	var want interface{}
	if err := json.Unmarshal(raw, &want); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("R23 reference cell != R18 ledger\ngot  %s\nwant %s", gotRaw, raw)
	}
}

func TestZeroRange(t *testing.T) {
	in := referenceInput(loadGeom(t))
	in.MaxLeg = 0
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	if res.(Result18).Settled != 0 {
		t.Fatalf("zero range settled %d", res.(Result18).Settled)
	}
}

func TestFailClosed(t *testing.T) {
	base := referenceInput(loadGeom(t))
	cases := []struct {
		name   string
		mutate func(*Input)
		want   string
	}{
		{"incompatible", func(i *Input) { i.Propulsion, i.Payload, i.Speed = "chem-ion", "generation", 0 }, "INCOMPATIBLE"},
		{"not viable", func(i *Input) { i.Propulsion, i.Payload, i.Speed = "fusion-torch", "seed", 0 }, "NOT_VIABLE"},
		{"meme slice2", func(i *Input) { i.Payload = "meme" }, "NOT_RUN in slice 1"},
		{"tech slice2", func(i *Input) { i.TechMode = "emergent" }, "NOT_RUN in slice 1"},
		{"unknown toggle", func(i *Input) { i.Toggles = []string{"warp-drive"} }, "unknown breakthrough"},
	}
	for _, c := range cases {
		in := base
		c.mutate(&in)
		if _, err := simulate(in, loadProfiles(t)); err == nil || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%s: err = %v, want containing %q", c.name, err, c.want)
		}
	}
}

func TestExpiryEvents(t *testing.T) {
	in := referenceInput(loadGeom(t))
	in.Payload = "generation"
	in.Ts = fptr(25)
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	if r.Settled != 6 {
		t.Fatalf("settled %d want 6", r.Settled)
	}
	var expiries []Event
	for _, e := range r.Events {
		if e.Type == "EXPIRE" {
			expiries = append(expiries, e)
		}
	}
	if len(expiries) != 8 || expiries[0].Colony != "SOL" || *expiries[0].At != 2425 {
		t.Fatalf("expiries = %v", expiries)
	}
	// re-settlement: SOL is re-founded by A and reaches generation 3
	maxGen := 0
	for _, c := range r.Colonies {
		if c.ID == "SOL" && c.Generation > maxGen {
			maxGen = c.Generation
		}
	}
	if maxGen != 3 {
		t.Fatalf("SOL max generation = %d, want 3 (re-settlement after EXPIRE)", maxGen)
	}
}

func TestShipLostRetry(t *testing.T) {
	in := referenceInput(loadGeom(t))
	in.Payload = "robotic"
	in.Lambda = fptr(1.0) // survival ~exp(-5) per 5 yr leg: nearly all lost
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	if r.Settled != 0 {
		t.Fatalf("settled %d want 0", r.Settled)
	}
	lost := 0
	dests := map[string]int{}
	for _, e := range r.Events {
		if e.Type == "SHIP_LOST" {
			lost++
			dests[e.To]++
		}
	}
	if lost < 2 {
		t.Fatalf("SHIP_LOST events = %d, want >= 2 (retries after release)", lost)
	}
	repeated := false
	for _, n := range dests {
		if n > 1 {
			repeated = true
		}
	}
	if !repeated {
		t.Fatal("no destination was retried after a loss released its reservation")
	}
}

func TestZeroGContextMultiplier(t *testing.T) {
	// SOL->X at 20 ly, fusion-torch, generation payload, lambda = payload
	// default (0.002). Draw u(SOL|X|2400) = 0.30954; transit ~409.5 yr:
	// p with the x2 zero-g multiplier = exp(-0.004*tt) < u (ship lost);
	// p with artificial-gravity = exp(-0.002*tt) > u (ship survives).
	geom := Geometry{Schema: "synthetic.stellar-route.v1", Origin: "SOL", Objects: []Site{
		{ID: "SOL", RA: 0, Dec: 0, Distance: 0},
		{ID: "X", RA: 0, Dec: 0, Distance: 20},
	}}
	mk := func(toggles []string) Result {
		in := Input{Geometry: geom, Branching: true, MaxLeg: 25, Lag: 15, Interval: 5,
			Start: 2400, End: 2900, Propulsion: "fusion-torch", Payload: "generation", Toggles: toggles}
		res, err := simulate(in, loadProfiles(t))
		if err != nil {
			t.Fatal(err)
		}
		return res.(Result)
	}
	noAG := mk(nil)
	if noAG.Settled != 0 || len(noAG.Events) == 0 || noAG.Events[0].Type != "SHIP_LOST" {
		t.Fatalf("without artificial-gravity: %+v", noAG)
	}
	ag := mk([]string{"artificial-gravity"})
	if ag.Settled != 1 {
		t.Fatalf("with artificial-gravity: settled %d want 1", ag.Settled)
	}
}
