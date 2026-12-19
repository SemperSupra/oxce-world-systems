package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
)

func loadFx(t *testing.T) *Fixture {
	t.Helper()
	dir := filepath.Join("..", "..")
	var sol Sol
	var model Model
	for _, p := range []struct {
		name string
		v    interface{}
	}{{"sol.json", &sol}, {"model.json", &model}} {
		raw, err := os.ReadFile(filepath.Join(dir, p.name))
		if err != nil {
			t.Fatal(err)
		}
		if err := json.Unmarshal(raw, p.v); err != nil {
			t.Fatal(err)
		}
	}
	fx, err := loadFixture(sol, model)
	if err != nil {
		t.Fatal(err)
	}
	return fx
}

func run(t *testing.T, fx *Fixture, in Input) map[string]interface{} {
	t.Helper()
	out, err := compute(in, fx)
	if err != nil {
		t.Fatal(err)
	}
	return out
}

func TestT1Stalls(t *testing.T) {
	fx := loadFx(t)
	end := 2200.0
	out := run(t, fx, Input{EndYear: &end, Propulsion: "chem", Tiers: []string{"T1"}})
	if out["settled"].(int) != 2 {
		t.Fatalf("settled = %v, want 2", out["settled"])
	}
	for _, c := range out["colonies"].([]interface{}) {
		col := c.(map[string]interface{})
		if col["id"] == "mars" && col["mature"] != nil {
			t.Fatal("mars matured in T1 control")
		}
	}
}

func TestBreakaway(t *testing.T) {
	fx := loadFx(t)
	end := 2200.0
	out := run(t, fx, Input{EndYear: &end, Propulsion: "best", Tiers: []string{"T1", "T2"}})
	origins := map[string]bool{}
	for _, o := range out["origins"].([]interface{}) {
		origins[o.(map[string]interface{})["origin_id"].(string)] = true
	}
	if !origins["mars"] || !origins["moon"] {
		t.Fatalf("origins = %v", origins)
	}
}

// --- R27 slice 1: founding polities + per-polity tech ---

func runJSON(t *testing.T, fx *Fixture, sc string) map[string]interface{} {
	t.Helper()
	var in Input
	if err := json.Unmarshal([]byte(sc), &in); err != nil {
		t.Fatal(err)
	}
	out, err := compute(in, fx)
	if err != nil {
		t.Fatal(err)
	}
	return out
}

func seatTech(out map[string]interface{}, polity string) map[string]bool {
	tech := map[string]bool{}
	for _, c := range out["colonies"].([]interface{}) {
		col := c.(map[string]interface{})
		if col["id"] == "earth" && col["polity"] == polity {
			for _, n := range col["tech_unlocked"].([]string) {
				tech[n] = true
			}
		}
	}
	return tech
}

const neutralPolity = `{"id":"neutral-single","seat":"earth","drift_offset":0.0,` +
	`"tech":{"unlocked":["reusable-heavy-lift"],"tier_access":["T1","T2","T3"],` +
	`"accrual_rate_multiplier":1.0,"research_priority":[]},` +
	`"traits":{"diffusion_policy":"open"}}`

func polJSON(id, priority, policy string) string {
	return `{"id":"` + id + `","seat":"earth","drift_offset":0.0,` +
		`"tech":{"unlocked":["reusable-heavy-lift"],"tier_access":["T1","T2","T3"],` +
		`"accrual_rate_multiplier":1.0,"research_priority":["` + priority + `"]},` +
		`"traits":{"diffusion_policy":"` + policy + `"}}`
}

func TestPolityReductionIdentity(t *testing.T) {
	fx := loadFx(t)
	plain := runJSON(t, fx, `{"end_year":2150,"propulsion":"best","tech_tiers_enabled":["T1","T2"]}`)
	red := runJSON(t, fx, `{"end_year":2150,"propulsion":"best","tech_tiers_enabled":["T1","T2"],`+
		`"polity_mode":"on","polities":[`+neutralPolity+`]}`)
	a, _ := json.Marshal(plain)
	b, _ := json.Marshal(red)
	if string(a) != string(b) {
		t.Fatal("single-polity reduction differs from the legacy run")
	}
}

