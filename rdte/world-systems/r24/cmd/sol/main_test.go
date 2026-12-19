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

func TestSecessionFoundsEmergentPolityAndTransfersMembership(t *testing.T) {
	fx := loadFx(t)
	polA := `{"id":"pol-a","seat":"earth","drift_offset":0.95,` +
		`"tech":{"unlocked":["reusable-heavy-lift","closed-loop-eclss","isru-propellant"],"tier_access":["T1","T2","T3"],` +
		`"accrual_rate_multiplier":1.0,"research_priority":[]},` +
		`"traits":{"diffusion_policy":"closed","membership_regime":"dual","secession_posture":"confederal"}}`
	polB := polJSON2("pol-b", `"reusable-heavy-lift","spin-gravity"`, "open", 0.8, 0.2)
	sc := `{"end_year":2150,"polity_mode":"on","polities":[` + polA + `,` + polB + `],` +
		`"foundings":[{"to":"mars","founded_by":[{"polity":"pol-a","weight":0.5},{"polity":"pol-b","weight":0.5}]}]}`
	out := runJSON(t, fx, sc)
	var founded, seceded, lostSec, gainedSec bool
	for _, e := range out["events"].([]interface{}) {
		ev := e.(map[string]interface{})
		switch ev["type"] {
		case "POLITY_FOUNDED":
			if ev["polity"] == "pol:mars" && ev["parent_polity"] == "pol-a" && ev["cause"] == "secession" {
				founded = true
			}
		case "SECEDE":
			if ev["colony"] == "mars" {
				seceded = true
			}
		case "MEMBERSHIP_LOST":
			if ev["colony"] == "mars" && ev["polity"] == "pol-a" && ev["cause"] == "secession" {
				lostSec = true
			}
		case "MEMBERSHIP_GAINED":
			if ev["colony"] == "mars" && ev["polity"] == "pol:mars" && ev["cause"] == "secession" {
				gainedSec = true
			}
		}
	}
	if !founded || !seceded || !lostSec || !gainedSec {
		t.Fatalf("missing secession events: founded=%v seceded=%v lost=%v gained=%v",
			founded, seceded, lostSec, gainedSec)
	}
	mix := marsMemberships(t, out)
	if mix["pol-a"] != 0 || mix["pol:mars"] == 0 || mix["pol-b"] == 0 {
		t.Fatalf("mars memberships after secession = %v", mix)
	}
	// Verify derived traits on pol:mars: closed -> guarded, dual, distributed, tolerant.
	var foundPol bool
	for _, p := range out["polities"].([]interface{}) {
		pm := p.(map[string]interface{})
		if pm["polity"] == "pol:mars" {
			foundPol = true
			tr := pm["traits"].(map[string]interface{})
			if tr["diffusion_policy"] != "guarded" || tr["secession_posture"] != "tolerant" ||
				tr["launch_authority"] != "distributed" || tr["membership_regime"] != "dual" {
				t.Fatalf("unexpected derived traits: %v", tr)
			}
		}
	}
	if !foundPol {
		t.Fatal("pol:mars missing from polities summary")
	}
	// Confederal floor: R_pol(pol:mars, pol-a) >= 0.0
	for _, rp := range out["polity_relations"].([]interface{}) {
		m := rp.(map[string]interface{})
		if (m["a"] == "pol-a" && m["b"] == "pol:mars") || (m["a"] == "pol:mars" && m["b"] == "pol-a") {
			if m["r"].(float64) < 0.0 {
				t.Fatalf("confederal post-secession R_pol floor violated: %v", m["r"])
			}
		}
	}
}

func TestSecessionPostureValidationFailsClosed(t *testing.T) {
	fx := loadFx(t)
	bad := `{"end_year":2100,"polity_mode":"on","polities":[{"id":"pol-a","seat":"earth","drift_offset":0.0,` +
		`"tech":{"unlocked":["reusable-heavy-lift"],"tier_access":["T1"],"accrual_rate_multiplier":1.0,"research_priority":[]},` +
		`"traits":{"diffusion_policy":"open","secession_posture":"anarchic"}}]}`
	var in Input
	if err := json.Unmarshal([]byte(bad), &in); err != nil {
		t.Fatal(err)
	}
	if _, err := compute(in, fx); err == nil {
		t.Fatal("invalid secession_posture accepted")
	}
}
