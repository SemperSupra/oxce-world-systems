package main

import "testing"

func TestPublicInformationPolicies(t *testing.T) {
	// Demand differs but public observations (served/active/time/stock) agree.
	a := evaluate(Case{Demand: [3]int{2, 2, 2}, Served: [3]int{1, 1, 0}, Time: 1, Stock: 2})
	b := evaluate(Case{Demand: [3]int{3, 3, 2}, Served: [3]int{1, 1, 0}, Time: 1, Stock: 2})
	if a.Public != b.Public {
		t.Fatal("observation should match")
	}
	for _, name := range []string{"fixed", "rotate", "absolute"} {
		for i := 0; i < 3; i++ {
			if a.Orders[name][i] != b.Orders[name][i] {
				t.Fatalf("public policy %s leaked hidden demand", name)
			}
		}
	}
}
func TestPermutations(t *testing.T) {
	for _, d := range [][3]int{{1, 1, 1}, {2, 2, 2}, {3, 2, 1}} {
		r := evaluate(Case{Demand: d, Time: 1, Stock: 1})
		for p, x := range r.Orders {
			seen := map[int]bool{}
			for _, id := range x {
				if id < 0 || id > 2 || seen[id] {
					t.Fatalf("bad permutation %s", p)
				}
				seen[id] = true
			}
		}
	}
}