func TestPolityClosedBlocksOutgoingSeatTransfer(t *testing.T) {
	fx := loadFx(t)
	sc := `{"end_year":2060,"propulsion":"chem","tech_tiers_enabled":["T1","T2"],"polity_mode":"on","polities":[` +
		polJSON("pol-a", "isru-propellant", "closed") + `,` +
		polJSON("pol-b", "orbital-refuelling", "open") + `]}`
	out := runJSON(t, fx, sc)
	if !seatTech(out, "pol-a")["isru-propellant"] {
		t.Fatal("pol-a seat should hold isru-propellant")
	}
	if seatTech(out, "pol-b")["isru-propellant"] {
		t.Fatal("closed polity's node crossed to pol-b seat")
	}
	if !seatTech(out, "pol-a")["orbital-refuelling"] {
		t.Fatal("open polity's node should reach pol-a seat")
	}
}

func TestPolityGuardedRefusalIsExportControl(t *testing.T) {
	fx := loadFx(t)
	sc := `{"end_year":2060,"propulsion":"chem","tech_tiers_enabled":["T1","T2"],"polity_mode":"on","polities":[` +
		polJSON("pol-a", "isru-propellant", "guarded") + `,` +
		polJSON("pol-b", "orbital-refuelling", "open") + `],` +
		`"polity_relations":[{"a":"pol-a","b":"pol-b","r":-0.5}]}`
	out := runJSON(t, fx, sc)
	found := false
	for _, e := range out["events"].([]interface{}) {
		ev := e.(map[string]interface{})
		if ev["type"] == "REFUSE" && ev["reason"] == "export-control" &&
			ev["from_polity"] == "pol-a" && ev["to_polity"] == "pol-b" {
			found = true
		}
	}
	if !found {
		t.Fatal("no export-control REFUSE emitted")
	}
	if seatTech(out, "pol-b")["isru-propellant"] {
		t.Fatal("refused node reached pol-b seat")
	}
}

// --- R27 slice 2: overlapping memberships + weight dynamics ---

func polJSON2(id, unlocked, regime string, mult float64, drift float64) string {
	f := func(x float64) string { return strconv.FormatFloat(x, 'g', -1, 64) }
	return `{"id":"` + id + `","seat":"earth","drift_offset":` + f(drift) + `,` +
		`"tech":{"unlocked":[` + unlocked + `],"tier_access":["T1","T2","T3"],` +
		`"accrual_rate_multiplier":` + f(mult) + `,"research_priority":[]},` +
		`"traits":{"diffusion_policy":"open","membership_regime":"` + regime + `"}}`
}

func TestTurnoverWeightsIsolation(t *testing.T) {
	// Gate (c), law level: no neighbours (or only same-mix neighbours)
	// is the identity for any dt - isolation preserves the founding
	// mix exactly.
	own := map[string]float64{"pol-a": 0.5, "pol-b": 0.5}
	for _, dt := range []float64{0, 1, 37.5, 1000} {
		newW, gained, lost := turnoverWeights(own, nil, dt)
		if !weightsEqual(newW, own) || len(gained) != 0 || len(lost) != 0 {
			t.Fatalf("isolated turnover moved weights at dt=%v: %v", dt, newW)
		}
		newW, gained, lost = turnoverWeights(own,
			[]map[string]float64{{"pol-a": 0.5, "pol-b": 0.5}}, dt)
		if !weightsEqual(newW, own) || len(gained) != 0 || len(lost) != 0 {
			t.Fatalf("same-mix turnover moved weights at dt=%v: %v", dt, newW)
		}
	}
	// Gain across the floor, and a sub-floor share dropped.
	newW, gained, lost := turnoverWeights(map[string]float64{"pol-a": 1.0},
		[]map[string]float64{{"pol-b": 1.0}}, 1000)
	if !weightsEqual(newW, map[string]float64{"pol-a": 0.5, "pol-b": 0.5}) ||
		len(gained) != 1 || gained[0] != "pol-b" || len(lost) != 0 {
		t.Fatalf("gain case: %v %v %v", newW, gained, lost)
	}
	newW, gained, lost = turnoverWeights(map[string]float64{"pol-a": 0.9, "pol-b": 0.1},
		[]map[string]float64{{"pol-a": 1.0}, {"pol-a": 1.0}}, 1000)
	if !weightsEqual(newW, map[string]float64{"pol-a": 1.0}) ||
		len(lost) != 1 || lost[0] != "pol-b" || len(gained) != 0 {
		t.Fatalf("drop case: %v %v %v", newW, gained, lost)
	}
}

