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
