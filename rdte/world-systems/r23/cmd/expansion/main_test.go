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
		{"meme with tech mode", func(i *Input) {
			i.Payload = "meme"
			i.TechMode = "emergent"
			i.Lambda = nil
		}, "NOT_RUN"},
		{"meme with breakthroughs", func(i *Input) {
			i.Payload = "meme"
			i.Toggles = []string{"longevity"}
			i.Lambda = nil
		}, "NOT_RUN"},
		{"meme with lifetime overlay", func(i *Input) {
			i.Payload = "meme"
			i.Ts = fptr(250)
			i.Lambda = nil
		}, "NOT_RUN"},
		{"meme with failure overlay", func(i *Input) {
			i.Payload = "meme"
			i.Lambda = fptr(0.001)
		}, "NOT_RUN"},
		{"capability out of range", func(i *Input) { i.ReceiverCap = fptr(1.5) }, "outside [0,1]"},
		{"carriers without package", func(i *Input) { i.MemeCarriers = &[]string{"carriage"} }, "no meme_package in play"},
		{"package with compat payload", func(i *Input) {
			s := "meme"
			i.MemePackage = &s
		}, "compat-only"},
		{"unknown carrier", func(i *Input) {
			s := "meme"
			i.Payload = "robotic"
			i.MemePackage = &s
			i.MemeCarriers = &[]string{"warp"}
		}, "unknown meme carrier"},
		{"unknown tech mode", func(i *Input) { i.TechMode = "warp" }, "unknown tech_mode"},
		{"scheduled needs sched mode", func(i *Input) {
			i.TechMode = "emergent"
			i.Scheduled = []SchedEntry{{Node: "hibernation-torpor", Year: 2401, Scope: "origin"}}
		}, "scheduled_unlocks require"},
		{"scheduled under tech off", func(i *Input) {
			i.Scheduled = []SchedEntry{{Node: "hibernation-torpor", Year: 2401, Scope: "origin"}}
		}, "scheduled_unlocks require"},
		{"exclusive pre-unlocked set", func(i *Input) {
			i.TechMode = "emergent"
			i.Toggles = []string{"longevity", "mind-uploading"}
		}, "mutually exclusive"},
		{"scheduled disabled tier", func(i *Input) {
			i.TechMode = "scheduled"
			i.TechTiers = &[]string{"T1"}
			i.Scheduled = []SchedEntry{{Node: "genome-vault-synthesis", Year: 2401, Scope: "origin"}}
		}, "disabled tier"},
		{"scheduled nonexistent colony", func(i *Input) {
			i.TechMode = "scheduled"
			i.Scheduled = []SchedEntry{{Node: "hibernation-torpor", Year: 2401, Scope: "colony:NOPE"}}
		}, "nonexistent colony"},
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
	for _, c := range r.Colonies.([]Colony) {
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

func techInput(g Geometry) Input {
	in := referenceInput(g)
	in.Payload = "generation"
	return in
}

func findUnlock(r Result, colony, node, cause string) *Event {
	for i, e := range r.Events {
		if e.Type == "TECH_UNLOCK" && e.Colony == colony && e.Node == node && e.Cause == cause {
			return &r.Events[i]
		}
	}
	return nil
}

func TestTechJitterVector(t *testing.T) {
	if got := jitterU(0, "SOL", "hibernation-torpor"); math.Abs(got-0.3886864583322547) > 1e-15 {
		t.Fatalf("jitterU SOL/torpor = %v", got)
	}
	if got := jitterU(7, "A", "genome-vault-synthesis"); math.Abs(got-0.5283379445967216) > 1e-15 {
		t.Fatalf("jitterU A/gvs = %v", got)
	}
}

func TestTechEmergentUnlockTiming(t *testing.T) {
	in := techInput(loadGeom(t))
	in.TechMode = "emergent"
	in.TechTiers = &[]string{"T1"}
	in.ResearchRate = fptr(10)
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	ev := findUnlock(r, "SOL", "hibernation-torpor", "emergent")
	if ev == nil || *ev.At != 2410 {
		t.Fatalf("SOL torpor emergent unlock = %v, want at 2410", ev)
	}
	if findUnlock(r, "SOL", "closed-loop-ecosystem", "emergent") == nil {
		t.Fatal("SOL closed-loop-ecosystem emergent unlock missing")
	}
	// jitter (seed 0) lowers torpor cost for SOL to ~88.87: at rate 9 the
	// unlock lands at 2410 with jitter, 2420 without.
	in.ResearchRate = fptr(9)
	res2, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	if ev := findUnlock(res2.(Result), "SOL", "hibernation-torpor", "emergent"); ev == nil || *ev.At != 2420 {
		t.Fatalf("no-jitter rr9 unlock = %v, want 2420", ev)
	}
	in.Jitter = true
	res3, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	if ev := findUnlock(res3.(Result), "SOL", "hibernation-torpor", "emergent"); ev == nil || *ev.At != 2410 {
		t.Fatalf("jitter rr9 unlock = %v, want 2410", ev)
	}
}

func TestTechScheduledDiffusionAndVoid(t *testing.T) {
	in := techInput(loadGeom(t))
	in.TechMode = "scheduled"
	in.Scheduled = []SchedEntry{{Node: "genome-vault-synthesis", Year: 2401, Scope: "origin"}}
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	if ev := findUnlock(r, "SOL", "genome-vault-synthesis", "scheduled"); ev == nil || *ev.At != 2401 {
		t.Fatalf("scheduled unlock = %v, want at 2401", ev)
	}
	// A receives at 2401 + 10 ly / c = 2411, activates on maturation (2420).
	var recv *Event
	for i, e := range r.Events {
		if e.Type == "TECH_RECEIVE" && e.From == "SOL" && e.To == "A" && e.Node == "genome-vault-synthesis" {
			recv = &r.Events[i]
		}
	}
	if recv == nil || *recv.Arrive != 2411 {
		t.Fatalf("TECH_RECEIVE SOL->A = %v, want arrive 2411", recv)
	}
	if ev := findUnlock(r, "A", "genome-vault-synthesis", "transfer"); ev == nil || *ev.At != 2420 {
		t.Fatalf("A transfer unlock = %v, want at 2420", ev)
	}
	// exclusivity: mind-uploading after longevity is void, no ledger event.
	in.Scheduled = []SchedEntry{
		{Node: "longevity", Year: 2401, Scope: "origin"},
		{Node: "mind-uploading", Year: 2402, Scope: "origin"},
	}
	res2, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r2 := res2.(Result)
	wantWarn := "SCHEDULED_VOID mind-uploading year=2402.000000 scope=origin"
	found := false
	for _, w := range r2.Warnings {
		if w == wantWarn {
			found = true
		}
	}
	if !found {
		t.Fatalf("warnings = %v, want %q", r2.Warnings, wantWarn)
	}
	if findUnlock(r2, "SOL", "mind-uploading", "scheduled") != nil {
		t.Fatal("mind-uploading unlocked despite exclusivity")
	}
}

func TestTechLossOnExpire(t *testing.T) {
	in := techInput(loadGeom(t))
	in.TechMode = "scheduled"
	in.Ts = fptr(25)
	in.Scheduled = []SchedEntry{{Node: "hibernation-torpor", Year: 2401, Scope: "origin"}}
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	cols, ok := r.Colonies.([]ColonyTech)
	if !ok {
		t.Fatalf("colonies type %T, want []ColonyTech", r.Colonies)
	}
	for _, c := range cols {
		if c.ID == "SOL" && c.Generation == 1 && len(c.TechUnlocked) != 0 {
			t.Fatalf("expired SOL gen1 kept tech %v", c.TechUnlocked)
		}
	}
	inherit := false
	for _, e := range r.Events {
		if e.Type == "TECH_UNLOCK" && e.Cause == "inheritance" && e.Node == "hibernation-torpor" {
			inherit = true
		}
	}
	if !inherit {
		t.Fatal("no inheritance unlock for hibernation-torpor")
	}
}

func geom2() Geometry {
	return Geometry{Schema: "synthetic.stellar-route.v1", Origin: "SOL", Objects: []Site{
		{ID: "SOL", RA: 0, Dec: 0, Distance: 0},
		{ID: "X", RA: 0, Dec: 0, Distance: 10},
	}}
}
func memeInput() Input {
	return Input{Geometry: geom2(), Branching: true, MaxLeg: 11, Speed: 2, Lag: 15,
		Interval: 5, Start: 2400, End: 2500, Propulsion: "legacy-ftl", Payload: "meme"}
}

func TestCapabilityDrawVector(t *testing.T) {
	// Cross-checked against oracle.py capability_u (identical integer spec).
	if u := capabilityU(0, "A"); math.Abs(u-0.5761729794024788) > 1e-15 {
		t.Errorf("capability draw A = %v", u)
	}
	if u := capabilityU(0, "SOL"); math.Abs(u-0.11542785165090286) > 1e-15 {
		t.Errorf("capability draw SOL = %v", u)
	}
	if u := capabilityU(7, "G"); math.Abs(u-0.31662829810122883) > 1e-15 {
		t.Errorf("capability draw G seed 7 = %v", u)
	}
}

func TestMemeChain(t *testing.T) {
	res, err := simulate(memeInput(), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	if r.Settled != 1 {
		t.Fatalf("settled %d want 1", r.Settled)
	}
	wantTypes := []string{"TRANSMIT", "RECEIVE", "ADOPT"}
	if len(r.Events) != 3 {
		t.Fatalf("events = %v", r.Events)
	}
	for i, w := range wantTypes {
		if r.Events[i].Type != w {
			t.Fatalf("event %d type %s want %s", i, r.Events[i].Type, w)
		}
	}
	ad := r.Events[2]
	if *ad.Depart != 2400 || *ad.Arrive != 2410 || *ad.At != 2425 ||
		ad.Package != "meme" || ad.Variant != "meme@SOL" {
		t.Fatalf("ADOPT = %+v", ad)
	}
	for _, c := range r.Colonies.([]Colony) {
		if c.ID == "X" {
			if c.Arrived != 2410 || c.Mature != 2425 || c.Parent != "SOL" ||
				len(c.Memes) != 1 || c.Memes[0].Issuer != "SOL" || c.Memes[0].Variant != "meme@SOL" {
				t.Fatalf("colony X = %+v", c)
			}
		}
	}
}

func TestMemeRejectionTerminal(t *testing.T) {
	in := memeInput()
	in.ReceiverCap = fptr(0)
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	if r.Settled != 0 || len(r.Events) != 3 {
		t.Fatalf("settled %d events %v", r.Settled, r.Events)
	}
	rej := r.Events[2]
	if rej.Type != "REJECTED" || rej.Gate != "receiver-capability" {
		t.Fatalf("third event = %+v, want terminal REJECTED (no retry)", rej)
	}
}

func TestCarriageOnSettle(t *testing.T) {
	in := memeInput()
	in.Payload = "robotic"
	in.Lambda = fptr(0)
	pkg := "meme"
	in.MemePackage = &pkg
	in.MemeCarriers = &[]string{"carriage"}
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	ev := r.Events[0]
	if ev.Type != "SETTLE" || ev.MemePackage != "meme" || ev.MemeVariant != "meme@SOL" {
		t.Fatalf("first event = %+v, want SETTLE carrying the meme", ev)
	}
	for _, e := range r.Events {
		if e.Type == "TRANSMIT" {
			t.Fatal("carriage-only arm emitted a TRANSMIT")
		}
	}
	for _, c := range r.Colonies.([]Colony) {
		if c.ID == "X" && (len(c.Memes) != 1 || c.Memes[0].Issuer != "SOL") {
			t.Fatalf("colony X memes = %+v", c.Memes)
		}
	}
}

func TestTransmissionConversion(t *testing.T) {
	in := memeInput()
	in.Payload = "robotic"
	in.Lambda = fptr(0)
	pkg := "meme"
	in.MemePackage = &pkg
	in.MemeCarriers = &[]string{"transmission"}
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	var settle, adopt *Event
	for i := range r.Events {
		if r.Events[i].Type == "SETTLE" {
			settle = &r.Events[i]
		}
		if r.Events[i].Type == "ADOPT" {
			adopt = &r.Events[i]
		}
	}
	if settle == nil || settle.MemePackage != "" {
		t.Fatalf("SETTLE = %+v, want no carriage fields (carriage off)", settle)
	}
	if adopt == nil || adopt.From != "SOL" || adopt.To != "X" || *adopt.At != 2425 {
		t.Fatalf("ADOPT = %+v", adopt)
	}
}

func TestTwoCarrierFieldOnlyDeltaAndDependencyCarriage(t *testing.T) {
	g := loadGeom(t)
	profs := loadProfiles(t)
	base := techInput(g)
	base.Propulsion = "fusion-torch"
	base.TechMode = "emergent"
	base.TechTiers = &[]string{"T1", "T2"}
	base.End = 3400

	rLeg, err := simulate(base, profs)
	if err != nil {
		t.Fatal(err)
	}
	tc := base
	tc.SpreadMode = "two-carrier"
	rTwo, err := simulate(tc, profs)
	if err != nil {
		t.Fatal(err)
	}
	legRes := rLeg.(Result)
	twoRes := rTwo.(Result)
	if legRes.Settled != twoRes.Settled || legRes.Matured != twoRes.Matured {
		t.Fatalf("field-only delta changed settled/matured: %d/%d vs %d/%d",
			legRes.Settled, legRes.Matured, twoRes.Settled, twoRes.Matured)
	}
	var sawSendCarrier, sawRecvCarrier bool
	for _, ev := range twoRes.Events {
		if ev.Type == "TECH_SEND" {
			if ev.Carrier != "transmission" {
				t.Fatalf("TECH_SEND missing carrier=transmission: %+v", ev)
			}
			sawSendCarrier = true
		}
		if ev.Type == "TECH_RECEIVE" {
			if ev.Carrier != "transmission" {
				t.Fatalf("TECH_RECEIVE missing carrier=transmission: %+v", ev)
			}
			sawRecvCarrier = true
		}
	}
	if !sawSendCarrier || !sawRecvCarrier {
		t.Fatalf("expected TECH_SEND/TECH_RECEIVE carrier fields: send=%v recv=%v", sawSendCarrier, sawRecvCarrier)
	}

	// Dependency carriage emits carrier=carriage TECH_RECEIVE and carriage-caused TECH_UNLOCK.
	dc := tc
	dc.DependencyCarriage = true
	rDep, err := simulate(dc, profs)
	if err != nil {
		t.Fatal(err)
	}
	var sawCarriageRecv bool
	for _, ev := range rDep.(Result).Events {
		if ev.Type == "TECH_RECEIVE" && ev.Carrier == "carriage" {
			sawCarriageRecv = true
		}
	}
	if !sawCarriageRecv {
		t.Fatal("dependency_carriage produced no carrier=carriage TECH_RECEIVE")
	}
}

func TestTwoCarrierValidationFailsClosed(t *testing.T) {
	g := loadGeom(t)
	profs := loadProfiles(t)
	for _, mut := range []func(*Input){
		func(in *Input) { in.SpreadMode = "bogus" },
		func(in *Input) { in.CarrierMode = "carriage-only" },
		func(in *Input) { in.DependencyCarriage = true },
		func(in *Input) { in.SpreadMode = "two-carrier"; in.CarrierMode = "bogus" },
	} {
		in := techInput(g)
		mut(&in)
		if _, err := simulate(in, profs); err == nil {
			t.Fatalf("invalid spread/carrier config accepted")
		}
	}
}

func TestGeneFounderSamplingStoredCarriageAndSynthesisGate(t *testing.T) {
	g := loadGeom(t)
	profs := loadProfiles(t)
	// Stored carriage on seed payload: GENE_INTEGRATE lands at mature, not arrived.
	in := techInput(g)
	in.Payload = "seed"
	in.Toggles = []string{"ai-childrearing", "genome-vault-synthesis"}
	in.SpreadMode = "two-carrier"
	in.GenePackages = []string{"gene:rad-tol", "gene:low-g", "gene:cryo", "gene:metabolic"}
	in.End = 2500
	res, err := simulate(in, profs)
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	var sawCarry, sawIntegrate bool
	for _, ev := range r.Events {
		if ev.Type == "GENE_CARRY" && ev.Via == "founding" {
			sawCarry = true
		}
		if ev.Type == "GENE_INTEGRATE" && ev.Cause == "carriage" {
			sawIntegrate = true
			for _, c := range r.Colonies.([]Colony) {
				if c.ID == ev.Colony && *ev.At != c.Mature {
					t.Fatalf("seed stored carriage integrated at %v, want mature %v", *ev.At, c.Mature)
				}
			}
		}
	}
	if !sawCarry || !sawIntegrate {
		t.Fatalf("expected GENE_CARRY and GENE_INTEGRATE: carry=%v int=%v", sawCarry, sawIntegrate)
	}

	// Synthesis gate: without genome-vault-synthesis, transmission yields held-no-synthesis.
	tx := techInput(g)
	tx.SpreadMode = "two-carrier"
	tx.CarrierMode = "transmission-only"
	tx.GenePackages = []string{"gene:rad-tol"}
	tx.End = 2500
	rTx, err := simulate(tx, profs)
	if err != nil {
		t.Fatal(err)
	}
	var sawHeld bool
	for _, ev := range rTx.(Result).Events {
		if ev.Type == "GENE_RECEIVE" && ev.Outcome == "held-no-synthesis" {
			sawHeld = true
		}
	}
	if !sawHeld {
		t.Fatal("expected GENE_RECEIVE outcome=held-no-synthesis without genome-vault-synthesis")
	}

	// Validation: gene_packages without two-carrier fails closed.
	bad := techInput(g)
	bad.GenePackages = []string{"gene:rad-tol"}
	if _, err := simulate(bad, profs); err == nil {
		t.Fatal("gene_packages accepted in legacy mode")
	}
}

func TestDesignLethalAlleleStallRescueAndGates(t *testing.T) {
	g := loadGeom(t)
	profs := loadProfiles(t)
	pkgs := []DesignPkg{
		{ID: "design:core-fab@v1", RequiresFab: "F2", ReplicationCritical: true},
	}
	zero := 0.0
	// Missing critical package with carriage-only: robotic colony stalls (matured == 0).
	st := techInput(g)
	st.Payload = "robotic"
	st.SpreadMode = "two-carrier"
	st.CarrierMode = "carriage-only"
	st.DesignPackages = pkgs
	st.DesignCarryP = &zero
	st.End = 2470
	rSt, err := simulate(st, profs)
	if err != nil {
		t.Fatal(err)
	}
	if rSt.(Result).Matured != 0 {
		t.Fatalf("stalled robotic colonies matured = %d, want 0", rSt.(Result).Matured)
	}

	// Rescue via transmission (carrier_mode=both): colonies mature after rescue.
	rs := st
	rs.CarrierMode = "both"
	rRs, err := simulate(rs, profs)
	if err != nil {
		t.Fatal(err)
	}
	if rRs.(Result).Matured == 0 {
		t.Fatal("expected rescued robotic colonies to mature")
	}

	// High radiation_index triggers held-corrupt; F0 fab triggers held-no-fabricator.
	co := rs
	co.ColonyFabClass = map[string]string{"A": "F0"}
	rCo, err := simulate(co, profs)
	if err != nil {
		t.Fatal(err)
	}
	coRad := rs
	coRad.RadiationIndex = map[string]float64{"A": 20.0}
	rCoRad, err := simulate(coRad, profs)
	if err != nil {
		t.Fatal(err)
	}
	var sawCorrupt, sawNoFab bool
	for _, ev := range rCoRad.(Result).Events {
		if ev.Type == "DESIGN_RECEIVE" && ev.Outcome == "held-corrupt" {
			sawCorrupt = true
		}
	}
	for _, ev := range rCo.(Result).Events {
		if ev.Type == "DESIGN_RECEIVE" && ev.Outcome == "held-no-fabricator" {
			sawNoFab = true
		}
	}
	if !sawCorrupt || !sawNoFab {
		t.Fatalf("expected held-corrupt (%v) and held-no-fabricator (%v)", sawCorrupt, sawNoFab)
	}

	// Fail-closed in legacy mode.
	bad := techInput(g)
	bad.DesignPackages = pkgs
	if _, err := simulate(bad, profs); err == nil {
		t.Fatal("design_packages accepted in legacy mode")
	}
}

func TestNormativePackagesAndRefuse(t *testing.T) {
	g := loadGeom(t)
	profs := loadProfiles(t)
	initAdh := 0.9
	txInt := 25.0
	pkgs := []NormativePkg{{
		ID: "norm:biosphere-protection@v1", Codification: 0.2,
		Enforcement: "social", ProtectsBiospheres: true, InitialAdherence: &initAdh,
	}}
	in := techInput(g)
	in.Payload = "seed"
	in.Toggles = []string{"ai-childrearing"}
	in.TechMode = "off"
	in.SpreadMode = "two-carrier"
	in.CarrierMode = "transmission-only"
	in.End = 2470
	in.NormativePackages = pkgs
	in.ProtectedSystems = []string{"B", "E"}
	in.NormativeTransmitInterval = &txInt

	rt, err := simulate(in, profs)
	if err != nil {
		t.Fatal(err)
	}
	var sawTxAdopt, sawTxRefuse bool
	for _, ev := range rt.(Result).Events {
		if ev.Type == "ADOPT" && ev.Carrier == "transmission" && ev.Adherence != nil && *ev.Adherence == 0.2 {
			sawTxAdopt = true
		}
		if ev.Type == "REFUSE" && ev.Reason == "normative" {
			sawTxRefuse = true
		}
	}
	if !sawTxAdopt || sawTxRefuse {
		t.Fatalf("transmission arm: sawTxAdopt=%v sawTxRefuse=%v", sawTxAdopt, sawTxRefuse)
	}

	in.CarrierMode = "carriage-only"
	rc, err := simulate(in, profs)
	if err != nil {
		t.Fatal(err)
	}
	var sawCarriageAdopt, sawCarriageRefuse bool
	for _, ev := range rc.(Result).Events {
		if ev.Type == "ADOPT" && ev.Carrier == "carriage" && ev.Adherence != nil && *ev.Adherence == 0.9 {
			sawCarriageAdopt = true
		}
		if ev.Type == "REFUSE" && ev.Reason == "normative" {
			sawCarriageRefuse = true
		}
	}
	if !sawCarriageAdopt || !sawCarriageRefuse {
		t.Fatalf("carriage arm: sawCarriageAdopt=%v sawCarriageRefuse=%v", sawCarriageAdopt, sawCarriageRefuse)
	}

	bad := techInput(g)
	bad.NormativePackages = pkgs
	if _, err := simulate(bad, profs); err == nil {
		t.Fatal("normative_packages accepted in legacy mode")
	}
}
