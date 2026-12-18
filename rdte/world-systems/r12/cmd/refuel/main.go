// Original synthetic two-craft strategic refuel simulation based on pinned OXCE source excerpts.
// Not native OXCE code or a claim that the input states are reachable in installed rulesets.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Case struct {
	Max   int     `json:"max"`
	Rate  int     `json:"rate"`
	Stock int     `json:"stock"`
	Cargo int     `json:"cargo"`
	Fuel  [2]int  `json:"fuel"`
	Low   [2]bool `json:"low"`
	Phase string  `json:"phase"`
	Order string  `json:"order"`
}
type Result struct {
	ID           string    `json:"id"`
	Input        Case      `json:"input"`
	Stock        int       `json:"stock"`
	Fuel         [2]int    `json:"fuel"`
	Excess       [2]int    `json:"excess"`
	Low          [2]bool   `json:"low"`
	Status       [2]string `json:"status"`
	PartialReady int       `json:"partial_ready"`
	Full         int       `json:"full"`
	Warnings     int       `json:"warnings"`
	Events       []string  `json:"events"`
}

func Apply(c Case) Result {
	if c.Max < 2 || c.Max > 3 || c.Rate < 1 || c.Rate > 2 || c.Stock < 0 || c.Stock > 2 || c.Cargo < 0 || c.Cargo > 2 || (c.Phase != "before" && c.Phase != "after") || (c.Order != "F" && c.Order != "R") {
		panic("invalid scenario")
	}
	for _, v := range c.Fuel {
		if v < 0 || v > c.Max {
			panic("invalid fuel")
		}
	}
	id := fmt.Sprintf("m%d/r%d/s%d/c%d/f%d%d/l%t%t/%s/%s", c.Max, c.Rate, c.Stock, c.Cargo, c.Fuel[0], c.Fuel[1], c.Low[0], c.Low[1], c.Phase, c.Order)
	r := Result{ID: id, Input: c, Stock: c.Stock, Fuel: c.Fuel, Low: c.Low, Events: []string{}, Status: [2]string{"REFUELLING", "REFUELLING"}}
	for j := 0; j < 2; j++ {
		if r.Fuel[j] == c.Max {
			r.Status[j] = "READY"
		}
	}
	for t := 0; t < 3; t++ {
		arrive := func() {
			if t == 1 && c.Cargo > 0 {
				r.Stock += c.Cargo
				r.Events = append(r.Events, fmt.Sprintf("t%d:arrive:%d", t, c.Cargo))
			}
		}
		if c.Phase == "before" {
			arrive()
		}
		order := [2]int{0, 1}
		if c.Order == "R" {
			order = [2]int{1, 0}
		}
		for _, id := range order {
			if r.Status[id] != "REFUELLING" {
				continue
			}
			if r.Fuel[id] < c.Max {
				if r.Stock > 0 {
					r.Stock--
					r.Events = append(r.Events, fmt.Sprintf("t%d:c%d:consume", t, id))
					raw := r.Fuel[id] + c.Rate
					if raw > c.Max {
						overflow := raw - c.Max + r.Excess[id]
						refund := overflow / c.Rate
						r.Excess[id] = overflow % c.Rate
						r.Fuel[id] = c.Max
						if refund > 0 {
							r.Stock += refund
							r.Events = append(r.Events, fmt.Sprintf("t%d:c%d:refund:%d", t, id, refund))
						}
					} else {
						r.Fuel[id] = raw
					}
					r.Low[id] = false
				} else if !r.Low[id] {
					r.Warnings++
					r.Events = append(r.Events, fmt.Sprintf("t%d:c%d:shortage", t, id))
					if r.Fuel[id] > 0 {
						r.Status[id] = "READY"
					} else {
						r.Low[id] = true
					}
				}
			}
			if r.Fuel[id] >= c.Max {
				r.Status[id] = "READY"
			}
		}
		if c.Phase == "after" {
			arrive()
		}
	}
	for j := 0; j < 2; j++ {
		if r.Status[j] == "READY" && r.Fuel[j] < c.Max {
			r.PartialReady++
		}
		if r.Fuel[j] == c.Max {
			r.Full++
		}
		if r.Fuel[j] < 0 || r.Fuel[j] > c.Max || r.Excess[j] < 0 || r.Excess[j] >= c.Rate {
			panic("fuel bound")
		}
	}
	if r.Stock < 0 || r.Warnings > 6 {
		panic("stock/warnings bound")
	}
	oldValue := c.Stock*c.Rate + c.Cargo*c.Rate + c.Fuel[0] + c.Fuel[1]
	newValue := r.Stock*c.Rate + r.Fuel[0] + r.Fuel[1] + r.Excess[0] + r.Excess[1]
	if oldValue != newValue {
		panic("fuel item-equivalent conservation")
	}
	return r
}

func Enumerate(yield func(Case) error) error {
	for max := 2; max <= 3; max++ {
		for rate := 1; rate <= 2; rate++ {
			for stock := 0; stock <= 2; stock++ {
				for cargo := 0; cargo <= 2; cargo++ {
					for f0 := 0; f0 <= max; f0++ {
						for f1 := 0; f1 <= max; f1++ {
							for l0 := 0; l0 <= 1; l0++ {
								for l1 := 0; l1 <= 1; l1++ {
									for _, phase := range []string{"before", "after"} {
										for _, order := range []string{"F", "R"} {
											c := Case{Max: max, Rate: rate, Stock: stock, Cargo: cargo, Fuel: [2]int{f0, f1}, Low: [2]bool{l0 != 0, l1 != 0}, Phase: phase, Order: order}
											if err := yield(c); err != nil {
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
	e := json.NewEncoder(os.Stdout)
	if err := Enumerate(func(c Case) error { return e.Encode(Apply(c)) }); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
