package main

import "testing"

func TestConservationAndOracle(t *testing.T) {
	for _, c := range []Case{{Demand: [3]int{1, 3, 1}, Arrival: [3]int{2, 1, 2}}, {Demand: [3]int{3, 2, 1}, Arrival: [3]int{0, 1, 1}}, {Demand: [3]int{3, 3, 3}, Arrival: [3]int{0, 0, 0}}} {
		r := evaluate(c)
		for _, p := range r.Policies {
			if p.Total+p.RemainingStock != sum(c.Arrival) {
				t.Fatal("conservation")
			}
			if p.Total > r.Oracle.Total {
				t.Fatal("oracle violated")
			}
		}
	}
}
func TestOrderDoesNotConsultHiddenStateForFixed(t *testing.T) {
	for a := 1; a <= 3; a++ {
		for b := 1; b <= 3; b++ {
			if x := order(1, [3]int{a, b, 3}, [3]int{}, "fixed"); x[0] != 0 || x[1] != 1 || x[2] != 2 {
				t.Fatal(x)
			}
		}
	}
}
