// Original synthetic, source-informed Craft::refuel single-step witness.
// This code does not import, copy or execute the stock OXCE engine.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Case struct {
	Max      int  `json:"max"`
	Rate     int  `json:"rate"`
	Fuel     int  `json:"fuel"`
	Stock    int  `json:"stock"`
	Excess   int  `json:"excess"`
	Low      bool `json:"low"`
	Rearming bool `json:"rearming"`
}
type Result struct {
	ID      string   `json:"id"`
	Input   Case     `json:"input"`
	Fuel    int      `json:"fuel"`
	Stock   int      `json:"stock"`
	Excess  int      `json:"excess"`
	Low     bool     `json:"low"`
	Status  string   `json:"status"`
	Warning bool     `json:"warning"`
	Events  []string `json:"events"`
}

func Apply(c Case) Result {
	if c.Max < 1 || c.Max > 4 || c.Rate < 1 || c.Rate > 4 || c.Fuel < 0 || c.Fuel > c.Max || c.Stock < 0 || c.Stock > 3 || c.Excess < 0 || c.Excess >= c.Rate {
		panic("invalid source-informed artificial input")
	}
	id := fmt.Sprintf("m%d/r%d/f%d/s%d/e%d/l%t/w%t", c.Max, c.Rate, c.Fuel, c.Stock, c.Excess, c.Low, c.Rearming)
	r := Result{ID: id, Input: c, Fuel: c.Fuel, Stock: c.Stock, Excess: c.Excess, Low: c.Low, Status: "REFUELLING", Events: []string{}}
	if r.Fuel >= c.Max {
		r.Status = "READY"
		if c.Rearming {
			r.Status = "REARMING"
		}
	} else if r.Stock > 0 {
		r.Stock--
		r.Events = append(r.Events, "consume:1")
		raw := r.Fuel + c.Rate
		if raw > c.Max {
			overflow := raw - c.Max + r.Excess
			refund := overflow / c.Rate
			r.Excess = overflow % c.Rate
			if refund > 0 {
				r.Stock += refund
				r.Events = append(r.Events, fmt.Sprintf("refund:%d", refund))
			}
			r.Fuel = c.Max
		} else {
			r.Fuel = raw
		}
		r.Low = false
		if r.Fuel >= c.Max {
			r.Status = "READY"
			if c.Rearming {
				r.Status = "REARMING"
			}
		}
	} else if !r.Low {
		r.Warning = true
		r.Events = append(r.Events, "shortage")
		if r.Fuel > 0 {
			r.Status = "READY"
		} else {
			r.Low = true
		}
	}
	if r.Stock < 0 || r.Fuel < 0 || r.Fuel > c.Max || r.Excess < 0 || r.Excess >= c.Rate {
		panic("state invariant")
	}
	if c.Fuel+c.Stock*c.Rate+c.Excess != r.Fuel+r.Stock*c.Rate+r.Excess {
		panic("fuel + item-equivalent excess conservation")
	}
	return r
}

func Enumerate(yield func(Case) error) error {
	for max := 1; max <= 4; max++ {
		for rate := 1; rate <= 4; rate++ {
			for fuel := 0; fuel <= max; fuel++ {
				for stock := 0; stock <= 3; stock++ {
					for excess := 0; excess < rate; excess++ {
						for _, low := range []bool{false, true} {
							for _, rearming := range []bool{false, true} {
								if err := yield(Case{max, rate, fuel, stock, excess, low, rearming}); err != nil {
									return err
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
