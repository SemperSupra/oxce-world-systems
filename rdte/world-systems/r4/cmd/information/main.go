// Synthetic observation-restricted allocation. No world/game content.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Key struct{ Supply, Total int }
type World struct{ A, B, Supply int }
type Report struct {
	Cases                 int `json:"cases"`
	ObservationClasses    int `json:"observation_classes"`
	OracleService         int `json:"privileged_total_service"`
	BalancedService       int `json:"balanced_public_total_service"`
	ClassBestService      int `json:"class_best_public_total_service"`
	PrivilegedGap         int `json:"privileged_minus_best_public"`
	OracleLeaks           int `json:"privileged_action_alias_violations"`
	PublicLeaks           int `json:"public_action_alias_violations"`
	ZeroSupplyFailures    int `json:"zero_supply_failures"`
	ServiceBoundsFailures int `json:"service_bounds_failures"`
}
type Output struct {
	Schema         string `json:"schema"`
	Hypothesis     string `json:"hypothesis"`
	Explore        Report `json:"explore"`
	ExtendedDomain Report `json:"extended_domain"`
}

func service(w World, x int) int {
	if x < 0 || x > w.Supply {
		panic("illegal allocation")
	}
	a := x
	if a > w.A {
		a = w.A
	}
	b := w.Supply - x
	if b > w.B {
		b = w.B
	}
	return a + b
}
func key(w World) Key { return Key{w.Supply, w.A + w.B} }
func best(w World) (value, choice int) {
	value = -1
	for x := 0; x <= w.Supply; x++ {
		v := service(w, x)
		if v > value {
			value = v
			choice = x
		}
	}
	return
}
func record(maxDemand int) Report {
	classes := map[Key][]World{}
	for a := 0; a <= maxDemand; a++ {
		for b := 0; b <= maxDemand; b++ {
			for supply := 0; supply <= 3; supply++ {
				w := World{a, b, supply}
				classes[key(w)] = append(classes[key(w)], w)
			}
		}
	}
	var result Report
	result.ObservationClasses = len(classes)
	for _, ws := range classes {
		supply := ws[0].Supply
		classBest := -1
		bestX := 0
		for x := 0; x <= supply; x++ {
			sum := 0
			for _, w := range ws {
				sum += service(w, x)
			}
			if sum > classBest {
				classBest = sum
				bestX = x
			}
		}
		canonicalOracleAction := -1
		canonicalPublicAction := -1
		for _, w := range ws {
			value, action := best(w)
			balanced := service(w, w.Supply/2)
			publicAction := bestX // Public policy is keyed by (supply, visible total), not hidden A/B.
			public := service(w, publicAction)
			if canonicalPublicAction >= 0 && publicAction != canonicalPublicAction {
				result.PublicLeaks++
			}
			canonicalPublicAction = publicAction
			result.Cases++
			result.OracleService += value
			result.BalancedService += balanced
			result.ClassBestService += public
			if action != canonicalOracleAction && canonicalOracleAction >= 0 {
				result.OracleLeaks++
			}
			if canonicalOracleAction < 0 {
				canonicalOracleAction = action
			}
			if value < public || public < 0 || public > w.A+w.B || public > w.Supply {
				result.ServiceBoundsFailures++
			}
			if w.Supply == 0 && (value != 0 || balanced != 0 || public != 0) {
				result.ZeroSupplyFailures++
			}
		}
		if classBest < 0 {
			panic("bad class")
		}
	}
	result.PrivilegedGap = result.OracleService - result.ClassBestService
	return result
}
func main() {
	out := Output{Schema: "oxce.synthetic.information.v1", Hypothesis: "Hidden local demand makes privileged allocations outperform observation-consistent ones.", Explore: record(3), ExtendedDomain: record(4)}
	for _, r := range []Report{out.Explore, out.ExtendedDomain} {
		if r.PrivilegedGap <= 0 || r.PrivilegedGap != r.OracleService-r.ClassBestService || r.ClassBestService < r.BalancedService || r.PublicLeaks != 0 || r.OracleLeaks == 0 || r.ServiceBoundsFailures != 0 || r.ZeroSupplyFailures != 0 {
			fmt.Fprintln(os.Stderr, "FAIL: information oracle/control")
			os.Exit(1)
		}
	}
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		panic(err)
	}
}