func marsMemberships(t *testing.T, out map[string]interface{}) map[string]float64 {
	t.Helper()
	for _, c := range out["colonies"].([]interface{}) {
		col := c.(map[string]interface{})
		if col["id"] == "mars" {
			mix := map[string]float64{}
			for _, m := range col["memberships"].([]interface{}) {
				mm := m.(map[string]interface{})
				mix[mm["polity"].(string)] = mm["weight"].(float64)
			}
			return mix
		}
	}
	t.Fatal("no mars colony")
	return nil
}

func TestJointFoundingMars(t *testing.T) {
	fx := loadFx(t)
	sc := `{"end_year":2200,"polity_mode":"on","polities":[` +
		polJSON2("pol-m", `"reusable-heavy-lift","closed-loop-eclss","isru-propellant"`, "dual", 1.0, 0) + `,` +
		polJSON2("pol-s", `"reusable-heavy-lift","spin-gravity"`, "open", 0.8, 0.2) + `],` +
		`"foundings":[{"to":"mars","founded_by":[{"polity":"pol-m","weight":0.5},{"polity":"pol-s","weight":0.5}]}]}`
	out := runJSON(t, fx, sc)
	mix := marsMemberships(t, out)
	if !weightsEqual(mix, map[string]float64{"pol-m": 0.5, "pol-s": 0.5}) {
		t.Fatalf("mars memberships at horizon = %v, want the founding mix exactly", mix)
	}
	// Founding GAINED for the second-listed member; no turnover event
	// touches mars; arrival tech is the union by carriage.
	gainedFounding := false
	arrTech := map[string]bool{}
	var marsArrived float64
	for _, c := range out["colonies"].([]interface{}) {
		if c.(map[string]interface{})["id"] == "mars" {
			marsArrived = c.(map[string]interface{})["arrived"].(float64)
		}
	}
	for _, e := range out["events"].([]interface{}) {
		ev := e.(map[string]interface{})
		if ev["colony"] == "mars" && ev["type"] == "MEMBERSHIP_GAINED" &&
			ev["cause"] == "founding" && ev["polity"] == "pol-s" {
			gainedFounding = true
		}
		if ev["colony"] == "mars" && ev["type"] == "MEMBERSHIP_LOST" {
			t.Fatalf("mars lost a membership: %v", ev)
		}
		if ev["colony"] == "mars" && ev["type"] == "MEMBERSHIP_GAINED" &&
			ev["cause"] == "turnover" {
			t.Fatalf("mars gained a membership by turnover: %v", ev)
		}
		if ev["type"] == "TECH_UNLOCK" && ev["cause"] == "inheritance" &&
			ev["colony"] == "mars" && ev["at"].(float64) == marsArrived {
			arrTech[ev["node"].(string)] = true
		}
	}
	if !gainedFounding {
		t.Fatal("no founding MEMBERSHIP_GAINED for the second-listed member")
	}
	for _, n := range []string{"closed-loop-eclss", "isru-propellant", "spin-gravity"} {
		if !arrTech[n] {
			t.Fatalf("mars arrival tech lacks union node %s: %v", n, arrTech)
		}
	}
}

func TestContactMovesMemberships(t *testing.T) {
	fx := loadFx(t)
	sc := `{"end_year":2200,"polity_mode":"on","polities":[` +
		polJSON2("pol-m", `"reusable-heavy-lift","closed-loop-eclss","isru-propellant"`, "dual", 1.0, 0) + `,` +
		polJSON2("pol-s", `"reusable-heavy-lift","spin-gravity"`, "open", 0.8, 0.2) + `,` +
		polJSON2("pol-h", `"reusable-heavy-lift","fusion-propulsion"`, "dual", 1.25, 0.3) + `,` +
		polJSON2("pol-k", `"reusable-heavy-lift"`, "exclusive", 0.7, 0.45) + `],` +
		`"foundings":[{"to":"mars","founded_by":[{"polity":"pol-m","weight":0.5},{"polity":"pol-s","weight":0.5}]}]}`
	out := runJSON(t, fx, sc)
	mix := marsMemberships(t, out)
	if weightsEqual(mix, map[string]float64{"pol-m": 0.5, "pol-s": 0.5}) {
		t.Fatalf("four-seat contact left the founding mix untouched: %v", mix)
	}
	found := false
	for _, e := range out["events"].([]interface{}) {
		ev := e.(map[string]interface{})
		if ev["type"] == "MEMBERSHIP_GAINED" && ev["cause"] == "turnover" {
			found = true
		}
	}
	if !found {
		t.Fatal("no turnover MEMBERSHIP_GAINED in the contact run")
	}
}

