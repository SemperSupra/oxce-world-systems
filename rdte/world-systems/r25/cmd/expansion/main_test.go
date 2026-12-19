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
		{"meme not run", func(i *Input) { i.Payload = "meme" }, "NOT_RUN"},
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

// ---- R25 civ tests (PINS section 9) ----

func sptr(x string) *string { return &x }

func TestFoundingDriftFormula(t *testing.T) {
	// legacy speed 2, dist 10: tt 5, I_leg = min(1, 15/10) = 1,
	// D = 0.002 * 1 * 5 = 0.01.
	if got := foundingDrift(0, 10, 5, 0.002, 10); got != 0.01 {
		t.Fatalf("foundingDrift = %v, want 0.01", got)
	}
}

func cascadeInput() Input {
	geom := Geometry{Schema: "synthetic.stellar-route.v1", Origin: "SOL", Objects: []Site{
		{ID: "SOL", RA: 0, Dec: 0, Distance: 0},
		{ID: "HUB", RA: 0, Dec: 0, Distance: 5},
		{ID: "SPOKE", RA: 60, Dec: 0, Distance: 12},
	}}
	return Input{Geometry: geom, Branching: false, MaxLeg: 11, Speed: 2, Lag: 15,
		Interval: 300, Start: 2400, End: 2700, Propulsion: "legacy-ftl",
		Payload: "generation", Ts: fptr(120), CivMode: "resources",
		Civ: &CivScenario{Sites: map[string]CivSite{
			"HUB":   {LifetimeYears: fptr(100), CapacityClass: sptr("modest"), LocalFractions: map[string]float64{"life-support": 1.0}},
			"SPOKE": {LifetimeYears: fptr(1000), CapacityClass: sptr("modest"), LocalFractions: map[string]float64{"life-support": 0.99, "propellant": 0.0}},
		}}}
}

