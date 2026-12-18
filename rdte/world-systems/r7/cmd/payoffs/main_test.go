package main

import "testing"

func TestPayoffs(t *testing.T) {
	for _, bonus := range []int{120, 160, 200} {
		if payoff("C", "C", bonus) != 100 || payoff("D", "C", bonus) != bonus || payoff("C", "D", bonus) != 0 || payoff("D", "D", bonus) != 0 {
			t.Fatal("wrong payoff")
		}
	}
	x := enumerate([]int{120, 160, 200})
	if x.Total != 12 || x.NashRows != 9 || x.DominatedRows != 3 {
		t.Fatalf("unexpected outcome %+v", x)
	}
}
func TestNonImprovingTieIsNash(t *testing.T) {
	x := enumerate([]int{160})
	for _, v := range x.Rows {
		if v.PlayerA == "C" && v.PlayerB == "C" && v.PureNash {
			t.Fatal("CC cannot be NE with defection bonus")
		}
		if v.PlayerA == "D" && v.PlayerB == "D" && (!v.PureNash || !v.ParetoDominated) {
			t.Fatal("DD should be weak NE yet Pareto dominated")
		}
		if v.PlayerA != v.PlayerB && !v.PureNash {
			t.Fatal("tie weak Nash invalid")
		}
	}
}