func TestFoundingsValidationFailsClosed(t *testing.T) {
	fx := loadFx(t)
	base := `"polity_mode":"on","polities":[` +
		polJSON2("pol-m", `"reusable-heavy-lift"`, "dual", 1.0, 0) + `,` +
		polJSON2("pol-s", `"reusable-heavy-lift"`, "open", 0.8, 0.2) + `,` +
		polJSON2("pol-k", `"reusable-heavy-lift"`, "exclusive", 0.7, 0.45) + `]`
	bad := []string{
		// 3 founders exceed the binding cap (kestrel exclusive = 1).
		`{"end_year":2100,` + base + `,"foundings":[{"to":"mars","founded_by":[` +
			`{"polity":"pol-m","weight":0.4},{"polity":"pol-s","weight":0.3},{"polity":"pol-k","weight":0.3}]}]}`,
		`{"end_year":2100,` + base + `,"foundings":[{"to":"mars","founded_by":[{"polity":"nope","weight":1}]}]}`,
		`{"end_year":2100,` + base + `,"foundings":[{"to":"earth","founded_by":[{"polity":"pol-m","weight":1}]}]}`,
		`{"end_year":2100,"foundings":[{"to":"mars","founded_by":[{"polity":"pol-m","weight":1}]}]}`,
	}
	for _, sc := range bad {
		var in Input
		if err := json.Unmarshal([]byte(sc), &in); err != nil {
			t.Fatal(err)
		}
		if _, err := compute(in, fx); err == nil {
			t.Fatalf("invalid foundings accepted: %s", sc)
		}
	}
}

// polJSON3 is polJSON2 plus the slice-3 trait surface (diffusion
// policy, secession posture) for the emergent-polity tests.
func polJSON3(id, unlocked, policy, posture string, mult, drift float64) string {
	f := func(x float64) string { return strconv.FormatFloat(x, 'g', -1, 64) }
	return `{"id":"` + id + `","seat":"earth","drift_offset":` + f(drift) + `,` +
		`"tech":{"unlocked":[` + unlocked + `],"tier_access":["T1","T2","T3"],` +
		`"accrual_rate_multiplier":` + f(mult) + `,"research_priority":["spin-gravity","fusion-propulsion"]},` +
		`"traits":{"diffusion_policy":"` + policy + `","membership_regime":"dual",` +
		`"secession_posture":"` + posture + `","launch_authority":"federal",` +
		`"establishment":"plural","economic_posture":"market"}}`
}

func eventsOfType(out map[string]interface{}, typ string) []map[string]interface{} {
	var evs []map[string]interface{}
	for _, e := range out["events"].([]interface{}) {
		ev := e.(map[string]interface{})
		if ev["type"] == typ {
			evs = append(evs, ev)
		}
	}
	return evs
}

