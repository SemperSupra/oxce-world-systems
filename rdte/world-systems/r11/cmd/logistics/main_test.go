package main

import "testing"

func TestFactorialCardinalityAndConservation(t *testing.T) {
	n := 0
	err := Enumerate(func(s Scenario) error {
		r := Apply(s)
		n++
		if r.Ready < 0 || r.Ready > 3 || r.Full < 0 || r.Full > 3 || r.Pending < 0 {
			t.Fatal("bounds")
		}
		a := s.Stock[0] + s.Stock[1] + s.Cargo + s.Fuel[0] + s.Fuel[1] + s.Fuel[2]
		b := r.Stock[0] + r.Stock[1] + r.Pending + r.Fuel[0] + r.Fuel[1] + r.Fuel[2]
		if a != b {
			t.Fatal("conservation", s, r)
		}
		if s.ETA == 2 && r.Pending != s.Cargo {
			t.Fatal("undelivered transfer", s, r)
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if n != 17496 {
		t.Fatalf("wanted 17496, got %d", n)
	}
}
func TestOrderCounterexample(t *testing.T) {
	a := Scenario{Stock: [2]int{1, 0}, Fuel: [3]int{0, 0, 2}, Cargo: 0, ETA: 2, Destination: 0, Phase: "before", Order: "F"}
	f := Apply(a)
	a.Order = "R"
	r := Apply(a)
	if f.Fuel == r.Fuel {
		t.Fatalf("expected allocation/order distinction: %+v %+v", f, r)
	}
	if f.Consumed != r.Consumed {
		t.Fatal("total consumption need not change in this case")
	}
}
func TestArrivalPhaseCounterexample(t *testing.T) {
	a := Scenario{Stock: [2]int{0, 0}, Fuel: [3]int{0, 0, 0}, Cargo: 1, ETA: 1, Destination: 0, Phase: "before", Order: "F"}
	f := Apply(a)
	a.Phase = "after"
	r := Apply(a)
	if f.Fuel == r.Fuel {
		t.Fatalf("expected same-day arrival phase difference")
	}
}
