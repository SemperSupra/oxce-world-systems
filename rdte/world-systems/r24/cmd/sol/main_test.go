package main

import (
	"encoding/json"
	"os"
	"path/filepath"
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