// TestSecessionFoundsPolity: under a forced drift regime (scenario
// drift_rate_multiplier 50, the R27 Arm D forcing provision), a
// meridian-shaped colony crosses the tolerant thresholds and its
// SECEDE founds a polity: POLITY_FOUNDED with the section 7 fields,
// the secession membership transfer, and the derived-trait readout.
// The unforced control (multiplier omitted) founds nothing.
func TestSecessionFoundsPolity(t *testing.T) {
	fx := loadFx(t)
	pol := polJSON3("pol-p", `"reusable-heavy-lift","orbital-refuelling","isru-propellant","closed-loop-eclss","in-space-construction"`,
		"open", "tolerant", 1.0, 0)
	forced := `{"end_year":2150,"polity_mode":"on","drift_rate_multiplier":50,"polities":[` + pol + `]}`
	out := runJSON(t, fx, forced)
	founded := eventsOfType(out, "POLITY_FOUNDED")
	if len(founded) == 0 {
		t.Fatal("forced drift regime produced no POLITY_FOUNDED")
	}
	ev := founded[0]
	body := ev["colony"].(string)
	if ev["parent_polity"] != "pol-p" || ev["cause"] != "secession" ||
		ev["polity"] != "pol:"+body {
		t.Fatalf("POLITY_FOUNDED fields wrong: %v", ev)
	}
	secede := eventsOfType(out, "SECEDE")
	if len(secede) == 0 || secede[0]["colony"] != body ||
		secede[0]["cause"] != "drift" || secede[0]["new_origin"] != body {
		t.Fatalf("SECEDE missing or malformed: %v", secede)
	}
	lost, gained := false, false
	for _, e := range eventsOfType(out, "MEMBERSHIP_LOST") {
		if e["colony"] == body && e["polity"] == "pol-p" && e["cause"] == "secession" {
			lost = true
		}
	}
	for _, e := range eventsOfType(out, "MEMBERSHIP_GAINED") {
		if e["colony"] == body && e["polity"] == "pol:"+body &&
			e["cause"] == "secession" && e["weight"].(float64) == 1.0 {
			gained = true
		}
	}
	if !lost || !gained {
		t.Fatalf("secession transfer incomplete: lost=%v gained=%v", lost, gained)
	}
	// Derived-trait readout on the polity summary.
	var readout map[string]interface{}
	for _, p := range out["polities"].([]interface{}) {
		pm := p.(map[string]interface{})
		if pm["polity"] == "pol:"+body {
			readout = pm
		}
	}
	if readout == nil {
		t.Fatal("emergent polity missing from the summary")
	}
	tr := readout["traits"].(map[string]interface{})
	if tr["launch_authority"] != "distributed" ||
		tr["secession_posture"] != "tolerant" ||
		tr["diffusion_policy"] != "open" ||
		tr["establishment"] != "plural" ||
		tr["membership_regime"] != "dual" ||
		tr["economic_posture"] != "market" ||
		tr["accrual_rate_multiplier"].(float64) != 1.0 {
		t.Fatalf("derived traits wrong: %v", tr)
	}
	if readout["parent_polity"] != "pol-p" || readout["seat"] != body {
		t.Fatalf("emergent summary attribution wrong: %v", readout)
	}
	// Control: the same scenario unforced founds nothing by 2150.
	control := runJSON(t, fx, `{"end_year":2150,"polity_mode":"on","polities":[`+pol+`]}`)
	if n := len(eventsOfType(control, "POLITY_FOUNDED")); n != 0 {
		t.Fatalf("unforced control founded %d polities", n)
	}
	if n := len(eventsOfType(control, "SCHISM")); n != 0 {
		t.Fatalf("unforced control schismed %d times", n)
	}
}

// TestSecessionClosedDerivesGuarded: the section 7 derivation
// degrades a closed parent's diffusion policy to guarded (and the
// new polity's regime is dual even though the parent is dual here;
// posture of the emergent polity is tolerant by the table).
func TestSecessionClosedDerivesGuarded(t *testing.T) {
	fx := loadFx(t)
	// (A low drift_offset: with the fixture's kestrel offset of 0.45
	// the root-scale clamp at 1.0 caps the drift difference at 0.55,
	// below even the schism threshold - see r27 RESULTS.md slice 3.)
	pol := polJSON3("pol-k", `"reusable-heavy-lift","orbital-refuelling","isru-propellant","closed-loop-eclss","in-space-construction"`,
		"closed", "suppressive", 0.7, 0.0)
	out := runJSON(t, fx, `{"end_year":2200,"polity_mode":"on","drift_rate_multiplier":50,"polities":[`+pol+`]}`)
	founded := eventsOfType(out, "POLITY_FOUNDED")
	if len(founded) == 0 {
		t.Fatal("closed parent produced no POLITY_FOUNDED under forced drift")
	}
	body := founded[0]["colony"].(string)
	for _, p := range out["polities"].([]interface{}) {
		pm := p.(map[string]interface{})
		if pm["polity"] == "pol:"+body {
			tr := pm["traits"].(map[string]interface{})
			if tr["diffusion_policy"] != "guarded" {
				t.Fatalf("closed parent derived diffusion %v, want guarded", tr["diffusion_policy"])
			}
			if tr["secession_posture"] != "tolerant" ||
				tr["accrual_rate_multiplier"].(float64) != 0.7 {
				t.Fatalf("derived traits wrong: %v", tr)
			}
			return
		}
	}
	t.Fatal("emergent polity missing from the summary")
}