func TestCivCascadeSupplierLoss(t *testing.T) {
	res, err := simulate(cascadeInput(), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	if r.Schema != "public.world-systems.expansion.r25.v1" {
		t.Fatalf("schema = %s", r.Schema)
	}
	hubDependents := map[string]bool{}
	for _, e := range r.Events {
		if e.Type == "DEPEND" && e.Supplier == "HUB" {
			hubDependents[e.Colony] = true
		}
	}
	supplierLoss := 0
	for _, e := range r.Events {
		if e.Type == "EXPIRE" && e.Cause == "supplier-loss" {
			supplierLoss++
			if !hubDependents[e.Colony] {
				t.Fatalf("supplier-loss EXPIRE for %s, which never held a DEPEND edge to HUB", e.Colony)
			}
		}
	}
	if supplierLoss == 0 {
		t.Fatalf("no supplier-loss EXPIRE in cascade run; events = %v", r.Events)
	}
}

// ---- R25 belief-arm tests (design section 4) ----

func beliefInput(driftRate float64, end float64) Input {
	geom := Geometry{Schema: "synthetic.stellar-route.v1", Origin: "SOL", Objects: []Site{
		{ID: "SOL", RA: 0, Dec: 0, Distance: 0},
		{ID: "X", RA: 0, Dec: 0, Distance: 10},
	}}
	return Input{Geometry: geom, Branching: true, MaxLeg: 11, Speed: 2, Lag: 15,
		Interval: 5, Start: 2400, End: end, Propulsion: "legacy-ftl",
		Payload: "generation", CivMode: "full",
		Civ: &CivScenario{DriftRate: fptr(driftRate),
			BeliefPackages: []string{"belief:aurora"}}}
}

func TestBeliefCarriageAtFounding(t *testing.T) {
	res, err := simulate(beliefInput(0, 2600), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	if r.Settled != 1 {
		t.Fatalf("settled = %d, want 1", r.Settled)
	}
	for _, e := range r.Events {
		if e.Type == "TRANSMIT" {
			t.Fatalf("TRANSMIT under carriage-only spread: %+v", e)
		}
		if e.Type == "SETTLE" {
			if e.Belief["belief:aurora"] != "belief:aurora@SOL" {
				t.Fatalf("SETTLE belief = %v", e.Belief)
			}
		}
	}
	cols := r.Colonies.([]ColonyCiv)
	for _, c := range cols {
		if c.ID == "X" {
			if c.Belief == nil || (*c.Belief)["belief:aurora"].Variant != "belief:aurora@SOL" ||
				(*c.Belief)["belief:aurora"].Issuer != "SOL" {
				t.Fatalf("X belief = %v", c.Belief)
			}
		}
	}
}

func TestBeliefForkAndSchism(t *testing.T) {
	res, err := simulate(beliefInput(0.02, 2500), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	var forks []Event
	schisms := 0
	for _, e := range r.Events {
		if e.Type == "BELIEF_FORK" {
			forks = append(forks, e)
		}
		if e.Type == "SCHISM" {
			schisms++
			if e.Colony != "X" || e.Cause != "belief" {
				t.Fatalf("SCHISM = %+v", e)
			}
		}
	}
	if len(forks) != 2 || forks[0].ToVariant != "belief:aurora@X" ||
		forks[1].ToVariant != "belief:aurora@X#2" {
		t.Fatalf("forks = %v", forks)
	}
	if schisms != 1 {
		t.Fatalf("schisms = %d, want 1", schisms)
	}
}

func TestCivOffCascadeInputHasNoCivFields(t *testing.T) {
	in := cascadeInput()
	in.CivMode = "off"
	in.Civ = nil
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(Result)
	if r.Schema != "public.world-systems.expansion.r23.v1" {
		t.Fatalf("schema = %s", r.Schema)
	}
	for _, e := range r.Events {
		if e.Cause != "" && e.Type == "EXPIRE" {
			t.Fatalf("civ-off EXPIRE carries cause %q", e.Cause)
		}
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

// ---- R26 section 6 normative tests (in the R25 civ engine) ----

func normInput(driftRate float64, end float64, decl NormDecl) Input {
	geom := Geometry{Schema: "synthetic.stellar-route.v1", Origin: "SOL", Objects: []Site{
		{ID: "SOL", RA: 0, Dec: 0, Distance: 0},
		{ID: "X", RA: 0, Dec: 0, Distance: 10},
	}}
	return Input{Geometry: geom, Branching: true, MaxLeg: 11, Speed: 2, Lag: 15,
		Interval: 5, Start: 2400, End: end, Propulsion: "legacy-ftl",
		Payload: "generation", CivMode: "full",
		Civ: &CivScenario{DriftRate: fptr(driftRate),
			NormativePackages: []NormDecl{decl}}}
}

func TestNormCarriageInheritsAdherence(t *testing.T) {
	decl := NormDecl{ID: "norm:protection", Codification: fptr(0.3),
		Enforcement: "institutional", InitialAdherence: fptr(0.7)}
	res, err := simulate(normInput(0, 2600, decl), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	if r.Settled != 1 {
		t.Fatalf("settled = %d, want 1", r.Settled)
	}
	for _, e := range r.Events {
		if e.Type == "TRANSMIT" {
			t.Fatalf("TRANSMIT under carriage-only spread: %+v", e)
		}
		if e.Type == "SETTLE" && e.Normative["norm:protection"] != "norm:protection@SOL" {
			t.Fatalf("SETTLE normative = %v", e.Normative)
		}
	}
	cols := r.Colonies.([]ColonyCiv)
	for _, c := range cols {
		if c.ID == "X" {
			if c.Normative == nil || (*c.Normative)["norm:protection"].Adherence != 0.7 ||
				(*c.Normative)["norm:protection"].Variant != "norm:protection@SOL" {
				t.Fatalf("X normative = %v", c.Normative)
			}
		}
	}
}

func TestNormTransmissionAdoptionSetsA0(t *testing.T) {
	decl := NormDecl{ID: "norm:protection", Codification: fptr(0.3), Enforcement: "social"}
	in := normInput(0, 2600, decl)
	in.Civ.NormativeCarriers = []string{"transmission"}
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	adopts := 0
	for _, e := range r.Events {
		if e.Type == "SETTLE" && e.Normative != nil {
			t.Fatalf("SETTLE carried a normative record under transmission-only: %+v", e)
		}
		if e.Type == "ADOPT" && e.Kind == "normative" {
			adopts++
			if e.Adherence == nil || *e.Adherence != 0.3 {
				t.Fatalf("ADOPT adherence = %v, want a0 = codification 0.3", e.Adherence)
			}
		}
	}
	if adopts != 1 {
		t.Fatalf("normative ADOPT count = %d, want 1", adopts)
	}
	// One in-flight duplicate steps X from a0 to 0.35 (section 6.2
	// contact step), as in the oracle test.
	cols := r.Colonies.([]ColonyCiv)
	for _, c := range cols {
		if c.ID == "X" && (*c.Normative)["norm:protection"].Adherence != 0.35 {
			t.Fatalf("X adherence = %v, want 0.35", (*c.Normative)["norm:protection"].Adherence)
		}
	}
}

func TestNormForkTextVersion(t *testing.T) {
	decl := NormDecl{ID: "norm:protection", Codification: fptr(0.3), Enforcement: "institutional"}
	res, err := simulate(normInput(0.02, 2500, decl), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	forks := 0
	for _, e := range r.Events {
		if e.Type == "BELIEF_FORK" {
			forks++
			if e.TextVersion != e.FromVariant {
				t.Fatalf("fork text_version = %q, want from_variant %q", e.TextVersion, e.FromVariant)
			}
		}
	}
	if forks == 0 {
		t.Fatalf("no BELIEF_FORK in drifted normative run")
	}
	decl0 := NormDecl{ID: "norm:protection", Codification: fptr(0.0), Enforcement: "none"}
	res0, err := simulate(normInput(0.02, 2500, decl0), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	forks0 := 0
	for _, e := range res0.(ResultCiv).Events {
		if e.Type == "BELIEF_FORK" {
			forks0++
			if e.TextVersion != "" {
				t.Fatalf("uncodified fork carried text_version %q", e.TextVersion)
			}
		}
	}
	if forks0 == 0 {
		t.Fatalf("no BELIEF_FORK in uncodified run")
	}
}

func normProtectionInput(initialAdherence float64) Input {
	geom := Geometry{Schema: "synthetic.stellar-route.v1", Origin: "SOL", Objects: []Site{
		{ID: "SOL", RA: 0, Dec: 0, Distance: 0},
		{ID: "X", RA: 0, Dec: 0, Distance: 10},
		{ID: "G", RA: 0, Dec: 0, Distance: 20},
	}}
	decl := NormDecl{ID: "norm:protection", Codification: fptr(0.3),
		Enforcement: "institutional", InitialAdherence: fptr(initialAdherence),
		Protects: []string{"G"}}
	return Input{Geometry: geom, Branching: true, MaxLeg: 15, Speed: 2, Lag: 15,
		Interval: 5, Start: 2400, End: 3400, Propulsion: "legacy-ftl",
		Payload: "seed", Toggles: []string{"ai-childrearing"}, CivMode: "full",
		Civ: &CivScenario{DriftRate: fptr(0),
			Sites: map[string]CivSite{
				"X": {CapacityClass: sptr("modest")},
				"G": {CapacityClass: sptr("modest")}},
			NormativePackages: []NormDecl{decl}}}
}

func TestNormProtectionGate(t *testing.T) {
	res, err := simulate(normProtectionInput(1.0), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	if r.Settled != 1 {
		t.Fatalf("gated: settled = %d, want 1 (G refused)", r.Settled)
	}
	ref := 0
	for _, e := range r.Events {
		if e.Type == "REFUSE" && e.Refused == "launch" && e.Reason == "normative" {
			ref++
			if e.Colony != "X" || e.From != "X" {
				t.Fatalf("protection REFUSE = %+v, want colony X from X", e)
			}
		}
	}
	if ref != 1 {
		t.Fatalf("protection REFUSE count = %d, want 1", ref)
	}
	res2, err := simulate(normProtectionInput(0.4), loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r2 := res2.(ResultCiv)
	if r2.Settled != 2 {
		t.Fatalf("ungated: settled = %d, want 2 (G settled)", r2.Settled)
	}
	for _, e := range r2.Events {
		if e.Type == "REFUSE" && e.Reason == "normative" {
			t.Fatalf("ungated run emitted normative REFUSE: %+v", e)
		}
	}
}

func TestNormForbidsAdoption(t *testing.T) {
	in := normInput(0, 2600, NormDecl{ID: "norm:guard", Codification: fptr(0.5),
		Enforcement: "institutional", Forbids: []string{"belief:aurora"}})
	in.Civ.BeliefPackages = []string{"belief:aurora"}
	in.Civ.BeliefCarriers = []string{"transmission"}
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	ref := 0
	gate := false
	for _, e := range r.Events {
		if e.Type == "ADOPT" {
			t.Fatalf("ADOPT despite the forbids gate: %+v", e)
		}
		if e.Type == "REFUSE" && e.Refused == "adoption" && e.Reason == "normative" && e.Colony == "X" {
			ref++
		}
		if e.Type == "REJECTED" && e.Gate == "normative-forbidden" {
			gate = true
		}
	}
	if ref != 1 || !gate {
		t.Fatalf("refusals = %d, gate seen = %v; events = %v", ref, gate, r.Events)
	}
}

func TestNormValidation(t *testing.T) {
	bad := normInput(0, 2600, NormDecl{ID: "belief:x", Codification: fptr(0.3), Enforcement: "social"})
	if _, err := simulate(bad, loadProfiles(t)); err == nil {
		t.Fatalf("bad package id accepted")
	}
	nocod := normInput(0, 2600, NormDecl{ID: "norm:x", Enforcement: "social"})
	if _, err := simulate(nocod, loadProfiles(t)); err == nil {
		t.Fatalf("missing codification accepted")
	}
	badenf := normInput(0, 2600, NormDecl{ID: "norm:x", Codification: fptr(0.3), Enforcement: "strict"})
	if _, err := simulate(badenf, loadProfiles(t)); err == nil {
		t.Fatalf("bad enforcement accepted")
	}
	badprot := normInput(0, 2600, NormDecl{ID: "norm:x", Codification: fptr(0.3),
		Enforcement: "social", Protects: []string{"ZZ"}})
	if _, err := simulate(badprot, loadProfiles(t)); err == nil {
		t.Fatalf("unknown protects site accepted")
	}
}

func TestR28RegressionAndRecovery(t *testing.T) {
	in := normInput(0, 2600, NormDecl{ID: "norm:x", Codification: fptr(0.3), Enforcement: "social"})
	in.Geometry = loadGeom(t)
	in.TechMode = "scheduled"
	in.TechTiers = &[]string{"T1", "T2"}
	in.Scheduled = []SchedEntry{{Node: "hibernation-torpor", Year: 2401, Scope: "origin"}}
	in.RegressionMode = "on"
	up := 2000.0
	in.UpkeepScale = &up
	res, err := simulate(in, loadProfiles(t))
	if err != nil {
		t.Fatal(err)
	}
	r := res.(ResultCiv)
	var sawLost bool
	for _, ev := range r.Events {
		if ev.Type == "TECH_LOST" {
			sawLost = true
		}
	}
	if !sawLost {
		t.Fatalf("expected TECH_LOST under upkeep_scale=2.0")
	}
	cols := r.Colonies.([]ColonyCivTech)
	if len(cols) == 0 || cols[0].Regression == nil || cols[0].Regression.TotalLost == 0 {
		t.Fatalf("expected regression summary with total_lost > 0")
	}

	// Fail-closed when civ_mode != full.
	bad := in
	bad.CivMode = "off"
	if _, err := simulate(bad, loadProfiles(t)); err == nil {
		t.Fatalf("regression_mode=on accepted without civ_mode=full")
	}
}
