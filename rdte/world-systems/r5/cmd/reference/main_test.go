package main

import "testing"

func TestConservationAndOrder(t *testing.T) {
	s := Scenario{Phase: "fixture", Stock: [2]int{2, 0}, Demand: [2]int{2, 2}, Shared: true, Schedule: "sequential", Order: "AB"}
	x := execute(s)
	s.Order = "BA"
	y := execute(s)
	if x.ServedA != 2 || x.ServedB != 0 || y.ServedA != 0 || y.ServedB != 2 {
		t.Fatalf("unexpected priority order: %+v %+v", x, y)
	}
	s.Schedule = "staged"
	x = execute(s)
	s.Order = "AB"
	y = execute(s)
	if x.ServedA != 1 || x.ServedB != 1 || y.ServedA != 1 || y.ServedB != 1 {
		t.Fatalf("staged not order invariant: %+v %+v", x, y)
	}
}
func TestLocalizedSupply(t *testing.T) {
	s := Scenario{Phase: "fixture", Stock: [2]int{4, 0}, Demand: [2]int{0, 4}, Shared: false, Schedule: "sequential", Order: "AB"}
	r := execute(s)
	if r.ServedB != 0 || r.Remaining != 4 {
		t.Fatalf("unsupported transfer: %+v", r)
	}
	s.Shared = true
	r = execute(s)
	if r.ServedB != 4 || r.Remaining != 0 {
		t.Fatalf("pooled transfer: %+v", r)
	}
}