func TestScheduledVoidWarning(t *testing.T) {
	fx := loadFx(t)
	end := 2100.0
	out := run(t, fx, Input{EndYear: &end, Propulsion: "best", TechMode: "scheduled",
		Tiers: []string{"T1", "T2"},
		Scheduled: []SchedEntry{
			{Year: 2030, Node: "closed-loop-eclss", Scope: "origin"},
			{Year: 2031, Node: "spin-gravity", Scope: "colony:titan"},
		}})
	found := false
	for _, w := range out["warnings"].([]string) {
		if strings.HasPrefix(w, "SCHEDULED_VOID") {
			found = true
		}
	}
	if !found {
		t.Fatalf("warnings = %v", out["warnings"])
	}
}

// --- R27 slice 4: economic postures ---

// fixtureScenario builds the r27 founding-fixture scenario with the
// helios-directorate posture swapped to econ, at failure rate lam.
func fixtureScenario(t *testing.T, econ string, lam float64) Input {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join("..", "..", "..", "r27", "polities.json"))
	if err != nil {
		t.Fatal(err)
	}
	var pf struct {
		FoundingFixture struct {
			Polities []map[string]interface{} `json:"polities"`
		} `json:"founding_fixture"`
	}
	if err := json.Unmarshal(raw, &pf); err != nil {
		t.Fatal(err)
	}
	for _, p := range pf.FoundingFixture.Polities {
		if p["id"] == "helios-directorate" {
			p["traits"].(map[string]interface{})["economic_posture"] = econ
		}
	}
	pols, err := json.Marshal(pf.FoundingFixture.Polities)
	if err != nil {
		t.Fatal(err)
	}
	sc := `{"end_year":2200,"polity_mode":"on","failure_rate_per_year":` +
		strconv.FormatFloat(lam, 'g', -1, 64) + `,"polities":` + string(pols) + `}`
	var in Input
	if err := json.Unmarshal([]byte(sc), &in); err != nil {
		t.Fatal(err)
	}
	return in
}

func heliosPairR(t *testing.T, out map[string]interface{}) float64 {
	t.Helper()
	for _, x := range out["relations"].([]interface{}) {
		rel := x.(map[string]interface{})
		if rel["a_polity"] == "helios-directorate" &&
			rel["b_polity"] == "helios-directorate" &&
			((rel["a"] == "earth" && rel["b"] == "ganymede") ||
				(rel["a"] == "ganymede" && rel["b"] == "earth")) {
			return rel["r"].(float64)
		}
	}
	t.Fatal("helios seat-ganymede relations pair missing")
	return 0
}

func TestEconomicPostureValidationFailsClosed(t *testing.T) {
	fx := loadFx(t)
	pol := polJSON3("pol-x", `"reusable-heavy-lift"`, "open", "neutral", 1.0, 0)
	pol = strings.Replace(pol, `"economic_posture":"market"`,
		`"economic_posture":"bogus"`, 1)
	var in Input
	sc := `{"end_year":2100,"polity_mode":"on","polities":[` + pol + `]}`
	if err := json.Unmarshal([]byte(sc), &in); err != nil {
		t.Fatal(err)
	}
	if _, err := compute(in, fx); err == nil {
		t.Fatal("bad economic_posture accepted")
	}
}

func TestCommonsExceptionZeroesCompetition(t *testing.T) {
	fx := loadFx(t)
	planned := run(t, fx, fixtureScenario(t, "planned", 0.25))
	commons := run(t, fx, fixtureScenario(t, "commons", 0.25))
	if !(heliosPairR(t, commons) > heliosPairR(t, planned)) {
		t.Fatalf("commons pair r %v not above planned %v",
			heliosPairR(t, commons), heliosPairR(t, planned))
	}
	pe, _ := json.Marshal(planned["events"])
	ce, _ := json.Marshal(commons["events"])
	if string(pe) != string(ce) {
		t.Fatal("events differ under the commons exception")
	}
	// The section 2 postures are indistinguishable in this engine.
	market := run(t, fx, fixtureScenario(t, "market", 0.25))
	pj, _ := json.Marshal(planned)
	mj, _ := json.Marshal(market)
	if string(pj) != string(mj) {
		t.Fatal("market and planned runs differ in the Sol engine")
	}
	// Control: no ship losses, the clause never fires, identical.
	p0, _ := json.Marshal(run(t, fx, fixtureScenario(t, "planned", 0)))
	c0, _ := json.Marshal(run(t, fx, fixtureScenario(t, "commons", 0)))
	if string(p0) != string(c0) {
		t.Fatal("control runs differ at failure rate 0")
	}
}
