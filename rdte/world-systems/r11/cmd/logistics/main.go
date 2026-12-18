// R11 original deterministic logistics/organizational-readiness microfixture.
// This is an artificial world, NOT a reconstruction of native OXCE rules.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

const ticks = 2

var craftBase = [3]int{0, 0, 1}

type Scenario struct {
	Stock       [2]int `json:"stock"`
	Fuel        [3]int `json:"fuel"`
	Cargo       int    `json:"cargo"`
	ETA         int    `json:"eta"`
	Destination int    `json:"destination"`
	Phase       string `json:"phase"`
	Order       string `json:"order"`
}
type Result struct {
	ID       string   `json:"id"`
	Scenario Scenario `json:"scenario"`
	Stock    [2]int   `json:"stock"`
	Fuel     [3]int   `json:"fuel"`
	Pending  int      `json:"pending"`
	Consumed int      `json:"consumed"`
	Ready    int      `json:"ready"`
	Full     int      `json:"full"`
	Events   []string `json:"events"`
}

func ID(s Scenario) string {
	return fmt.Sprintf("%d%d/%d%d%d/q%d/e%d/b%d/%s/%s", s.Stock[0], s.Stock[1], s.Fuel[0], s.Fuel[1], s.Fuel[2], s.Cargo, s.ETA, s.Destination, s.Phase, s.Order)
}

func Apply(s Scenario) Result {
	if s.Cargo < 0 || s.Cargo > 2 || s.ETA < 0 || s.ETA > 2 || s.Destination < 0 || s.Destination > 1 ||
		(s.Order != "F" && s.Order != "R") || (s.Phase != "before" && s.Phase != "after") {
		panic("invalid treatment")
	}
	for _, v := range s.Stock {
		if v < 0 || v > 2 {
			panic("invalid stock")
		}
	}
	for _, v := range s.Fuel {
		if v < 0 || v > 2 {
			panic("invalid fuel")
		}
	}
	r := Result{ID: ID(s), Scenario: s, Stock: s.Stock, Fuel: s.Fuel, Pending: s.Cargo, Events: []string{}}
	for t := 0; t < ticks; t++ {
		transfer := func() {
			if s.ETA != t || r.Pending == 0 {
				return
			}
			r.Stock[s.Destination] += r.Pending
			r.Events = append(r.Events, fmt.Sprintf("t%d:arrive:b%d:%d", t, s.Destination, r.Pending))
			r.Pending = 0
		}
		if s.Phase == "before" {
			transfer()
		}
		var sequence [3]int
		if s.Order == "F" {
			sequence = [3]int{0, 1, 2}
		} else {
			sequence = [3]int{2, 1, 0}
		}
		for _, id := range sequence {
			base := craftBase[id]
			if r.Fuel[id] < 2 && r.Stock[base] > 0 {
				r.Stock[base]--
				r.Fuel[id]++
				r.Consumed++
				r.Events = append(r.Events, fmt.Sprintf("t%d:refuel:c%d:b%d:1", t, id, base))
			}
		}
		if s.Phase == "after" {
			transfer()
		}
	}
	for _, n := range r.Fuel {
		if n > 0 {
			r.Ready++
		}
		if n == 2 {
			r.Full++
		}
	}
	old := s.Stock[0] + s.Stock[1] + s.Fuel[0] + s.Fuel[1] + s.Fuel[2] + s.Cargo
	now := r.Stock[0] + r.Stock[1] + r.Fuel[0] + r.Fuel[1] + r.Fuel[2] + r.Pending
	if old != now {
		panic("material conservation violated")
	}
	if r.Ready > 3 || r.Full > 3 || r.Consumed > 6 {
		panic("readiness bound violated")
	}
	return r
}

func Enumerate(yield func(Scenario) error) error {
	for s0 := 0; s0 < 3; s0++ {
		for s1 := 0; s1 < 3; s1++ {
			for f0 := 0; f0 < 3; f0++ {
				for f1 := 0; f1 < 3; f1++ {
					for f2 := 0; f2 < 3; f2++ {
						for q := 0; q < 3; q++ {
							for eta := 0; eta < 3; eta++ {
								for b := 0; b < 2; b++ {
									for _, phase := range []string{"before", "after"} {
										for _, order := range []string{"F", "R"} {
											s := Scenario{Stock: [2]int{s0, s1}, Fuel: [3]int{f0, f1, f2}, Cargo: q, ETA: eta, Destination: b, Phase: phase, Order: order}
											if err := yield(s); err != nil {
												return err
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}
	return nil
}
func main() {
	enc := json.NewEncoder(os.Stdout)
	if err := Enumerate(func(s Scenario) error { return enc.Encode(Apply(s)) }); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
