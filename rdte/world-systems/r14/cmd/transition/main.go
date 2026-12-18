// R14: ORIGINAL source-informed finite transition system; this is not OXCE game code.
// The parameters and initial states are synthetic; no claim that all are native reachable.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

const Capacity = 3
const Rate = 2
const StockBound = 2

type State struct {
	Fuel   int    `json:"fuel"`
	Stock  int    `json:"stock"`
	Low    bool   `json:"low"`
	Excess int    `json:"excess"`
	Status string `json:"status"`
}
type Row struct {
	ID     string   `json:"id"`
	State  State    `json:"state"`
	Action string   `json:"action"`
	Next   State    `json:"next"`
	Events []string `json:"events"`
}

func ID(s State) string {
	return fmt.Sprintf("f%d/s%d/l%t/e%d/%s", s.Fuel, s.Stock, s.Low, s.Excess, s.Status)
}
func Apply(s State, action string) (State, []string) {
	if s.Fuel < 0 || s.Fuel > Capacity || s.Stock < 0 || s.Stock > StockBound || s.Excess < 0 || s.Excess >= Rate || (s.Status != "REFUELLING" && s.Status != "READY") {
		panic("invalid original synthetic state")
	}
	result := s
	events := []string{}
	switch action {
	case "deliver":
		if result.Stock < StockBound {
			result.Stock++
			events = append(events, "arrive")
			if result.Status == "READY" && result.Fuel < Capacity {
				result.Status = "REFUELLING"
				events = append(events, "reactivate")
			}
		}
	case "tick":
		if result.Status == "REFUELLING" && result.Fuel < Capacity {
			if result.Stock > 0 {
				result.Stock--
				events = append(events, "consume")
				newFuel := result.Fuel + Rate
				if newFuel > Capacity {
					overflow := newFuel - Capacity + result.Excess
					refund := overflow / Rate
					result.Excess = overflow % Rate
					result.Fuel = Capacity
					if refund > 0 {
						result.Stock += refund
						events = append(events, "refund")
					}
				} else {
					result.Fuel = newFuel
				}
				result.Low = false
			} else if !result.Low {
				events = append(events, "shortage")
				if result.Fuel > 0 {
					result.Status = "READY"
				} else {
					result.Low = true
				}
			}
		}
		if result.Fuel >= Capacity && result.Status == "REFUELLING" {
			result.Status = "READY"
		}
	default:
		panic("unknown action")
	}
	// Item-equivalent fuel: tick preserves total; delivery adds exactly one item unless stock is capped.
	old := s.Fuel + Rate*s.Stock + s.Excess
	next := result.Fuel + Rate*result.Stock + result.Excess
	if action == "tick" && next != old {
		panic("fuel accounting")
	}
	if action == "deliver" && next-old != 0 && next-old != Rate {
		panic("delivery accounting")
	}
	if result.Stock < 0 || result.Stock > StockBound || result.Fuel < 0 || result.Fuel > Capacity {
		panic("final bounds")
	}
	return result, events
}
func States() []State {
	states := make([]State, 0, 96)
	for fuel := 0; fuel <= Capacity; fuel++ {
		for stock := 0; stock <= StockBound; stock++ {
			for _, low := range []bool{false, true} {
				for excess := 0; excess < Rate; excess++ {
					for _, status := range []string{"REFUELLING", "READY"} {
						states = append(states, State{fuel, stock, low, excess, status})
					}
				}
			}
		}
	}
	return states
}
func Rows() []Row {
	out := make([]Row, 0, 192)
	for _, state := range States() {
		for _, action := range []string{"tick", "deliver"} {
			next, events := Apply(state, action)
			out = append(out, Row{ID(state), state, action, next, events})
		}
	}
	return out
}
func main() {
	if len(States()) != 96 || len(Rows()) != 192 {
		panic("cardinality")
	}
	e := json.NewEncoder(os.Stdout)
	for _, r := range Rows() {
		if err := e.Encode(r); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	}
}
