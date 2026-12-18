package main

import "testing"

func TestCardinality(t *testing.T) {
	if len(States()) != 96 || len(Rows()) != 192 {
		t.Fatal("wrong cardinality")
	}
}
func TestLowFuelAndReentry(t *testing.T) {
	s := State{0, 0, false, 0, "REFUELLING"}
	next, e := Apply(s, "tick")
	if !next.Low || len(e) != 1 || e[0] != "shortage" {
		t.Fatalf("unexpected %v %v", next, e)
	}
	after, events := Apply(next, "tick")
	if len(events) != 0 || after != next {
		t.Fatal("low-fuel warning latch failed")
	}
	reactivated, events := Apply(State{1, 0, false, 0, "READY"}, "deliver")
	if reactivated.Status != "REFUELLING" || reactivated.Stock != 1 || len(events) != 2 {
		t.Fatal("arrival reentry failed")
	}
}
func TestExcessRefund(t *testing.T) {
	a, _ := Apply(State{2, 1, false, 0, "REFUELLING"}, "tick")
	b, events := Apply(State{2, 1, false, 1, "REFUELLING"}, "tick")
	if a.Stock != 0 || b.Stock != 1 || len(events) != 2 || events[1] != "refund" {
		t.Fatal("excess must affect refund")
	}
}
func TestReentryDoesNotOverrideFull(t *testing.T) {
	a, e := Apply(State{3, 0, false, 0, "READY"}, "deliver")
	if a.Status != "READY" || len(e) != 1 {
		t.Fatal("full fuel must remain ready")
	}
}
func TestConservationAndClosure(t *testing.T) {
	seen := map[string]bool{}
	for _, s := range States() {
		seen[ID(s)] = true
	}
	for _, r := range Rows() {
		if !seen[ID(r.Next)] {
			t.Fatalf("closed state missing %v", r.Next)
		}
		if r.Action == "tick" && r.State.Fuel+2*r.State.Stock+r.State.Excess != r.Next.Fuel+2*r.Next.Stock+r.Next.Excess {
			t.Fatal("broken conservation")
		}
	}
}
